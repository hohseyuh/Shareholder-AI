package com.hohseyuh.mcai.network;

import com.google.gson.JsonArray;
import com.google.gson.JsonNull;
import com.google.gson.JsonObject;
import com.hohseyuh.mcai.ai.OreTargeting;
import com.hohseyuh.mcai.entity.custom.SimpleNpcEntity;
import net.minecraft.block.BlockState;
import net.minecraft.entity.Entity;
import net.minecraft.entity.EquipmentSlot;
import net.minecraft.entity.ItemEntity;
import net.minecraft.entity.mob.Angerable;
import net.minecraft.entity.damage.DamageSource;
import net.minecraft.entity.mob.HostileEntity;
import net.minecraft.entity.mob.MobEntity;
import net.minecraft.entity.mob.Monster;
import net.minecraft.entity.player.PlayerEntity;
import net.minecraft.item.ItemStack;
import net.minecraft.registry.Registries;
import net.minecraft.util.math.BlockPos;
import net.minecraft.util.math.Vec3d;
import net.minecraft.world.World;

import java.util.List;

/** Describes what an NPC senses as JSON, for the Python brain. */
public final class NpcSenses {
    private static final double ENEMY_RANGE = 16.0;
    private static final double MOB_RANGE = 9.0;
    private static final double ITEM_RANGE = 10.0;
    private static final double PLAYER_RANGE = 64.0;
    private static final int MAX_HEADROOM = 12;
    private static final EquipmentSlot[] ARMOR = { EquipmentSlot.HEAD, EquipmentSlot.CHEST, EquipmentSlot.LEGS,
            EquipmentSlot.FEET };

    private NpcSenses() {
    }

    public static JsonObject describe(SimpleNpcEntity npc, List<String> heard) {
        BlockPos post = npc.getGuardPost();
        ItemStack hand = npc.getMainHandStack();
        PlayerEntity player = npc.getWorld().getClosestPlayer(npc, PLAYER_RANGE);

        JsonObject senses = new JsonObject();
        senses.addProperty("id", npc.getUuidAsString());
        senses.addProperty("name", npc.getName().getString());
        senses.addProperty("menuOpen", npc.isMenuOpen());
        senses.addProperty("resync", !npc.isBrainConnected());
        senses.addProperty("health", npc.getHealth());
        senses.addProperty("maxHealth", npc.getMaxHealth());
        senses.add("pos", pos(npc.getPos()));
        senses.addProperty("recentlyHurt", npc.getRecentDamageSource() != null);
        senses.addProperty("job", npc.getJob().name());
        senses.addProperty("guarding", npc.isGuarding());
        senses.addProperty("following", npc.getFollowTarget() != null);
        senses.add("guardPost", post == null ? JsonNull.INSTANCE : pos(post.toBottomCenterPos()));
        senses.addProperty("rank", npc.getMinerClass().name());
        senses.addProperty("hand", hand.isEmpty() ? null : name(hand));
        senses.addProperty("headroom", headroom(npc));
        senses.add("action", npc.reportAction());
        senses.add("player", player == null ? JsonNull.INSTANCE : locate(npc, player));

        senses.addProperty("hurtBy", attackerOf(npc));

        World world = npc.getWorld();
        senses.addProperty("weather", world.isThundering() ? "thunder" : world.isRaining() ? "rain" : "clear");
        senses.addProperty("underground", npc.getY() < world.getSeaLevel() - 5 && !world.isSkyVisible(npc.getBlockPos()));
        senses.addProperty("playerSneaking", player != null && player.isSneaking() && npc.distanceTo(player) < 6);
        senses.addProperty("hitByPlayer",
                npc.getRecentDamageSource() != null && npc.getRecentDamageSource().getAttacker() instanceof PlayerEntity);

        // Every mob it can see, friendly ones too, just to have an opinion about them
        JsonArray mobs = new JsonArray();
        for (MobEntity mob : world.getEntitiesByClass(MobEntity.class, npc.getBoundingBox().expand(MOB_RANGE),
                mob -> !(mob instanceof SimpleNpcEntity) && mob.isAlive() && npc.getVisibilityCache().canSee(mob))) {
            JsonObject entry = locate(npc, mob);
            entry.addProperty("type", Registries.ENTITY_TYPE.getId(mob.getType()).getPath());
            entry.addProperty("friendly", !(mob instanceof Monster));
            mobs.add(entry);
        }
        senses.add("mobs", mobs);

        JsonArray words = new JsonArray();
        heard.forEach(words::add);
        senses.add("heard", words);

        JsonArray inventory = new JsonArray();
        for (int slot = 0; slot < npc.getInventory().size(); slot++) {
            ItemStack stack = npc.getInventory().getStack(slot);
            if (stack.isEmpty() || slot == npc.getInventory().getSelected())
                continue; // The selected slot is the hand
            JsonObject entry = new JsonObject();
            entry.addProperty("slot", slot);
            entry.addProperty("item", name(stack));
            inventory.add(entry);
        }
        senses.add("inventory", inventory);

        JsonArray armor = new JsonArray();
        for (EquipmentSlot slot : ARMOR) {
            if (!npc.getEquippedStack(slot).isEmpty())
                armor.add(slot.getName());
        }
        senses.add("armor", armor);

        JsonArray enemies = new JsonArray();
        for (HostileEntity enemy : npc.getWorld().getEntitiesByClass(HostileEntity.class,
                npc.getBoundingBox().expand(ENEMY_RANGE), Entity::isAlive)) {
            if (enemy instanceof Angerable && enemy.getTarget() == null)
                continue; // A calm enderman or zombified piglin
            JsonObject entry = locate(npc, enemy);
            entry.addProperty("type", Registries.ENTITY_TYPE.getId(enemy.getType()).getPath());
            entry.addProperty("health", enemy.getHealth());
            entry.addProperty("visible", npc.getVisibilityCache().canSee(enemy));
            enemies.add(entry);
        }
        senses.add("enemies", enemies);

        JsonArray items = new JsonArray();
        for (ItemEntity item : npc.getWorld().getEntitiesByClass(ItemEntity.class,
                npc.getBoundingBox().expand(ITEM_RANGE), Entity::isAlive)) {
            JsonObject entry = locate(npc, item);
            entry.addProperty("item", name(item.getStack()));
            items.add(entry);
        }
        senses.add("items", items);

        JsonArray ores = new JsonArray();
        for (BlockPos ore : npc.getVisibleOres()) {
            BlockState state = npc.getWorld().getBlockState(ore);
            if (!OreTargeting.isOre(state))
                continue; // Mined since the last scan
            JsonObject entry = new JsonObject();
            entry.addProperty("type", Registries.BLOCK.getId(state.getBlock()).getPath());
            entry.add("pos", pos(Vec3d.of(ore)));
            ores.add(entry);
        }
        senses.add("ores", ores);
        return senses;
    }

