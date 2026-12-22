//! The Shareholder AI NPC (`mcai:simple_npc`) as a Horizon native mod. Players command it in chat, or by
//! voice through the Python server. Make one with `/summon mcai:simple_npc`.
mod logic;
mod npc;
mod save;
mod voice;

use logic::{Command, dist_sq, parse_command};
use mod_api::{
    self, EntityInteractEvent, EntityJoinLevelEvent, Flow, Hooks, HostSide, InteractionResult,
    LevelRef, LevelTickPostEvent, PlayerAdvancementDoneEvent, PlayerRef, ServerChatEvent,
    ServerHost, ServerStartedEvent, ServerStoppingEvent,
};
use npc::Npc;
use std::sync::{Mutex, MutexGuard, PoisonError};
use voice::Voice;

const KIND: &str = "mcai:simple_npc";
/// How far, on each axis, NPCs hear a player.
const HEARING: f64 = 15.0;
const TAUNT_RANGE_SQ: f64 = 50.0 * 50.0;

/// Something a player did, answered on their level's next tick.
enum Request {
    Command(u128, Command),
    Advancement(u128),
}

#[derive(Default)]
struct State {
    npcs: Vec<Npc>,
    /// Entities that joined and have no [`Npc`] yet, with the ticks left to find them.
    joined: Vec<(u32, u8)>,
    requests: Vec<Request>,
    voice: Option<Voice>,
}

#[derive(Default)]
struct Mod(Mutex<State>);

impl Mod {
    fn state(&self) -> MutexGuard<'_, State> {
        self.0.lock().unwrap_or_else(PoisonError::into_inner)
    }
}

#[mod_api::horizon_mod]
impl Hooks for Mod {
    fn server_started(&self, _: &mut dyn ServerHost, _: &mut ServerStartedEvent) {
        *self.state() = State {
            voice: Voice::start()
                .inspect_err(|error| eprintln!("mcai: no voice commands: {error}"))
                .ok(),
            ..State::default()
        };
    }

    fn server_stopping(&self, _: &mut dyn ServerHost, _: &mut ServerStoppingEvent) {
        *self.state() = State::default();
    }

    fn entity_join_level(
        &self,
        _: &mut dyn ServerHost,
        event: &mut EntityJoinLevelEvent<'_>,
    ) -> Flow {
        if event.kind == KIND {
            self.state().joined.push((event.entity, 100));
        }
        Flow::Continue
    }

    fn server_chat(&self, _: &mut dyn ServerHost, event: &mut ServerChatEvent<'_>) -> Flow {
        if let Some(command) = parse_command(event.raw_text) {
            self.state()
                .requests
                .push(Request::Command(event.player, command));
        }
        Flow::Continue
    }

    fn player_advancement_done(
        &self,
        _: &mut dyn ServerHost,
        event: &mut PlayerAdvancementDoneEvent<'_>,
    ) {
        // Recipe unlocks are advancements too, and the game never announces them.
        if !event.advancement.contains("recipes/") {
            self.state()
                .requests
                .push(Request::Advancement(event.player));
        }
    }

    /// The body is a trader's: without this a click would open its trades.
    fn entity_interact(
        &self,
        _: HostSide,
        event: &mut EntityInteractEvent<'_>,
    ) -> Option<InteractionResult> {
        (event.kind == KIND).then_some(InteractionResult::Consume)
    }

    fn level_tick_post(&self, host: HostSide, event: &mut LevelTickPostEvent) {
        if let HostSide::Server(host) = host {
            self.tick(host, event.level);
        }
    }
}

impl Mod {
    fn tick(&self, host: &mut dyn ServerHost, level: LevelRef) {
        // Host calls can run this mod's other hooks, so the lock is never held across one.
        let (joined, requests, spoken, npcs) = {
            let mut state = self.state();
            let spoken = state.voice.as_ref().and_then(Voice::next);
            let (here, elsewhere) = std::mem::take(&mut state.npcs)
                .into_iter()
                .partition(|npc: &Npc| npc.level() == level);
            state.npcs = elsewhere;
            let requests = std::mem::take(&mut state.requests);
            (std::mem::take(&mut state.joined), requests, spoken, here)
        };
        let mut npcs: Vec<Npc> = npcs;

        let mut not_here = Vec::new();
        for (id, ticks_left) in joined {
            let entity = host
                .entity(id)
                .filter(|entity| entity.level(host) == Some(level));
            match entity.and_then(|entity| Npc::wake(host, level, entity)) {
                Some(npc) => {
                    npcs.retain(|old| old.id() != id);
                    npcs.push(npc);
                }
                None if ticks_left > 0 => not_here.push((id, ticks_left - 1)),
                None => {}
            }
        }

        let mut requests = requests;
        if let Some(command) = spoken.as_deref().and_then(parse_command)
            && let Some(player) = host.players().server_players().first()
        {
            requests.push(Request::Command(player.uuid(), command));
        }
        let mut other_levels = Vec::new();
        for request in requests {
            let (Request::Command(uuid, _) | Request::Advancement(uuid)) = request;
            let Some(player) = host.player(uuid) else {
                continue;
            };
            if player.level(host) == Some(level) {
                answer(host, &mut npcs, player, &request);
            } else {
                other_levels.push(request);
            }
        }

        npcs.retain_mut(|npc| npc.tick(host));

        let mut state = self.state();
        state.npcs.append(&mut npcs);
        state.joined.append(&mut not_here);
        state.requests.append(&mut other_levels);
    }
}

fn answer(host: &mut dyn ServerHost, npcs: &mut [Npc], player: PlayerRef, request: &Request) {
    let Some(at) = player.entity().position(host) else {
        return;
    };
    for npc in npcs {
        let Some(pos) = npc.position(host) else {
            continue;
        };
        match request {
            Request::Command(_, command) => {
                if (0..3).all(|axis| (pos[axis] - at[axis]).abs() <= HEARING) {
                    npc.obey(host, player, *command);
                }
            }
            Request::Advancement(_) => {
                if dist_sq(pos, at) < TAUNT_RANGE_SQ {
                    npc.say(host, "gamemode'u bagla");
                }
            }
        }
    }
}
