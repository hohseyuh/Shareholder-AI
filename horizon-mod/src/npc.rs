//! One NPC's behaviour, run once per tick from the level.
//!
//! The game keeps only the head-turning and swimming goals. Everything else is decided here, because
//! breaking blocks and hurting other mobs needs the server's host, which a goal doesn't get.
use crate::logic::{
    ArmorPiece, Command, Gear, Job, PRECIOUS, blow_damage, center, dist_sq, gear, ore_score,
    ore_value, pickaxe_tier, plain_name, sword_tier, wants,
};
use crate::save::{SAVED, Saved};
use mod_api::{
    BlockKey, ClipBlock, ClipFluid, EntityRef, EquipmentSlot, GoalSpec, Hand, Holder,
    HostBlockStates, ItemStack, LevelRef, LivingRef, MobRef, PlayerRef, ServerHost, Text,
};
use std::collections::HashMap;
use std::hash::{BuildHasher, RandomState};

const NAMES: [&str; 4] = ["Cavid", "Elvin", "Ruslan", "Qedim"];
const PACK_SLOTS: usize = 27;
const VOICE_RANGE_SQ: f64 = 400.0;

const ORE_RADIUS: i32 = 8;
const MINE_REACH_SQ: f64 = 20.25;
const ORE_LOST_SQ: f64 = 225.0;
/// A miner that is following won't start on an ore further than this from its player.
const LEASH_SQ: f64 = 256.0;
const GUARD_RADIUS: f64 = 15.0;
const CHASE_SQ: f64 = GUARD_RADIUS * GUARD_RADIUS * 1.5;
/// Ticks of walking before an ore or item counts as unreachable, and how long it is then left alone.
const PATIENCE: i64 = 200;
const GIVE_UP_FOR: i64 = 600;

#[derive(Clone, Copy, PartialEq)]
enum Handover {
    Loot,
    Tool,
}

struct Dig {
    pos: [i32; 3],
    progress: f32,
    started: i64,
}

struct Fetch {
    item: EntityRef,
    started: i64,
}

#[derive(Clone, Copy, PartialEq, Eq, Hash)]
enum Skipped {
    Ore([i32; 3]),
    Item(u32),
}

pub struct Npc {
    entity: EntityRef,
    living: LivingRef,
    mob: MobRef,
    level: LevelRef,
    name: String,
    saved: Saved,
    pack: Vec<ItemStack>,
    age: i64,
    follow: Option<u128>,
    following: bool,
    handover: Option<(u128, Handover)>,
    dig: Option<Dig>,
    fetch: Option<Fetch>,
    enemy: Option<LivingRef>,
    next_blow: i64,
    fleeing_until: i64,
    next_ore_scan: i64,
    next_teaser: i64,
    skipped: HashMap<Skipped, i64>,
    ore_values: HashMap<BlockKey, Option<i32>>,
}

/// A random number in 0..1. It doesn't draw from the world's own random, so it moves no game outcome.
fn random() -> f64 {
    (RandomState::new().hash_one(()) >> 11) as f64 / (1u64 << 53) as f64
}

fn item_id(host: &dyn ServerHost, stack: &ItemStack) -> String {
    stack.item().id(host)
}

impl Npc {
    /// Takes over an entity that has just joined: its own goals go, its saved state comes back.
    pub fn wake(host: &mut dyn ServerHost, level: LevelRef, entity: EntityRef) -> Option<Self> {
        let mob = host.mob(entity)?;
        let mut saved = SAVED
            .get(&mut *host, Holder::Entity(entity.id()))
            .inspect_err(|error| {
                eprintln!("mcai: NPC {} has no readable save: {error:?}", entity.id())
            })
            .unwrap_or_default();
        for goal in mob.goals(host)? {
            mob.remove_goal(host, goal.id);
        }
        for goal in mob.target_goals(host)? {
            mob.remove_target_goal(host, goal.id);
        }
        mob.add_goal(host, 0, &GoalSpec::Float);
        let look = GoalSpec::LookAtPlayer {
            range: 8.0,
            probability: 0.02,
            only_horizontal: false,
            mobs: false,
            only: None,
        };
        mob.add_goal(host, 6, &look);
        mob.add_goal(host, 7, &GoalSpec::RandomLookAround);
        mob.set_persistence_required(host);
        mob.set_can_pick_up_loot(host, false);

        let first_time = !saved.named;
        if first_time {
            let name = NAMES[(random() * NAMES.len() as f64) as usize];
            let _ = entity.set_custom_name(host, Some(Text::literal(name)));
            entity.set_custom_name_visible(host, true);
            saved.named = true;
        }
        let pack = saved
            .pack
            .iter()
            .filter_map(|stack| ItemStack::from_saved_nbt(host, stack))
            .collect();
        let npc = Self {
            entity,
            living: mob.living(),
            mob,
            level,
            name: entity.name(host).unwrap_or_else(|| "NPC".to_owned()),
            saved,
            pack,
            age: 0,
            follow: None,
            following: false,
            handover: None,
            dig: None,
            fetch: None,
            enemy: None,
            next_blow: 0,
            fleeing_until: 0,
            next_ore_scan: 0,
            next_teaser: 0,
            skipped: HashMap::new(),
            ore_values: HashMap::new(),
        };
        if first_time {
            npc.save(host);
        }
        Some(npc)
    }

