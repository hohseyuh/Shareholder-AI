package com.hohseyuh.mcai.entity.custom;

import com.google.gson.JsonElement;
import com.google.gson.JsonObject;
import com.hohseyuh.mcai.Mcai;
import com.hohseyuh.mcai.ai.*;
import com.hohseyuh.mcai.entity.Respawner;
import com.hohseyuh.mcai.inventory.NpcInventory;
import com.hohseyuh.mcai.inventory.NpcScreenHandler;
import net.minecraft.block.BlockState;
import net.minecraft.entity.EntityType;
import net.minecraft.entity.EquipmentSlot;
import net.minecraft.entity.ItemEntity;
import net.minecraft.entity.ai.goal.*;
import net.minecraft.entity.attribute.DefaultAttributeContainer;
import net.minecraft.entity.attribute.EntityAttributes;
import net.minecraft.entity.damage.DamageSource;
import net.minecraft.entity.damage.DamageTypes;
import net.minecraft.entity.mob.MobEntity;
import net.minecraft.entity.mob.PathAwareEntity;
import net.minecraft.entity.player.PlayerEntity;
import net.minecraft.item.ItemStack;
import net.minecraft.nbt.NbtCompound;
import net.minecraft.nbt.NbtList;
import net.minecraft.registry.RegistryKey;
import net.minecraft.registry.RegistryKeys;
import net.minecraft.screen.SimpleNamedScreenHandlerFactory;
import net.minecraft.server.world.ServerWorld;
import net.minecraft.text.Text;
import net.minecraft.util.ActionResult;
import net.minecraft.util.Hand;
import net.minecraft.util.Identifier;
import net.minecraft.util.math.BlockPos;
import net.minecraft.util.math.GlobalPos;
import net.minecraft.util.math.Vec3d;
import net.minecraft.world.World;

import java.util.ArrayList;
import java.util.List;

@SuppressWarnings("unused")
public class SimpleNpcEntity extends PathAwareEntity {

    // --- STATE ---
    private NpcJob currentJob = NpcJob.NONE;
    private boolean alsoGuarding = false; // a miner can guard at the same time
    private MinerLevel minerClass = MinerLevel.APPRENTICE;
    private BlockPos guardPost;
    private GlobalPos home; // where it first appeared, and comes back to after death

    // Logic Vars
    private PlayerEntity followTarget;
    private boolean isMining = false; // Helper for animation/status
    private boolean isRequestingTool = false; // Helper for chat
    private long lastMessageTime;

    // Queues
    private String queuedMessage;
    private int messageDelayTimer = 0;
    private PlayerEntity dropTargetPlayer; // For "give loot" command

    // Python brain. brainGoal is set by initGoals, which runs inside the super constructor.
    private static final int BRAIN_TIMEOUT = 60; // ticks without an answer before the Java goals take over
    private static final int ORE_SCAN_INTERVAL = 20;
    private BrainActionGoal brainGoal;
    private int lastThought = -1;
    private String reason = "";
    private final List<String> heard = new ArrayList<>();
    private List<BlockPos> visibleOres = List.of();
    private int nextOreScan = 0;

    // Inventory
    private final NpcInventory inventory = new NpcInventory();
    private final Emote emote = new Emote(this);
    private boolean menuOpen = false;

    private static final String[] RANDOM_NAMES = { "Tural", "Omar" };

    public SimpleNpcEntity(EntityType<? extends PathAwareEntity> entityType, World world) {
        super(entityType, world);
        String name = RANDOM_NAMES[world.random.nextInt(RANDOM_NAMES.length)];
        this.setCustomName(Text.literal(name));
        this.setCustomNameVisible(true);
        this.setCanPickUpLoot(true);
    }

