package com.hohseyuh.mcai.network;

import com.google.gson.JsonArray;
import com.google.gson.JsonElement;
import com.google.gson.JsonObject;
import com.google.gson.JsonParser;
import com.hohseyuh.mcai.entity.ModEntities;
import com.hohseyuh.mcai.entity.custom.SimpleNpcEntity;
import net.minecraft.entity.Entity;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.world.ServerWorld;
import net.minecraft.text.Text;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

/**
 * Sends what every NPC senses to the Python brain and hands the replies back to the NPCs.
 * The request runs off the game thread, so a slow or missing brain never freezes the game.
 */
public class BrainLink {
    private static final URI THINK_URL = URI.create("http://127.0.0.1:8000/think");
    private static final int THINK_INTERVAL = 5; // ticks, so 4 times a second
    private static final int RETRY_INTERVAL = 20; // ticks, while the brain is away
    private static final double REASON_RANGE = 20.0;

    private final HttpClient client = HttpClient.newBuilder()
            .version(HttpClient.Version.HTTP_1_1)
            .connectTimeout(Duration.ofSeconds(1))
            .build();
    private List<SimpleNpcEntity> known = new ArrayList<>(); // alive last tick
    private final List<JsonObject> deaths = new ArrayList<>(); // not yet told to the brain
    private boolean waiting;
    private int nextRequest;

    public void tick(MinecraftServer server) {
        List<SimpleNpcEntity> npcs = new ArrayList<>();
        for (ServerWorld world : server.getWorlds())
            npcs.addAll(world.getEntitiesByType(ModEntities.SIMPLE_NPC, Entity::isAlive));

        for (SimpleNpcEntity npc : known) {
            if (npc.isDead())
                deaths.add(NpcSenses.describeDeath(npc));
        }
        known = npcs;

        if (server.getTicks() % THINK_INTERVAL == 0)
            showReasons(server, npcs);
        if (npcs.isEmpty() && deaths.isEmpty() || waiting || server.getTicks() < nextRequest)
            return;

        waiting = true;
        Map<String, SimpleNpcEntity> asked = new HashMap<>();
        Map<SimpleNpcEntity, List<String>> orders = new HashMap<>();
        JsonArray senses = new JsonArray();
        for (SimpleNpcEntity npc : npcs) {
            List<String> heard = npc.takeHeard();
            asked.put(npc.getUuidAsString(), npc);
            orders.put(npc, heard);
            senses.add(NpcSenses.describe(npc, heard));
        }
        JsonObject world = new JsonObject();
        world.addProperty("tick", server.getTicks());
        world.addProperty("night", server.getOverworld().isNight());
        world.add("npcs", senses);
        List<JsonObject> reported = List.copyOf(deaths);
        JsonArray lost = new JsonArray();
        reported.forEach(lost::add);
        world.add("deaths", lost);

        HttpRequest request = HttpRequest.newBuilder(THINK_URL)
                .timeout(Duration.ofSeconds(2))
                .header("Content-Type", "application/json")
                .POST(HttpRequest.BodyPublishers.ofString(world.toString()))
                .build();
        client.sendAsync(request, HttpResponse.BodyHandlers.ofString())
                .whenComplete((response, error) -> server.execute(() -> {
                    waiting = false;
                    boolean answered = error == null && response.statusCode() == 200 && apply(response.body(), asked);
                    if (answered)
                        deaths.removeAll(reported);
                    else
                        orders.forEach(SimpleNpcEntity::hearAgain);
                    nextRequest = server.getTicks() + (answered ? THINK_INTERVAL : RETRY_INTERVAL);
                }));
    }

    private boolean apply(String body, Map<String, SimpleNpcEntity> asked) {
        try {
            for (Map.Entry<String, JsonElement> reply : JsonParser.parseString(body).getAsJsonObject().entrySet()) {
                SimpleNpcEntity npc = asked.get(reply.getKey());
                if (npc != null && npc.isAlive())
                    npc.applyThought(reply.getValue().getAsJsonObject());
            }
            return true;
        } catch (RuntimeException e) {
            System.err.println("Bad reply from the brain: " + e);
            return false;
        }
    }

    /** Shows each player, above the hotbar, why the nearest NPC does what it does. */
    private void showReasons(MinecraftServer server, List<SimpleNpcEntity> npcs) {
        server.getPlayerManager().getPlayerList().forEach(player -> npcs.stream()
                .filter(npc -> npc.getWorld() == player.getWorld() && npc.distanceTo(player) < REASON_RANGE)
                .min(Comparator.comparingDouble(npc -> npc.squaredDistanceTo(player)))
                .ifPresent(npc -> player.sendMessage(Text.literal(npc.getReason()), true)));
    }
}