    pub fn id(&self) -> u32 {
        self.entity.id()
    }

    pub fn level(&self) -> LevelRef {
        self.level
    }

    pub fn position(&self, host: &dyn ServerHost) -> Option<[f64; 3]> {
        self.entity.position(host)
    }

    pub fn say(&self, host: &mut dyn ServerHost, message: &str) {
        let Some(at) = self.position(host) else {
            return;
        };
        for player in self.level.online_players(host).unwrap_or_default() {
            if player
                .entity()
                .distance_to_sqr(host, at)
                .is_some_and(|d| d < VOICE_RANGE_SQ)
            {
                let _ = player.tell(host, Text::literal(format!("<{}> {message}", self.name)));
            }
        }
    }

    fn save(&self, host: &mut dyn ServerHost) {
        let mut saved = self.saved.clone();
        saved.pack = self
            .pack
            .iter()
            .filter_map(|stack| stack.to_saved_nbt(host))
            .collect();
        if let Err(error) = SAVED.set(host, Holder::Entity(self.id()), saved) {
            eprintln!("mcai: {} can't be saved: {error:?}", self.name);
        }
    }

    pub fn obey(&mut self, host: &mut dyn ServerHost, player: PlayerRef, command: Command) {
        match command {
            Command::Follow => {
                self.follow = Some(player.uuid());
                self.say(host, "Following you!");
            }
            Command::Stop => {
                self.follow = None;
                self.mob.stop(host);
                self.say(host, "Stopping.");
            }
            Command::SetJob(job) => self.set_job(host, job),
            Command::GiveLoot => {
                self.handover = Some((player.uuid(), Handover::Loot));
                self.say(host, "Emptying backpack.");
            }
            Command::GiveTool => {
                self.handover = Some((player.uuid(), Handover::Tool));
                self.say(host, "Bringing you my tool.");
            }
            Command::Promote => {
                if let Some(rank) = self.saved.rank.promoted() {
                    self.saved.rank = rank;
                    self.save(host);
                    self.say(host, &format!("Promoted to {}!", rank.name()));
                }
            }
            Command::Demote => {
                if let Some(rank) = self.saved.rank.demoted() {
                    self.saved.rank = rank;
                    self.save(host);
                    self.say(host, &format!("Demoted to {}.", rank.name()));
                }
            }
        }
    }

    fn set_job(&mut self, host: &mut dyn ServerHost, job: Job) {
        self.drop_tasks(host);
        self.mob.stop(host);
        self.saved.job = job;
        self.saved.guard_post = match job {
            Job::Guard => self.entity.block_position(host),
            Job::None | Job::Miner => None,
        };
        self.next_ore_scan = 0;
        self.save(host);
        self.say(host, &format!("Job changed to: {}", job.name()));
        if job == Job::Guard {
            self.say(host, "I will guard this spot.");
        }
    }

    fn drop_tasks(&mut self, host: &mut dyn ServerHost) {
        self.stop_digging(host);
        self.fetch = None;
        self.enemy = None;
    }