    // =============================================================
    // 1. BRAIN (GOALS)
    // =============================================================
    @Override
    protected void initGoals() {
        this.goalSelector.add(0, new SwimGoal(this));

        // The Python brain decides while it is connected
        this.brainGoal = new BrainActionGoal(this);
        this.goalSelector.add(1, this.brainGoal);

        // Everything below, except looking around, is the fallback for when it is not

        // Priority 1: SMART DANGER AVOIDANCE (doesn't trigger during Guard combat)
        this.goalSelector.add(1, fallback(new GuardEscapeDangerGoal(this, 1.5)));

        // Priority 2: COMBAT & SCAVENGING
        this.goalSelector.add(2, fallback(new NpcMeleeAttackGoal(this, 1.2, false)));
        this.goalSelector.add(2, fallback(new PickupItemGoal(this)));

        // Priority 3: JOBS
        this.goalSelector.add(3, fallback(new MiningGoal(this)));
        this.goalSelector.add(3, fallback(new GuardPatrolGoal(this, 1.0, 10.0f)));

        // Priority 4: FOLLOW
        this.goalSelector.add(4, fallback(new FollowPlayerGoal(this, 1.0, 3.0f, 6.0f)));

        // Priority 5: IDLE
        this.goalSelector.add(5, new FallbackGoal(new WanderAroundFarGoal(this, 1.0),
                () -> !this.isBrainConnected() || this.brainGoal.isWandering()));
        this.goalSelector.add(6, new LookAtEntityGoal(this, PlayerEntity.class, 8.0f));
        this.goalSelector.add(7, new LookAroundGoal(this));

        // TARGET SELECTOR
        this.targetSelector.add(1, fallback(new GuardTargetGoal(this, 15.0f, 20)));
    }

    private Goal fallback(Goal goal) {
        return new FallbackGoal(goal, () -> !this.isBrainConnected());
    }

    // =============================================================
    // 1B. PYTHON BRAIN
    // =============================================================
    public boolean isBrainConnected() {
        return lastThought >= 0 && this.age - lastThought <= BRAIN_TIMEOUT;
    }

    public void applyThought(JsonObject thought) {
        JsonObject orders = thought.getAsJsonObject("orders");
        this.brainGoal.setAction(thought.getAsJsonObject("action"));
        this.reason = thought.get("reason").getAsString();
        if (thought.has("emote")) {
            JsonObject gesture = thought.getAsJsonObject("emote");
            this.emote.start(gesture.get("kind").getAsString(), gesture.get("ticks").getAsInt());
        }
        thought.getAsJsonArray("say").forEach(line -> this.sendMessage(line.getAsString()));
        for (JsonElement command : thought.getAsJsonArray("commands")) {
            if (command.getAsString().equals("promote"))
                promote();
            else if (command.getAsString().equals("demote"))
                demote();
        }

        // Remember the orders, so the Java goals can carry on if the brain goes away
        this.currentJob = NpcJob.valueOf(orders.get("job").getAsString());
        this.alsoGuarding = orders.get("guarding").getAsBoolean();
        this.followTarget = orders.get("following").getAsBoolean() ? this.getWorld().getClosestPlayer(this, 64) : null;
        JsonElement post = orders.get("guardPost");
        this.guardPost = post.isJsonNull() ? null
                : BlockPos.ofFloored(post.getAsJsonArray().get(0).getAsDouble(),
                        post.getAsJsonArray().get(1).getAsDouble(), post.getAsJsonArray().get(2).getAsDouble());
        this.isRequestingTool = false;
        this.dropTargetPlayer = null;
        this.lastThought = this.age;
    }

    public JsonObject reportAction() {
        return this.brainGoal.report();
    }

    public String getReason() {
        return isBrainConnected() ? reason : "Brain offline, using Java behaviour (" + currentJob.name() + ")";
    }

    /** Words said near the NPC, kept until the brain has received them. */
    public void hear(String words) {
        this.heard.add(words);
    }

    public List<String> takeHeard() {
        List<String> words = new ArrayList<>(this.heard);
        this.heard.clear();
        return words;
    }

    public void hearAgain(List<String> words) {
        this.heard.addAll(0, words);
    }

    public List<BlockPos> getVisibleOres() {
        if (this.age >= nextOreScan) {
            visibleOres = OreTargeting.findVisibleOres(this, 8);
            nextOreScan = this.age + ORE_SCAN_INTERVAL;
        }
        return visibleOres;
    }

    @Override
    public boolean handleFallDamage(float fallDistance, float damageMultiplier, DamageSource damageSource) {
        return !this.brainGoal.takeSoftLanding()
                && super.handleFallDamage(fallDistance, damageMultiplier, damageSource);
    }

    @Override
    public boolean canPickUpLoot() {
        // The brain chooses what to pick up
        return super.canPickUpLoot() && !isBrainConnected();
    }

    // =============================================================
    // 1C. INVENTORY
    // =============================================================
    // The hand is the selected hotbar slot. inventory is still null while the super constructor runs.
    @Override
    public ItemStack getEquippedStack(EquipmentSlot slot) {
        return slot == EquipmentSlot.MAINHAND && inventory != null
                ? inventory.getStack(inventory.getSelected())
                : super.getEquippedStack(slot);
    }

