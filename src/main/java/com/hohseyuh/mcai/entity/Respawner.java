package com.hohseyuh.mcai.entity;

import com.hohseyuh.mcai.ai.MinerLevel;
import com.hohseyuh.mcai.entity.custom.SimpleNpcEntity;
import net.minecraft.entity.Entity;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.world.ServerWorld;
import net.minecraft.text.Text;
import net.minecraft.util.math.BlockPos;
import net.minecraft.util.math.GlobalPos;

import java.util.ArrayList;
import java.util.List;

/**
 * Brings dead NPCs back at the place where they first appeared. They keep their name and rank,
 * but not their items or orders. What they learned lives in the Python brain, under their name.
 */
public class Respawner {
    private static final int DELAY = 100; // ticks

    private record Fallen(GlobalPos home, Text name, MinerLevel rank, int returnTick) {
    }

    private static final List<Fallen> waiting = new ArrayList<>();

    public static void add(MinecraftServer server, SimpleNpcEntity npc) {
        waiting.add(new Fallen(npc.getHome(), npc.getName(), npc.getMinerClass(), server.getTicks() + DELAY));
    }

    public static void tick(MinecraftServer server) {
        returnAll(server, server.getTicks());
    }

    /** Nobody may be lost because the world was closed while they were waiting. */
    public static void finish(MinecraftServer server) {
        returnAll(server, Integer.MAX_VALUE);
        waiting.clear();
    }

    /** Removes every NPC, also those waiting to come back. Returns how many. */
    public static int clear(MinecraftServer server) {
        int count = waiting.size();
        waiting.clear();
        for (ServerWorld world : server.getWorlds()) {
            for (SimpleNpcEntity npc : world.getEntitiesByType(ModEntities.SIMPLE_NPC, Entity::isAlive)) {
                npc.discard();
                count++;
            }
        }
        return count;
    }

    private static void returnAll(MinecraftServer server, int tick) {
        waiting.removeIf(fallen -> {
            if (fallen.returnTick() > tick)
                return false;
            respawn(server, fallen);
            return true;
        });
    }

    private static void respawn(MinecraftServer server, Fallen fallen) {
        ServerWorld world = server.getWorld(fallen.home().dimension());
        SimpleNpcEntity npc = world == null ? null : ModEntities.SIMPLE_NPC.create(world);
        if (npc == null)
            return;
        BlockPos pos = fallen.home().pos();
        world.getChunk(pos); // Loads it, in case nobody is near
        do { // Upwards, if something was built there meanwhile
            npc.refreshPositionAndAngles(pos, npc.getRandom().nextFloat() * 360, 0);
            pos = pos.up();
        } while (!world.isSpaceEmpty(npc) && pos.getY() < world.getTopY());
        npc.returnAs(fallen.name(), fallen.rank(), fallen.home());
        world.spawnEntity(npc);
    }
}