    /// Runs one tick; false once the NPC is gone.
    pub fn tick(&mut self, host: &mut dyn ServerHost) -> bool {
        let Some(at) = self.position(host) else {
            return false;
        };
        if self.living.alive(host) != Some(true) {
            self.stop_digging(host);
            return false;
        }
        self.age += 1;
        let age = self.age;
        self.skipped.retain(|_, until| *until > age);
        self.check_follow(host);

        if self.hand_over(host, at) {
            self.drop_tasks(host);
        } else if self.fight(host, at) || self.flee(host, at) || self.pick_up(host, at) {
            self.stop_digging(host);
        } else if !(self.mine(host, at) || self.patrol(host, at) || self.keep_up(host, at)) {
            self.wander(host, at);
        }
        true
    }

    fn every(&self, ticks: i64) -> bool {
        self.age % ticks == 0
    }

    fn hand(&self, host: &dyn ServerHost) -> Option<ItemStack> {
        self.living.equipment(host, EquipmentSlot::MainHand)
    }

    fn hand_id(&self, host: &dyn ServerHost) -> Option<String> {
        self.hand(host).map(|stack| item_id(host, &stack))
    }

    /// A player who is alive and in this level.
    fn player_here(&self, host: &dyn ServerHost, uuid: u128) -> Option<PlayerRef> {
        let player = host.player(uuid)?;
        (player.level(host) == Some(self.level) && player.entity().is_alive(host) == Some(true))
            .then_some(player)
    }

    fn check_follow(&mut self, host: &mut dyn ServerHost) {
        if let Some(uuid) = self.follow
            && self.player_here(host, uuid).is_none()
        {
            self.follow = None;
            self.mob.stop(host);
        }
    }

    // --- Handing items over ---

    fn hand_over(&mut self, host: &mut dyn ServerHost, at: [f64; 3]) -> bool {
        let Some((uuid, what)) = self.handover else {
            return false;
        };
        let target = self
            .player_here(host, uuid)
            .and_then(|p| p.entity().position(host));
        let Some(player_at) = target else {
            self.handover = None;
            return false;
        };
        if dist_sq(at, player_at) > 9.0 {
            if self.every(5) {
                self.mob.move_to(host, player_at, 1.3);
            }
            return true;
        }
        self.mob.stop(host);
        self.handover = None;
        match what {
            Handover::Loot => {
                let loot = std::mem::take(&mut self.pack);
                let line = if loot.is_empty() {
                    "I have nothing for you."
                } else {
                    "There is my loot."
                };
                for stack in loot {
                    self.throw_to(host, stack, at, player_at, uuid);
                }
                self.save(host);
                self.say(host, line);
            }
            Handover::Tool => match self.hand(host) {
                Some(tool) => {
                    let name = plain_name(&item_id(host, &tool));
                    if self
                        .living
                        .set_equipment(host, EquipmentSlot::MainHand, None)
                        == Ok(true)
                    {
                        self.throw_to(host, tool, at, player_at, uuid);
                        self.say(host, &format!("Here is my {name}"));
                    }
                }
                None => self.say(host, "I have nothing for you."),
            },
        }
        true
    }

    fn throw_to(
        &self,
        host: &mut dyn ServerHost,
        stack: ItemStack,
        at: [f64; 3],
        to: [f64; 3],
        player: u128,
    ) {
        let Ok(Some(drop)) = self.entity.spawn_at_location(host, stack, 1.3) else {
            eprintln!("mcai: {} couldn't drop an item", self.name);
            return;
        };
        let away = [to[0] - at[0], to[1] + 1.6 - at[1], to[2] - at[2]];
        let length = away.iter().map(|d| d * d).sum::<f64>().sqrt().max(0.01);
        drop.set_velocity(host, away.map(|d| d / length * 0.3));
        if let Some(item) = host.item_entity(drop) {
            // Only that player can take it, so the NPC doesn't fetch its own gift back.
            item.set_target(host, Some(player));
            item.set_pickup_delay(host, 10);
        }
    }

    // --- Danger ---

    fn flee(&mut self, host: &mut dyn ServerHost, at: [f64; 3]) -> bool {
        let burning = self.entity.is_on_fire(host) == Some(true);
        let hurt = self.entity.hurt_time(host).is_some_and(|ticks| ticks > 0);
        if self.age >= self.fleeing_until {
            if !burning && !hurt {
                return false;
            }
            self.fleeing_until = self.age + 40;
            self.walk_somewhere(host, at, 5.0, 1.5);
        }
        true
    }