    @Override
    public void equipStack(EquipmentSlot slot, ItemStack stack) {
        if (slot == EquipmentSlot.MAINHAND && inventory != null)
            inventory.setStack(inventory.getSelected(), stack);
        else
            super.equipStack(slot, stack);
    }

    @Override
    protected ActionResult interactMob(PlayerEntity player, Hand hand) {
        if (!this.getWorld().isClient) {
            player.openHandledScreen(new SimpleNamedScreenHandlerFactory(
                    (syncId, playerInventory, viewer) -> new NpcScreenHandler(syncId, playerInventory, this),
                    this.getName()));
        }
        return ActionResult.success(this.getWorld().isClient);
    }

    public boolean isMenuOpen() {
        return menuOpen;
    }

    public void setMenuOpen(boolean open) {
        this.menuOpen = open;
    }

    // =============================================================
    // 1D. DEATH
    // =============================================================
    @Override
    public void onDeath(DamageSource source) {
        // The /kill command is how to get rid of an NPC for good
        if (!this.dead && !this.isRemoved() && this.getWorld() instanceof ServerWorld world
                && !source.isOf(DamageTypes.GENERIC_KILL))
            Respawner.add(world.getServer(), this);
        super.onDeath(source);
    }

    @Override
    protected void dropEquipment(ServerWorld world, DamageSource source, boolean causedByPlayer) {
        // Mobs drop what they wear only by luck. An NPC drops everything, below.
    }

    @Override
    protected void dropInventory() {
        super.dropInventory();
        this.inventory.clearToList().forEach(this::dropStack);
        for (EquipmentSlot slot : EquipmentSlot.values()) {
            this.dropStack(this.getEquippedStack(slot));
            this.equipStack(slot, ItemStack.EMPTY);
        }
    }

    @Override
    public boolean canImmediatelyDespawn(double distanceSquared) {
        return false; // It stays, however far away the players are
    }

    public GlobalPos getHome() {
        return home != null ? home : GlobalPos.create(this.getWorld().getRegistryKey(), this.getBlockPos());
    }

    /** Makes this fresh body the one that died. */
    public void returnAs(Text name, MinerLevel rank, GlobalPos home) {
        this.setCustomName(name);
        this.minerClass = rank;
        this.home = home;
    }

    // =============================================================
    // 2. SENSES (TICK LOGIC)
    // =============================================================
    @Override
    protected void mobTick() {
        super.mobTick();
        if (this.getWorld().isClient)
            return;
        this.home = getHome();

        // A. Chat Queue
        if (messageDelayTimer > 0) {
            messageDelayTimer--;
            if (messageDelayTimer == 0 && queuedMessage != null) {
                this.sendMessage(queuedMessage);
                queuedMessage = null;
            }
        }

        validateFollowTarget();
        if (isBrainConnected()) {
            emote.tick();
            return;
        }
        emote.stop();

        // Orders the brain never received
        PlayerEntity speaker = heard.isEmpty() ? null : this.getWorld().getClosestPlayer(this, 64);
        for (String words : takeHeard())
            Mcai.javaCommand(List.of(this), speaker, words);

        // B. High Priority Overrides (Commands)
        if (dropTargetPlayer != null) {
            tickDelivery();
            return;
        }

        // C. Passive Spotter (Only for Miner)
        if (currentJob == NpcJob.MINER) {
            if (this.age % 60 == 0)
                checkForUnmineableOres();
        }
    }

    // =============================================================
    // 3. ACTIONS & COMMANDS
    // =============================================================

    public void commandUnequip(PlayerEntity player) {
        this.dropTargetPlayer = player;
        this.getNavigation().stop();
        this.sendMessage("Bringing you my tool.");
    }

    public void commandDropLoot(PlayerEntity player) {
        this.dropTargetPlayer = player;
        this.getNavigation().stop();
        this.sendMessage("Emptying backpack.");
    }

