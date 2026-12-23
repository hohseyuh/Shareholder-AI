package com.hohseyuh.mcai.ai;

import com.google.gson.JsonArray;
import com.google.gson.JsonElement;
import com.google.gson.JsonObject;
import com.hohseyuh.mcai.entity.custom.SimpleNpcEntity;
import net.minecraft.block.BlockState;
import net.minecraft.enchantment.EnchantmentHelper;
import net.minecraft.enchantment.Enchantments;
import net.minecraft.entity.Entity;
import net.minecraft.entity.EquipmentSlot;
import net.minecraft.entity.ItemEntity;
import net.minecraft.entity.LivingEntity;
import net.minecraft.entity.ai.NoPenaltyTargeting;
import net.minecraft.entity.ai.goal.Goal;
import net.minecraft.entity.attribute.EntityAttributes;
import net.minecraft.entity.damage.DamageSource;
import net.minecraft.entity.player.PlayerEntity;
import net.minecraft.entity.projectile.WindChargeEntity;
import net.minecraft.item.ArmorItem;
import net.minecraft.item.ItemStack;
import net.minecraft.item.Items;
import net.minecraft.item.MaceItem;
import net.minecraft.registry.RegistryKeys;
import net.minecraft.server.world.ServerWorld;
import net.minecraft.sound.SoundEvents;
import net.minecraft.util.Hand;
import net.minecraft.util.math.BlockPos;
import net.minecraft.util.math.Vec3d;
import net.minecraft.world.WorldEvents;

import java.util.EnumSet;

/**
 * The body: carries out the one action the Python brain asked for and reports running, done or failed.
 * It makes no choices of its own.
 */
public class BrainActionGoal extends Goal {
    private static final double MINING_REACH_SQ = 20.25; // 4.5 blocks
    private static final int ATTACK_COOLDOWN = 15;
    private static final int MACE_COOLDOWN = 33; // the mace swings slowly
    private static final double LEAP_SPEED = 0.8; // about 4 blocks high
    private static final int WIND_BURST_LEVEL = 1; // 1 to 3, higher throws the NPC higher
    private static final double JUMP_SPEED = 0.42;
    private static final double LEAP_RANGE_SQ = 16.0;
    private static final int STUCK_LIMIT = 40; // ticks standing still before giving up

    private final SimpleNpcEntity npc;
    private JsonObject action = new JsonObject();
    private int id = 0;
    private String type = "wait";
    private String status = "done";

    private int ticks;
    private int stuckTicks;
    private int attackCooldown;
    private boolean leaping;
    private boolean windborne; // thrown up by wind, which also softens the landing
    private float breakingProgress;
    private BlockPos crackedBlock;

    public BrainActionGoal(SimpleNpcEntity npc) {
        this.npc = npc;
        this.setControls(EnumSet.of(Control.MOVE, Control.LOOK));
    }

    /** A known id only updates the details (a moving target); a new id starts a new action. */
    public void setAction(JsonObject newAction) {
        int newId = newAction.get("id").getAsInt();
        if (leaping && newId != this.id)
            return; // There is no turning back in the air. The brain asks again after the landing.
        this.action = newAction;
        if (newId != this.id) {
            reset();
            this.id = newId;
            this.type = newAction.get("type").getAsString();
            this.status = "running";
        }
    }

    public JsonObject report() {
        JsonObject report = new JsonObject();
        report.addProperty("id", id);
        report.addProperty("status", status);
        return report;
    }

    public boolean isWandering() {
        return type.equals("wander");
    }

    @Override
    public boolean canStart() {
        return npc.isBrainConnected() && status.equals("running") && !type.equals("wander") && !type.equals("wait");
    }

    @Override
    public boolean shouldContinue() {
        return canStart();
    }

    @Override
    public boolean shouldRunEveryTick() {
        return true;
    }

    @Override
    public void stop() {
        reset();
    }

    private void reset() {
        npc.getNavigation().stop();
        npc.setMining(false);
        if (crackedBlock != null)
            npc.getWorld().setBlockBreakingInfo(npc.getId(), crackedBlock, -1);
        crackedBlock = null;
        breakingProgress = 0;
        ticks = 0;
        stuckTicks = 0;
        leaping = false;
    }

    private void finish(boolean success) {
        status = success ? "done" : "failed";
        reset();
    }

    @Override
    public void tick() {
        if (attackCooldown > 0)
            attackCooldown--;
        if (!status.equals("running"))
            return; // Minecraft may tick a goal once more after it has finished
        switch (type) {
            case "moveTo" -> moveTo();
            case "moveAway" -> moveAway();
            case "attack" -> attack();
            case "mineBlock" -> mineBlock();
            case "pickUp" -> pickUp();
            case "equip" -> equip(action.get("slot").getAsInt());
            case "drop" -> drop(action.getAsJsonArray("slots"));
            default -> finish(false);
        }
        ticks++;
    }