    fn walk_somewhere(&self, host: &mut dyn ServerHost, at: [f64; 3], range: f64, speed: f64) {
        let [dx, dz] = [(); 2].map(|()| (random() * 2.0 - 1.0) * range);
        self.mob
            .move_to(host, [at[0] + dx, at[1], at[2] + dz], speed);
    }

    fn wander(&self, host: &mut dyn ServerHost, at: [f64; 3]) {
        if self.mob.is_done(host) == Some(true) && random() < 1.0 / 120.0 {
            self.walk_somewhere(host, at, 10.0, 1.0);
        }
    }

    // --- Guard ---

    fn fight(&mut self, host: &mut dyn ServerHost, at: [f64; 3]) -> bool {
        let Some(post) = self
            .saved
            .guard_post
            .filter(|_| self.saved.job == Job::Guard)
        else {
            return false;
        };
        let post = center(post);
        if let Some(enemy) = self.enemy {
            let enemy_at = enemy
                .entity()
                .position(host)
                .filter(|_| enemy.alive(host) == Some(true));
            match enemy_at {
                None => self.enemy = None,
                Some(enemy_at) if dist_sq(enemy_at, post) > CHASE_SQ => {
                    self.enemy = None;
                    self.mob.stop(host);
                    self.say(host, "Enemy escaped.");
                }
                Some(_) => {}
            }
        }
        if self.enemy.is_none() && self.every(20) {
            self.enemy = self.nearest_threat(host, post);
            if let Some(enemy) = self.enemy {
                let kind = enemy
                    .entity()
                    .kind(host)
                    .map(|kind| plain_name(&kind.id(host)));
                self.say(
                    host,
                    &format!("Engaging {}!", kind.as_deref().unwrap_or("enemy")),
                );
                self.draw_sword(host);
            }
        }
        let Some(enemy) = self.enemy else {
            return false;
        };
        let Some(enemy_at) = enemy.entity().position(host) else {
            return false;
        };
        let eyes = enemy.entity().eye_position(host).unwrap_or(enemy_at);
        self.mob.look_at(host, eyes);
        if self.every(5) {
            self.mob.move_to(host, enemy_at, 1.2);
        }
        let width = enemy
            .entity()
            .dimensions(host)
            .map_or(0.6, |[width, _]| width);
        let reach = 0.6 * 2.5 + width;
        if self.age >= self.next_blow && dist_sq(at, enemy_at) <= reach * reach {
            self.next_blow = self.age + 15;
            self.living.swing(host, Hand::Main, false);
            let damage = blow_damage(self.hand_id(host).as_deref());
            let me = Some(self.entity);
            enemy
                .entity()
                .hurt(host, "minecraft:mob_attack", damage, me, me);
        }
        true
    }

    fn nearest_threat(&self, host: &dyn ServerHost, post: [f64; 3]) -> Option<LivingRef> {
        let min = post.map(|c| c - GUARD_RADIUS);
        let max = post.map(|c| c + GUARD_RADIUS);
        self.level
            .entities_in(host, min, max)?
            .into_iter()
            .filter(|entity| {
                entity
                    .kind(host)
                    .is_some_and(|kind| host.entity_type_is_enemy(&kind.id(host)))
            })
            .filter_map(|entity| host.living(entity))
            .filter(|living| living.alive(host) == Some(true))
            .filter_map(|living| Some((living.entity().distance_to_sqr(host, post)?, living)))
            .min_by(|a, b| a.0.total_cmp(&b.0))
            .map(|(_, living)| living)
    }

    fn draw_sword(&mut self, host: &mut dyn ServerHost) {
        let held = self.hand_id(host).as_deref().and_then(sword_tier);
        let best = self.best_in_pack(host, sword_tier);
        if let Some((slot, tier)) = best
            && held.is_none_or(|held| tier > held)
        {
            let name = plain_name(&item_id(host, &self.pack[slot]));
            if self.swap_hand_with_pack(host, slot) {
                self.say(host, &format!("Drawing {name}!"));
            }
        }
    }