    // Handles walking to player and dropping items (for both commands above)
    private void tickDelivery() {
        if (dropTargetPlayer == null || !dropTargetPlayer.isAlive()) {
            dropTargetPlayer = null;
            return;
        }

        double distSq = this.squaredDistanceTo(dropTargetPlayer);

        if (distSq > 9.0) {
            this.getNavigation().startMovingTo(dropTargetPlayer, 1.3);
        } else {
            this.getNavigation().stop();
            this.getLookControl().lookAt(dropTargetPlayer);

            boolean droppedSomething = false;

            // 1. Drop Backpack Contents
            for (int i = 0; i < this.inventory.size(); i++) {
                ItemStack stack = this.inventory.getStack(i);
                if (!stack.isEmpty() && i != this.inventory.getSelected()) {
                    dropItemToPlayer(dropTargetPlayer, stack);
                    this.inventory.setStack(i, ItemStack.EMPTY);
                    droppedSomething = true;
                }
            }

            // 2. Drop Hand Item (Only if explicitly unequip command, logic simplified here)
            if (!droppedSomething && !this.getMainHandStack().isEmpty()) {
                ItemStack hand = this.getMainHandStack();
                dropItemToPlayer(dropTargetPlayer, hand);
                this.equipStack(EquipmentSlot.MAINHAND, ItemStack.EMPTY);
                this.sendMessage("Here is my " + hand.getName().getString());
            } else {
                this.sendMessage(droppedSomething ? "There is my loot." : "I have nothing for you.");
            }

            this.dropTargetPlayer = null;
        }
    }

    public void dropItemToPlayer(PlayerEntity player, ItemStack stack) {
        ItemEntity droppedItem = new ItemEntity(getWorld(), getX(), getEyeY() - 0.3, getZ(), stack);
        droppedItem.setPickupDelay(40);
        Vec3d vec = player.getEyePos().subtract(this.getPos()).normalize().multiply(0.3);
        droppedItem.setVelocity(vec);
        getWorld().spawnEntity(droppedItem);
    }

    private void checkForUnmineableOres() {
        if (this.getWorld().getTime() - lastMessageTime < 200)
            return;
        BlockPos teaser = OreTargeting.findBestUnmineableOre(this, 8);
        if (teaser != null) {
            BlockState state = this.getWorld().getBlockState(teaser);
            this.sendMessage("I see " + state.getBlock().getName().getString() + " but can't mine it!");
            this.getLookControl().lookAt(teaser.getX(), teaser.getY(), teaser.getZ());
            this.lastMessageTime = this.getWorld().getTime();
        }
    }

    // =============================================================
    // 4. GETTERS / SETTERS / BOILERPLATE
    // =============================================================

    public void setGuardPost(BlockPos pos) {
        this.guardPost = pos;
    }

    public BlockPos getGuardPost() {
        return this.guardPost;
    }

    public void setJob(NpcJob newJob) {
        this.currentJob = newJob;
        this.alsoGuarding = false;
        this.getNavigation().stop();
        this.sendMessage("Job changed to: " + newJob.name());
        this.isRequestingTool = false;

        // If becoming a Guard, set the current spot as the post
        if (newJob == NpcJob.GUARD) {
            this.guardPost = this.getBlockPos();
            this.sendMessage("I will guard this spot.");
        } else {
            this.guardPost = null;
        }
    }

    public void promote() {
        int current = this.minerClass.ordinal();
        if (current < MinerLevel.values().length - 1) {
            this.minerClass = MinerLevel.values()[current + 1];
            this.sendMessage("Promoted to " + this.minerClass.name() + "!");
        }
    }

    public void demote() {
        int current = this.minerClass.ordinal();
        if (current > 0) {
            this.minerClass = MinerLevel.values()[current - 1];
            this.sendMessage("Demoted to " + this.minerClass.name() + ".");
        }
    }

    public void reportClass() {
        this.sendMessage("Current rank: " + this.minerClass.name());
    }

    // Required for Goals
    public NpcInventory getInventory() {
        return this.inventory;
    }

    public NpcJob getJob() {
        return currentJob;
    }

    public boolean isGuarding() {
        return currentJob == NpcJob.GUARD || alsoGuarding;
    }

    public MinerLevel getMinerClass() {
        return minerClass;
    }

    public PlayerEntity getFollowTarget() {
        return followTarget;
    }

    public void setFollowTarget(PlayerEntity target) {
        this.followTarget = target;
    }

    public boolean isMining() {
        return isMining;
    }

    public void setMining(boolean mining) {
        this.isMining = mining;
    }

    public boolean isRequestingTool() {
        return isRequestingTool;
    }

    public void setRequestingTool(boolean requesting) {
        this.isRequestingTool = requesting;
    }

    public void sendMessage(String message) {
        if (!this.getWorld().isClient) {
            this.getWorld().getPlayers().forEach(player -> {
                if (player.squaredDistanceTo(this) < 400) {
                    player.sendMessage(Text.literal("<" + this.getCustomName().getString() + "> " + message), false);
                }
            });
        }
    }