    // --- Actions ---

    private void moveTo() {
        Vec3d target = readPos();
        if (npc.squaredDistanceTo(target) < 4.0)
            finish(true);
        else
            walkTo(target, action.get("speed").getAsDouble());
    }

    private void moveAway() {
        if (ticks % 20 != 0 && !npc.getNavigation().isIdle())
            return;
        Vec3d target = NoPenaltyTargeting.findFrom(npc, 16, 7, readPos());
        if (target != null)
            npc.getNavigation().startMovingTo(target.x, target.y, target.z, 1.5);
    }

    private void attack() {
        Entity entity = npc.getWorld().getEntityById(action.get("entity").getAsInt());
        if (!(entity instanceof LivingEntity target) || !target.isAlive()) {
            finish(true);
            return;
        }
        npc.getLookControl().lookAt(target, 30.0F, 30.0F);
        boolean wantsSmash = action.has("smash") && action.get("smash").getAsBoolean();
        if (wantsSmash && windborne && !npc.isOnGround())
            leaping = true; // Still up from the last Wind Burst: come down on the next enemy
        if (leaping) {
            smash(target);
            return;
        }
        if (wantsSmash && attackCooldown == 0 && npc.isOnGround()
                && npc.squaredDistanceTo(target) < LEAP_RANGE_SQ) {
            leaping = true;
            npc.getNavigation().stop();
            boolean windLaunch = action.has("windSlot") && throwWindChargeDown(action.get("windSlot").getAsInt());
            windborne = windLaunch;
            addWindBurst(npc.getMainHandStack());
            npc.setVelocity(0, windLaunch ? JUMP_SPEED : LEAP_SPEED, 0);
            npc.velocityDirty = true;
            return;
        }
        float reach = npc.getWidth() * 2.5F + target.getWidth();
        if (npc.squaredDistanceTo(target) > reach * reach) {
            walkTo(target.getPos(), 1.4);
            return;
        }
        npc.getNavigation().stop();
        stuckTicks = 0;
        if (attackCooldown == 0) {
            attackCooldown = holdsMace() ? MACE_COOLDOWN : ATTACK_COOLDOWN;
            npc.swingHand(Hand.MAIN_HAND);
            npc.tryAttack(target);
        }
    }

    /** In the air: steer over the target, then hit on the way down. Minecraft gives the fall bonus only to players. */
    private void smash(LivingEntity target) {
        Vec3d velocity = npc.getVelocity();
        Vec3d toTarget = target.getPos().subtract(npc.getPos());
        double distance = toTarget.horizontalLength();
        double drift = distance < 0.1 ? 0 : Math.min(0.3, distance * 0.3) / distance;
        npc.setVelocity(toTarget.x * drift, velocity.y, toTarget.z * drift);
        npc.velocityDirty = true;

        boolean falling = velocity.y < 0;
        if (falling && npc.getY() - target.getY() < 1.2 && distance < 2.0) {
            DamageSource source = npc.getDamageSources().mobAttack(npc);
            float damage = (float) npc.getAttributeValue(EntityAttributes.GENERIC_ATTACK_DAMAGE);
            if (npc.getMainHandStack().getItem() instanceof MaceItem mace)
                damage += mace.getBonusAttackDamage(target, damage, source);
            npc.swingHand(Hand.MAIN_HAND);
            target.damage(source, damage);
            npc.playSound(SoundEvents.ITEM_MACE_SMASH_GROUND, 1.0F, 1.0F);
            npc.getWorld().syncWorldEvent(WorldEvents.SMASH_ATTACK, target.getSteppingPos(), 750);
            npc.setVelocity(0, 0.01, 0);
            // Runs the mace's enchantments. Wind Burst needs the fall distance, so this comes before onLanding.
            EnchantmentHelper.onTargetDamaged((ServerWorld) npc.getWorld(), target, source);
            npc.onLanding(); // A smash that lands breaks the fall
            endLeap();
            windborne = npc.getVelocity().y > 0.1;
        } else if (falling && npc.isOnGround()) {
            endLeap(); // Missed
        }
    }

    /** The burst under its feet throws the NPC up, as it does for a player who jumps and throws one down. */
    private boolean throwWindChargeDown(int slot) {
        ItemStack stack = npc.getInventory().getStack(slot);
        if (!stack.isOf(Items.WIND_CHARGE))
            return false;
        stack.decrement(1);
        WindChargeEntity charge = new WindChargeEntity(npc.getWorld(), npc.getX(), npc.getY() + 0.6, npc.getZ(),
                new Vec3d(0, -1, 0));
        charge.setOwner(npc);
        charge.setVelocity(0, -1.5, 0);
        npc.getWorld().spawnEntity(charge);
        npc.swingHand(Hand.MAIN_HAND);
        npc.playSound(SoundEvents.ENTITY_WIND_CHARGE_THROW, 0.5F, 1.0F);
        return true;
    }