    fn patrol(&mut self, host: &mut dyn ServerHost, at: [f64; 3]) -> bool {
        let Some(post) = self
            .saved
            .guard_post
            .filter(|_| self.saved.job == Job::Guard)
        else {
            return false;
        };
        let post = center(post);
        if dist_sq(at, post) <= 100.0 {
            return false;
        }
        if self.every(10) {
            self.mob.move_to(host, post, 1.0);
        }
        true
    }

    // --- Backpack ---

    fn best_in_pack(
        &self,
        host: &dyn ServerHost,
        tier: fn(&str) -> Option<u8>,
    ) -> Option<(usize, u8)> {
        self.pack
            .iter()
            .enumerate()
            .filter_map(|(slot, stack)| Some((slot, tier(&item_id(host, stack))?)))
            .max_by_key(|(_, tier)| *tier)
    }

    fn swap_hand_with_pack(&mut self, host: &mut dyn ServerHost, slot: usize) -> bool {
        let held = self.hand(host);
        let drawn = self.pack[slot].clone();
        if self
            .living
            .set_equipment(host, EquipmentSlot::MainHand, Some(drawn))
            != Ok(true)
        {
            return false;
        }
        match held {
            Some(held) => self.pack[slot] = held,
            None => {
                self.pack.remove(slot);
            }
        }
        self.save(host);
        true
    }

    /// Puts as much of `stack` as fits in the backpack; the rest comes back.
    fn stow(&mut self, host: &dyn ServerHost, stack: ItemStack) -> Option<ItemStack> {
        let max = host.max_stack_size(stack.item()).unwrap_or(1);
        let mut left = stack.count();
        for packed in &mut self.pack {
            if packed.same_item(&stack) && packed.same_components(&stack) {
                let moved = left.min(max.saturating_sub(packed.count()));
                if moved > 0 && packed.grow(moved).is_ok() {
                    left -= moved;
                }
            }
        }
        let taken = stack.count() - left;
        let rest = if taken == 0 {
            Some(stack)
        } else {
            stack.shrink(taken)
        }?;
        if self.pack.len() < PACK_SLOTS {
            self.pack.push(rest);
            return None;
        }
        Some(rest)
    }

    // --- Picking things up ---

    fn pick_up(&mut self, host: &mut dyn ServerHost, at: [f64; 3]) -> bool {
        if self.fetch.is_none() && self.every(10) && self.saved.job != Job::None {
            self.fetch = self.nearest_wanted_item(host, at).map(|item| Fetch {
                item,
                started: self.age,
            });
        }
        let Some(Fetch { item, started }) = self.fetch else {
            return false;
        };
        let stack = host.item_entity(item).and_then(|item| item.stack(host));
        let (Some(item_at), Some(stack)) = (item.position(host), stack) else {
            self.fetch = None;
            return false;
        };
        if self.age - started > PATIENCE {
            self.skip(Skipped::Item(item.id()));
            self.fetch = None;
            return false;
        }
        self.mob.look_at(host, item_at);
        if dist_sq(at, item_at) < 4.0 {
            self.fetch = None;
            self.mob.stop(host);
            self.take(host, item, stack);
        } else if (self.age - started) % 10 == 0 {
            self.mob.move_to(host, item_at, 1.2);
        }
        true
    }

    fn nearest_wanted_item(&self, host: &dyn ServerHost, at: [f64; 3]) -> Option<EntityRef> {
        let hand = self.hand_id(host);
        self.level
            .entities_in(host, at.map(|c| c - 10.0), at.map(|c| c + 10.0))?
            .into_iter()
            .filter(|entity| !self.skipped.contains_key(&Skipped::Item(entity.id())))
            .filter(|entity| {
                host.item_entity(*entity).is_some_and(|item| {
                    item.target(host).is_none()
                        && item.stack(host).is_some_and(|stack| {
                            let id = item_id(host, &stack);
                            wants(self.saved.job, self.saved.rank, hand.as_deref(), &id)
                        })
                })
            })
            .filter_map(|entity| Some((entity.distance_to_sqr(host, at)?, entity)))
            .min_by(|a, b| a.0.total_cmp(&b.0))
            .map(|(_, entity)| entity)
    }

