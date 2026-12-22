# Shareholder AI on Horizon

The NPC from the Fabric mod, rewritten as a native mod for [Horizon](https://github.com/horizon-rust/horizon),
the Rust version of Minecraft. It is separate from the Fabric mod in `src/`.

Not run in a real game yet. It compiles against Horizon's mod API, its unit tests pass, and Horizon's own
package check accepts it. The NPC's movement, mining and fighting are untested.

## Run it

You need the Horizon launcher, signed in to an account that owns Minecraft: Java Edition. The mod is pinned to
Horizon commit `c666da0c` (Nightly of 2026-12-20, **Minecraft 26.3**), because no mod SDK was published for a
26.4.1 build at the time of writing.

1. `horizon-launcher versions` lists the releases. Install the Nightly built from `c666da0` with
   `horizon-launcher install <TAG>`, and make an instance that uses it.
2. From the repository's root, build the mod into that instance. This runs the mod's code with your rights:

   ```sh
   horizon-launcher native-build horizon-mod --instance <INSTANCE> --trust-native-code
   ```

3. Play, open a world with commands allowed, and run `/summon mcai:simple_npc`.
4. For voice, start `python_server/main.py` as before. The mod asks `127.0.0.1:8000` for commands twice a second.

## Commands

Say these in chat (or by voice) within 15 blocks of an NPC. The first match in this order wins.

| Words | What it does |
| --- | --- |
| follow | Follows you |
| stop, stay, wait | Stops following |
| mine, miner | Mines ores within 8 blocks that it can see, best value first |
| guard, protect | Guards this spot against hostile mobs within 15 blocks |
| relax, no job | Drops its job |
| drop, loot, stash | Brings you its backpack |
| unequip, give tool | Brings you the item in its hand |
| promote, demote | Changes its rank: each rank allows one better tier of pickaxe |

A miner needs a pickaxe. Throw one near it: a new NPC is an apprentice, so stone or worse until you promote it.

## Different from the Fabric mod

- It looks like a wandering trader. Horizon mobs copy a vanilla mob's body, and a player-shaped one needs its own renderer.
- "give tool" always hands over the tool. In the Fabric mod it handed over the backpack first.
- It leaves an ore or item alone for 30 seconds after failing to reach it for 10.
- The voice server's "job none" works.
- NPCs without a guard post save normally.

## Work on it

```sh
cargo install --locked --git https://github.com/horizon-rust/horizon cargo-horizon-mod
cd horizon-mod
cargo horizon-mod check   # fetches the pinned SDK into .horizon/
cargo test
```

`src/logic.rs` holds the rules (commands, ranks, ore values), `src/npc.rs` the behaviour, `src/save.rs` what is
saved with the world, `src/voice.rs` the link to the Python server.
