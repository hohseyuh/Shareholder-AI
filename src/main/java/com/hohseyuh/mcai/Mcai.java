package com.hohseyuh.mcai;

import com.hohseyuh.mcai.ai.NpcJob;
import com.hohseyuh.mcai.entity.ModEntities;
import com.hohseyuh.mcai.entity.Respawner;
import com.hohseyuh.mcai.entity.custom.SimpleNpcEntity;
import com.hohseyuh.mcai.mixin.MobEntityAccessor;
import com.hohseyuh.mcai.network.BrainLink;
import net.fabricmc.api.ModInitializer;
import net.fabricmc.fabric.api.command.v2.CommandRegistrationCallback;
import net.fabricmc.fabric.api.event.lifecycle.v1.ServerEntityEvents;
import net.fabricmc.fabric.api.event.lifecycle.v1.ServerLifecycleEvents;
import net.fabricmc.fabric.api.event.lifecycle.v1.ServerTickEvents;
import net.fabricmc.fabric.api.message.v1.ServerMessageEvents;
import net.fabricmc.fabric.api.object.builder.v1.entity.FabricDefaultAttributeRegistry;
import net.minecraft.entity.ai.goal.ActiveTargetGoal;
import net.minecraft.entity.mob.Angerable;
import net.minecraft.entity.mob.HostileEntity;
import net.minecraft.entity.player.PlayerEntity;
import net.minecraft.server.command.CommandManager;
import net.minecraft.server.network.ServerPlayerEntity;
import net.minecraft.text.Text;
import net.minecraft.util.math.Box;

import java.util.List;

public class Mcai implements ModInitializer {
    public static final String MOD_ID = "mcai";
    private static BrainLink brainLink;

    @Override
    public void onInitialize() {
        ModEntities.registerModEntities();
        FabricDefaultAttributeRegistry.register(ModEntities.SIMPLE_NPC, SimpleNpcEntity.createNpcAttributes());

        // 1. Connect to the Python brain. Voice orders reach the brain directly.
        ServerLifecycleEvents.SERVER_STARTED.register(server -> {
            brainLink = new BrainLink();
        });
        ServerTickEvents.END_SERVER_TICK.register(server -> brainLink.tick(server));

        // Dead NPCs come back
        ServerTickEvents.END_SERVER_TICK.register(Respawner::tick);
        ServerLifecycleEvents.SERVER_STOPPING.register(Respawner::finish);

        // "/npcs clear" removes them all without a trace
        CommandRegistrationCallback.EVENT.register((dispatcher, registries, environment) -> dispatcher.register(
                CommandManager.literal("npcs").requires(source -> source.hasPermissionLevel(2))
                        .then(CommandManager.literal("clear").executes(context -> {
                            int count = Respawner.clear(context.getSource().getServer());
                            context.getSource().sendFeedback(() -> Text.literal("Removed " + count + " NPCs"), false);
                            return count;
                        }))));

        // 2. Hostile mobs hunt NPCs too, after players. Neutral ones (endermen, zombified piglins) do not.
        ServerEntityEvents.ENTITY_LOAD.register((entity, world) -> {
            if (entity instanceof HostileEntity mob && !(mob instanceof Angerable))
                ((MobEntityAccessor) mob).mcai$getTargetSelector()
                        .add(3, new ActiveTargetGoal<>(mob, SimpleNpcEntity.class, true));
        });

        // 3. Chat Listener (Passes text to the shared handler)
        ServerMessageEvents.CHAT_MESSAGE.register((message, sender, params) -> {
            if (sender == null)
                return;
            // Execute on Main Thread
            sender.getServer().execute(() -> {
                handleCommand(sender, message.getContent().getString());
            });
        });
    }

    /**
     * Chat goes to the Python brain. NPCs without a brain use the Java keywords.
     */
    public static void handleCommand(ServerPlayerEntity sender, String rawCommand) {
        if (sender == null || rawCommand == null || rawCommand.isEmpty())
            return;

        Box box = sender.getBoundingBox().expand(15.0); // 15 Block Radius
        List<SimpleNpcEntity> npcs = sender.getWorld().getEntitiesByClass(SimpleNpcEntity.class, box, e -> true);

        for (SimpleNpcEntity npc : npcs) {
            if (npc.isBrainConnected())
                npc.hear(rawCommand);
        }
        npcs.removeIf(SimpleNpcEntity::isBrainConnected);
        javaCommand(npcs, sender, rawCommand);
    }

    public static void javaCommand(List<SimpleNpcEntity> npcs, PlayerEntity sender, String rawCommand) {
        if (npcs.isEmpty() || sender == null)
            return;

        String lower = rawCommand.toLowerCase().trim();
        System.out.println("Processing Command: " + lower); // Debug log

        // --- MOVEMENT ---
        if (lower.contains("follow")) {
            npcs.forEach(npc -> {
                npc.setFollowTarget(sender);
                npc.sendMessage("Following you!");
            });
            return;
        }
        if (lower.contains("stop") || lower.contains("stay") || lower.contains("wait")) {
            npcs.forEach(npc -> {
                npc.setFollowTarget(null);
                npc.getNavigation().stop();
                npc.sendMessage("Stopping.");
            });
            return;
        }

        // --- JOBS ---
        if (lower.contains("miner") || lower.contains("mine")) {
            npcs.forEach(npc -> npc.setJob(NpcJob.MINER));
            return;
        }
        if (lower.contains("guard") || lower.contains("protect")) {
            npcs.forEach(npc -> npc.setJob(NpcJob.GUARD));
            return;
        }
        if (lower.contains("relax") || lower.contains("no job")) {
            npcs.forEach(npc -> npc.setJob(NpcJob.NONE));
            return;
        }

        // --- ACTIONS ---
        if (lower.contains("drop") || lower.contains("loot") || lower.contains("stash")) {
            npcs.forEach(npc -> npc.commandDropLoot(sender));
            return;
        }
        if (lower.contains("unequip") || lower.contains("give tool")) {
            npcs.forEach(npc -> npc.commandUnequip(sender));
            return;
        }

        // --- RANKS ---
        if (lower.contains("promote")) {
            npcs.forEach(SimpleNpcEntity::promote);
            return;
        }
        if (lower.contains("demote")) {
            npcs.forEach(SimpleNpcEntity::demote);
            return;
        }
    }
}