    fn take(&mut self, host: &mut dyn ServerHost, item: EntityRef, stack: ItemStack) {
        let id = item_id(host, &stack);
        let slot = match gear(&id) {
            Some(Gear::Pickaxe(_)) if self.saved.job == Job::Miner => Some(EquipmentSlot::MainHand),
            Some(Gear::Sword(_)) if self.saved.job == Job::Guard => Some(EquipmentSlot::MainHand),
            Some(Gear::Armor(piece)) => Some(match piece {
                ArmorPiece::Helmet => EquipmentSlot::Head,
                ArmorPiece::Chestplate => EquipmentSlot::Chest,
                ArmorPiece::Leggings => EquipmentSlot::Legs,
                ArmorPiece::Boots => EquipmentSlot::Feet,
            })
            .filter(|slot| self.living.equipment(host, *slot).is_none()),
            _ => None,
        };
        let left = match slot {
            Some(slot) => {
                let old = self.living.equipment(host, slot);
                if self.living.set_equipment(host, slot, Some(stack.clone())) == Ok(true) {
                    if slot == EquipmentSlot::MainHand {
                        self.say(host, &format!("Equipping {}", plain_name(&id)));
                    } else {
                        self.say(host, "Putting on armor.");
                    }
                    old.and_then(|old| self.stow(host, old))
                } else {
                    Some(stack)
                }
            }
            None => self.stow(host, stack),
        };
        match left {
            None => {
                item.discard(host);
            }
            Some(left) => {
                // No room: what is left stays on the ground.
                if let Some(item) = host.item_entity(item) {
                    let _ = item.set_stack(host, left);
                }
                self.skip(Skipped::Item(item.id()));
            }
        }
        self.save(host);
    }

    fn skip(&mut self, what: Skipped) {
        self.skipped.insert(what, self.age + GIVE_UP_FOR);
    }

    // --- Mining ---

    fn mine(&mut self, host: &mut dyn ServerHost, at: [f64; 3]) -> bool {
        if self.saved.job != Job::Miner {
            return false;
        }
        if let Some(uuid) = self.follow
            && let Some(player) = self.player_here(host, uuid)
            && player
                .entity()
                .distance_to_sqr(host, at)
                .is_some_and(|d| d > LEASH_SQ)
        {
            self.stop_digging(host);
            return false;
        }
        if self.dig.is_none() && self.age >= self.next_ore_scan {
            self.look_for_ore(host, at);
        }
        let Some(Dig {
            pos,
            progress,
            started,
        }) = self.dig
        else {
            return false;
        };

        let target = center(pos);
        let distance = dist_sq(at, target);
        let state = self.level.block_state(host, pos);
        let block = self.level.block(host, pos);
        let still_ore = block.is_some_and(|block| self.value_of(host, block).is_some());
        let Some(state) = state.filter(|_| still_ore && distance < ORE_LOST_SQ) else {
            self.stop_digging(host);
            return false;
        };
        self.mob.look_at(host, target);
        if distance > MINE_REACH_SQ {
            if self.age - started > PATIENCE {
                self.skip(Skipped::Ore(pos));
                self.stop_digging(host);
            } else if (self.age - started) % 5 == 0 {
                self.mob.move_to(host, target, 1.0);
            }
            return true;
        }

        self.mob.stop(host);
        let tool = self.hand(host);
        let speed = self
            .level
            .block_break_speed(host, pos, tool.as_ref())
            .unwrap_or(1.0);
        let hardness = host.block_states().destroy_speed(state).unwrap_or(-1.0);
        if hardness < 0.0 {
            self.skip(Skipped::Ore(pos));
            self.stop_digging(host);
            return true;
        }
        let progress = progress
            + if hardness > 0.0 {
                speed / hardness / 30.0
            } else {
                1.0
            };
        if self.every(5) {
            self.living.swing(host, Hand::Main, false);
        }
        if progress < 1.0 {
            self.level
                .set_break_progress(host, self.id() as i32, pos, (progress * 10.0) as i32);
            self.dig = Some(Dig {
                pos,
                progress,
                started,
            });
            return true;
        }
        self.stop_digging(host);
        let broken = self.level.destroy_block_with_entity(
            host,
            pos,
            true,
            Some(self.entity),
            tool.as_ref(),
            false,
        );
        if !matches!(broken, Ok(Some(_))) {
            // Something protects this block.
            self.skip(Skipped::Ore(pos));
        }
        self.next_ore_scan = 0;
        true
    }