    public void setDelayedMessage(String msg, int delay) {
        this.queuedMessage = msg;
        this.messageDelayTimer = delay;
    }

    private void validateFollowTarget() {
        if (this.followTarget != null) {
            if (this.followTarget.isRemoved() || !this.followTarget.isAlive()
                    || this.followTarget.getWorld() != this.getWorld()) {
                this.followTarget = null;
                this.getNavigation().stop();
            }
        }
    }

    public static DefaultAttributeContainer.Builder createNpcAttributes() {
        return MobEntity.createMobAttributes()
                .add(EntityAttributes.GENERIC_MAX_HEALTH, 20.0)
                .add(EntityAttributes.GENERIC_MOVEMENT_SPEED, 0.3)
                .add(EntityAttributes.GENERIC_ATTACK_DAMAGE, 3.0)
                .add(EntityAttributes.GENERIC_FOLLOW_RANGE, 32.0);
    }

    // =============================================================
    // 5. NBT DATA
    // =============================================================
    @Override
    public void writeCustomDataToNbt(NbtCompound nbt) {
        super.writeCustomDataToNbt(nbt);
        nbt.putString("MinerClass", this.minerClass.name());
        nbt.putString("CurrentJob", this.currentJob.name());
        nbt.putBoolean("AlsoGuarding", this.alsoGuarding);
        nbt.putBoolean("IsRequestingTool", this.isRequestingTool);
        // Only guards have a post
        if (this.guardPost != null) {
            nbt.putLong("GuardPost", this.guardPost.asLong());
        }

        if (this.home != null) {
            nbt.putLong("Home", this.home.pos().asLong());
            nbt.putString("HomeWorld", this.home.dimension().getValue().toString());
        }

        nbt.putInt("SelectedSlot", this.inventory.getSelected());

        NbtList list = new NbtList();
        for (int i = 0; i < this.inventory.size(); ++i) {
            ItemStack stack = this.inventory.getStack(i);
            if (!stack.isEmpty()) {
                NbtCompound itemNbt = (NbtCompound) stack.encode(this.getRegistryManager());
                itemNbt.putByte("Slot", (byte) i);
                list.add(itemNbt);
            }
        }
        nbt.put("Inventory", list);
    }

    @Override
    public void readCustomDataFromNbt(NbtCompound nbt) {
        super.readCustomDataFromNbt(nbt);
        if (nbt.contains("CurrentJob")) {
            try {
                this.currentJob = NpcJob.valueOf(nbt.getString("CurrentJob"));
            } catch (Exception e) {
                this.currentJob = NpcJob.NONE;
            }
        }
        if (nbt.contains("MinerClass")) {
            try {
                this.minerClass = MinerLevel.valueOf(nbt.getString("MinerClass"));
            } catch (Exception e) {
                this.minerClass = MinerLevel.APPRENTICE;
            }
        }
        this.alsoGuarding = nbt.getBoolean("AlsoGuarding");
        this.isRequestingTool = nbt.getBoolean("IsRequestingTool");
        this.guardPost = nbt.contains("GuardPost") ? BlockPos.fromLong(nbt.getLong("GuardPost")) : null;

        if (nbt.contains("Home")) {
            this.home = GlobalPos.create(
                    RegistryKey.of(RegistryKeys.WORLD, Identifier.of(nbt.getString("HomeWorld"))),
                    BlockPos.fromLong(nbt.getLong("Home")));
        }

        NbtList list = nbt.getList("Inventory", 10);
        for (int i = 0; i < list.size(); ++i) {
            NbtCompound itemNbt = list.getCompound(i);
            int j = itemNbt.getByte("Slot") & 255;
            if (j < this.inventory.size()) {
                ItemStack stack = ItemStack.fromNbt(this.getRegistryManager(), itemNbt).orElse(ItemStack.EMPTY);
                this.inventory.setStack(j, stack);
            }
        }
        this.inventory.setSelected(nbt.getInt("SelectedSlot"));

        // Older saves kept the held item outside the inventory
        ItemStack oldHand = super.getEquippedStack(EquipmentSlot.MAINHAND);
        if (!oldHand.isEmpty()) {
            super.equipStack(EquipmentSlot.MAINHAND, ItemStack.EMPTY);
            this.inventory.holdNew(oldHand);
        }
    }
}