    private void endLeap() {
        leaping = false;
        attackCooldown = MACE_COOLDOWN;
    }

    /** True once per flight, so falling after a wind launch does not hurt. */
    public boolean takeSoftLanding() {
        boolean soft = windborne;
        windborne = false;
        return soft;
    }

    private void addWindBurst(ItemStack mace) {
        npc.getRegistryManager().get(RegistryKeys.ENCHANTMENT).getEntry(Enchantments.WIND_BURST)
                .filter(windBurst -> EnchantmentHelper.getLevel(windBurst, mace) == 0)
                .ifPresent(windBurst -> mace.addEnchantment(windBurst, WIND_BURST_LEVEL));
    }

    private boolean holdsMace() {
        return npc.getMainHandStack().getItem() instanceof MaceItem;
    }

    private void mineBlock() {
        Vec3d corner = readPos();
        BlockPos pos = BlockPos.ofFloored(corner);
        BlockState state = npc.getWorld().getBlockState(pos);
        if (!OreTargeting.isOre(state)) {
            finish(true); // Already gone
            return;
        }
        Vec3d center = pos.toCenterPos();
        npc.getLookControl().lookAt(center.x, center.y, center.z);
        if (npc.squaredDistanceTo(center) > MINING_REACH_SQ) {
            walkTo(center, 1.0);
            return;
        }
        npc.getNavigation().stop();
        npc.setMining(true);
        crackedBlock = pos;
        if (ticks % 6 == 0)
            npc.swingHand(Hand.MAIN_HAND);
        breakingProgress += npc.getMainHandStack().getMiningSpeedMultiplier(state)
                / state.getHardness(npc.getWorld(), pos) / 30f;
        npc.getWorld().setBlockBreakingInfo(npc.getId(), pos, (int) (breakingProgress * 10));
        if (breakingProgress >= 1.0f) {
            npc.getWorld().breakBlock(pos, true, npc);
            finish(true);
        }
    }

    private void pickUp() {
        Entity entity = npc.getWorld().getEntityById(action.get("entity").getAsInt());
        if (!(entity instanceof ItemEntity item) || !item.isAlive()) {
            finish(false);
            return;
        }
        if (npc.squaredDistanceTo(item) >= 4.0) {
            walkTo(item.getPos(), 1.2);
            return;
        }
        if (item.cannotPickup())
            return; // Freshly dropped, wait a moment
        int before = item.getStack().getCount();
        ItemStack rest = npc.getInventory().addStack(item.getStack().copy());
        npc.sendPickup(item, before - rest.getCount());
        if (rest.isEmpty())
            item.discard();
        else
            item.setStack(rest);
        finish(rest.isEmpty());
    }

    private void equip(int slot) {
        ItemStack stack = npc.getInventory().getStack(slot);
        if (stack.isEmpty()) {
            finish(false);
            return;
        }
        if (stack.getItem() instanceof ArmorItem armor) {
            npc.getInventory().setStack(slot, npc.getEquippedStack(armor.getSlotType()));
            npc.equipStack(armor.getSlotType(), stack);
        } else {
            if (stack.getItem() instanceof MaceItem)
                addWindBurst(stack);
            npc.getInventory().hold(slot);
        }
        finish(true);
    }

    private void drop(JsonArray slots) {
        PlayerEntity player = npc.getWorld().getClosestPlayer(npc, 16);
        if (player == null) {
            finish(false);
            return;
        }
        npc.getLookControl().lookAt(player);
        boolean dropped = false;
        for (JsonElement element : slots) {
            int slot = element.getAsInt(); // -1 is the hand
            ItemStack stack = slot < 0 ? npc.getMainHandStack() : npc.getInventory().getStack(slot);
            if (stack.isEmpty())
                continue;
            npc.dropItemToPlayer(player, stack);
            if (slot < 0)
                npc.equipStack(EquipmentSlot.MAINHAND, ItemStack.EMPTY);
            else
                npc.getInventory().setStack(slot, ItemStack.EMPTY);
            dropped = true;
        }
        npc.sendMessage(dropped ? "Here you go." : "I have nothing for you.");
        finish(true);
    }

    // --- Helpers ---

    private void walkTo(Vec3d target, double speed) {
        if (ticks % 10 == 0)
            npc.getNavigation().startMovingTo(target.x, target.y, target.z, speed);
        stuckTicks = npc.getNavigation().isIdle() ? stuckTicks + 1 : 0;
        if (stuckTicks > STUCK_LIMIT)
            finish(false);
    }

    private Vec3d readPos() {
        JsonArray pos = action.getAsJsonArray("pos");
        return new Vec3d(pos.get(0).getAsDouble(), pos.get(1).getAsDouble(), pos.get(2).getAsDouble());
    }
}