    fn stop_digging(&mut self, host: &mut dyn ServerHost) {
        if let Some(dig) = self.dig.take() {
            self.level
                .set_break_progress(host, self.id() as i32, dig.pos, -1);
        }
    }

    fn value_of(&mut self, host: &dyn ServerHost, block: BlockKey) -> Option<i32> {
        *self
            .ore_values
            .entry(block)
            .or_insert_with(|| ore_value(&block.id(host)))
    }

    /// Starts on the best ore in sight, or complains about a precious one no tool here can mine.
    fn look_for_ore(&mut self, host: &mut dyn ServerHost, at: [f64; 3]) {
        self.next_ore_scan = self.age + 20;
        let Some(eyes) = self.entity.eye_position(host) else {
            return;
        };
        let origin = at.map(|c| c.floor() as i32);
        let mut ores = Vec::new();
        for dx in -ORE_RADIUS..=ORE_RADIUS {
            for dy in -ORE_RADIUS..=ORE_RADIUS {
                for dz in -ORE_RADIUS..=ORE_RADIUS {
                    if dx * dx + dy * dy + dz * dz > ORE_RADIUS * ORE_RADIUS {
                        continue;
                    }
                    let pos = [origin[0] + dx, origin[1] + dy, origin[2] + dz];
                    let Some(block) = self.level.block(host, pos) else {
                        continue;
                    };
                    if let Some(value) = self.value_of(host, block)
                        && !self.skipped.contains_key(&Skipped::Ore(pos))
                    {
                        let score = ore_score(value, dist_sq(at, center(pos)).sqrt());
                        ores.push((score, value, pos, block));
                    }
                }
            }
        }
        ores.sort_by(|a, b| b.0.total_cmp(&a.0));

        let mut teaser = None;
        for (_, value, pos, block) in ores {
            if !self.sees(host, eyes, pos) {
                continue;
            }
            match self.tool_for(host, pos) {
                Some(slot) => {
                    let ready = slot.is_none_or(|slot| self.swap_hand_with_pack(host, slot));
                    if ready {
                        self.dig = Some(Dig {
                            pos,
                            progress: 0.0,
                            started: self.age,
                        });
                        return;
                    }
                }
                None if value >= PRECIOUS && teaser.is_none() => teaser = Some((pos, block)),
                None => {}
            }
        }
        if let Some((pos, block)) = teaser
            && self.age >= self.next_teaser
        {
            self.next_teaser = self.age + 200;
            self.mob.look_at(host, center(pos));
            let name = plain_name(&block.id(host));
            self.say(host, &format!("I see {name} but can't mine it!"));
        }
    }

    fn sees(&self, host: &dyn ServerHost, eyes: [f64; 3], pos: [i32; 3]) -> bool {
        self.level
            .clip(
                host,
                eyes,
                center(pos),
                ClipBlock::Collider,
                ClipFluid::None,
            )
            .is_some_and(|hit| hit.miss || hit.block == pos)
    }

    /// The pickaxe to mine `pos` with: `Some(None)` is the one in hand, `Some(Some(slot))` one in the
    /// backpack, `None` when no pickaxe this rank may use gets the drop.
    fn tool_for(&self, host: &dyn ServerHost, pos: [i32; 3]) -> Option<Option<usize>> {
        let state = self.level.block_state(host, pos)?;
        let works = |stack: &ItemStack| {
            pickaxe_tier(&item_id(host, stack)).is_some_and(|tier| self.saved.rank.allows(tier))
                && host.block_states().is_correct_tool_for_drops(state, stack) == Some(true)
        };
        if self.hand(host).is_some_and(|held| works(&held)) {
            return Some(None);
        }
        self.pack.iter().position(works).map(Some)
    }

    // --- Following ---

    fn keep_up(&mut self, host: &mut dyn ServerHost, at: [f64; 3]) -> bool {
        let target = self
            .follow
            .and_then(|uuid| self.player_here(host, uuid))
            .and_then(|player| player.entity().position(host));
        let Some(target) = target else {
            self.following = false;
            return false;
        };
        let distance = dist_sq(at, target);
        if self.following && distance <= 9.0 {
            self.following = false;
            self.mob.stop(host);
        } else if distance > 36.0 {
            self.following = true;
        }
        if self.following && self.every(10) {
            self.mob.move_to(host, target, 1.0);
        }
        true
    }
}