    /** What the brain should learn from an NPC that just died. */
    public static JsonObject describeDeath(SimpleNpcEntity npc) {
        JsonObject death = new JsonObject();
        death.addProperty("id", npc.getUuidAsString());
        death.addProperty("name", npc.getName().getString());
        death.addProperty("by", attackerOf(npc));
        return death;
    }

    /** The type of hostile mob behind the last hit, or null if it was a fall, a player and so on. */
    private static String attackerOf(SimpleNpcEntity npc) {
        DamageSource source = npc.getRecentDamageSource();
        return source != null && source.getAttacker() instanceof HostileEntity mob
                ? Registries.ENTITY_TYPE.getId(mob.getType()).getPath() : null;
    }

    /** Free blocks above the NPC, so the brain knows how high it can leap. */
    private static int headroom(SimpleNpcEntity npc) {
        int blocks = 0;
        while (blocks < MAX_HEADROOM
                && npc.getWorld().isSpaceEmpty(npc, npc.getBoundingBox().offset(0, blocks + 1, 0)))
            blocks++;
        return blocks;
    }

    private static JsonObject locate(SimpleNpcEntity npc, Entity entity) {
        JsonObject entry = new JsonObject();
        entry.addProperty("entity", entity.getId());
        entry.add("pos", pos(entity.getPos()));
        entry.addProperty("distance", npc.distanceTo(entity));
        return entry;
    }

    private static JsonArray pos(Vec3d pos) {
        JsonArray array = new JsonArray();
        array.add(pos.x);
        array.add(pos.y);
        array.add(pos.z);
        return array;
    }

    private static String name(ItemStack stack) {
        return Registries.ITEM.getId(stack.getItem()).getPath();
    }
}
