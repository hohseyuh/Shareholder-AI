//! The rules that need no game: commands, ranks, ore values and item tiers.

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub enum Job {
    #[default]
    None,
    Miner,
    Guard,
}

impl Job {
    pub fn name(self) -> &'static str {
        match self {
            Self::None => "NONE",
            Self::Miner => "MINER",
            Self::Guard => "GUARD",
        }
    }

    pub fn parse(name: &str) -> Option<Self> {
        [Self::None, Self::Miner, Self::Guard]
            .into_iter()
            .find(|job| job.name() == name)
    }
}

/// Rank `n` may use tools up to tier `n`.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Rank(u8);

const RANKS: [&str; 5] = ["NOVICE", "APPRENTICE", "JOURNEYMAN", "EXPERT", "MASTER"];

impl Default for Rank {
    fn default() -> Self {
        Self(1)
    }
}

impl Rank {
    pub fn name(self) -> &'static str {
        RANKS[usize::from(self.0)]
    }

    pub fn parse(name: &str) -> Option<Self> {
        RANKS
            .iter()
            .position(|rank| *rank == name)
            .map(|i| Self(i as u8))
    }

    pub fn promoted(self) -> Option<Self> {
        (usize::from(self.0) + 1 < RANKS.len()).then(|| Self(self.0 + 1))
    }

    pub fn demoted(self) -> Option<Self> {
        self.0.checked_sub(1).map(Self)
    }

    pub fn allows(self, tier: u8) -> bool {
        tier <= self.0
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Command {
    Follow,
    Stop,
    SetJob(Job),
    GiveLoot,
    GiveTool,
    Promote,
    Demote,
}

/// What a line of chat or a voice intent asks for. The first match wins, in the Fabric mod's order.
pub fn parse_command(line: &str) -> Option<Command> {
    const TABLE: [(&[&str], Command); 9] = [
        (&["follow"], Command::Follow),
        (&["stop", "stay", "wait"], Command::Stop),
        (&["mine"], Command::SetJob(Job::Miner)),
        (&["guard", "protect"], Command::SetJob(Job::Guard)),
        // "job none" is what the Python intent resolver sends.
        (&["relax", "no job", "job none"], Command::SetJob(Job::None)),
        (&["drop", "loot", "stash"], Command::GiveLoot),
        (&["unequip", "give tool"], Command::GiveTool),
        (&["promote"], Command::Promote),
        (&["demote"], Command::Demote),
    ];
    let line = line.to_lowercase();
    TABLE
        .into_iter()
        .find(|(words, _)| words.iter().any(|word| line.contains(word)))
        .map(|(_, command)| command)
}

fn path(id: &str) -> &str {
    id.split_once(':').map_or(id, |(_, path)| path)
}

/// `minecraft:iron_pickaxe` as `iron pickaxe`.
pub fn plain_name(id: &str) -> String {
    path(id).replace('_', " ")
}

/// How much an ore is worth to a miner; `None` for any other block.
pub fn ore_value(block: &str) -> Option<i32> {
    let path = path(block);
    if path == "ancient_debris" {
        return Some(100);
    }
    let ore = path.strip_suffix("_ore")?;
    Some(match ore.strip_prefix("deepslate_").unwrap_or(ore) {
        "diamond" => 80,
        "emerald" => 70,
        "gold" => 50,
        "iron" => 40,
        "redstone" | "lapis" => 30,
        "coal" | "copper" => 10,
        _ => 5,
    })
}

pub fn ore_score(value: i32, distance: f64) -> f64 {
    f64::from(value) / (distance + 1.0)
}

/// Ores worth telling the player about when they can't be mined.
pub const PRECIOUS: i32 = 50;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum ArmorPiece {
    Helmet,
    Chestplate,
    Leggings,
    Boots,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Gear {
    Pickaxe(u8),
    Sword(u8),
    Armor(ArmorPiece),
}

fn tier(material: &str) -> Option<u8> {
    Some(match material {
        "wooden" | "golden" => 0,
        "stone" | "copper" => 1,
        "iron" => 2,
        "diamond" => 3,
        "netherite" => 4,
        _ => return None,
    })
}

pub fn gear(item: &str) -> Option<Gear> {
    let (material, kind) = path(item).rsplit_once('_')?;
    Some(match kind {
        "pickaxe" => Gear::Pickaxe(tier(material)?),
        "sword" => Gear::Sword(tier(material)?),
        "helmet" => Gear::Armor(ArmorPiece::Helmet),
        "chestplate" => Gear::Armor(ArmorPiece::Chestplate),
        "leggings" => Gear::Armor(ArmorPiece::Leggings),
        "boots" => Gear::Armor(ArmorPiece::Boots),
        _ => return None,
    })
}

pub fn pickaxe_tier(item: &str) -> Option<u8> {
    match gear(item) {
        Some(Gear::Pickaxe(tier)) => Some(tier),
        _ => None,
    }
}

pub fn sword_tier(item: &str) -> Option<u8> {
    match gear(item) {
        Some(Gear::Sword(tier)) => Some(tier),
        _ => None,
    }
}

/// Damage per blow: 3 bare-handed, plus the sword's vanilla bonus.
pub fn blow_damage(hand: Option<&str>) -> f32 {
    3.0 + hand
        .and_then(sword_tier)
        .map_or(0.0, |tier| 3.0 + f32::from(tier))
}

fn is_mining_loot(item: &str) -> bool {
    const WORDS: [&str; 12] = [
        "raw", "ore", "diamond", "emerald", "ancient", "scrap", "ingot", "coal", "flint", "iron",
        "gold", "copper",
    ];
    WORDS.iter().any(|word| path(item).contains(word))
}

/// Whether an NPC with this job, rank and hand item goes to fetch a dropped `item`.
pub fn wants(job: Job, rank: Rank, hand: Option<&str>, item: &str) -> bool {
    match (job, gear(item)) {
        (Job::None, _) => false,
        (Job::Miner, Some(Gear::Pickaxe(tier))) => {
            rank.allows(tier) && hand.and_then(pickaxe_tier).is_none_or(|held| tier > held)
        }
        (Job::Miner, _) => is_mining_loot(item),
        (Job::Guard, Some(Gear::Sword(tier))) => {
            hand.and_then(sword_tier).is_none_or(|held| tier > held)
        }
        (Job::Guard, Some(Gear::Armor(_))) => true,
        (Job::Guard, _) => false,
    }
}

pub fn dist_sq(a: [f64; 3], b: [f64; 3]) -> f64 {
    (0..3).map(|i| (a[i] - b[i]).powi(2)).sum()
}

pub fn center(block: [i32; 3]) -> [f64; 3] {
    block.map(|c| f64::from(c) + 0.5)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn chat_lines_map_to_commands() {
        for (line, want) in [
            ("Follow me!", Some(Command::Follow)),
            ("please WAIT here", Some(Command::Stop)),
            ("be a miner", Some(Command::SetJob(Job::Miner))),
            ("protect this", Some(Command::SetJob(Job::Guard))),
            ("relax bro", Some(Command::SetJob(Job::None))),
            ("stash it", Some(Command::GiveLoot)),
            ("give tool", Some(Command::GiveTool)),
            ("promote", Some(Command::Promote)),
            ("demote", Some(Command::Demote)),
            ("hello there", None),
            ("", None),
        ] {
            assert_eq!(parse_command(line), want, "{line:?}");
        }
    }

    #[test]
    fn every_python_intent_is_understood() {
        for (intent, want) in [
            ("job miner", Command::SetJob(Job::Miner)),
            ("job guard", Command::SetJob(Job::Guard)),
            ("job none", Command::SetJob(Job::None)),
            ("follow", Command::Follow),
            ("stay", Command::Stop),
            ("give loot", Command::GiveLoot),
            ("unequip", Command::GiveTool),
        ] {
            assert_eq!(parse_command(intent), Some(want), "{intent:?}");
        }
    }

    #[test]
    fn ranks_climb_and_stop_at_both_ends() {
        let mut rank = Rank::default();
        assert_eq!(rank.name(), "APPRENTICE");
        assert!(rank.allows(1) && !rank.allows(2));
        while let Some(next) = rank.promoted() {
            rank = next;
        }
        assert_eq!(rank.name(), "MASTER");
        assert!(rank.allows(4));
        while let Some(next) = rank.demoted() {
            rank = next;
        }
        assert_eq!(rank.name(), "NOVICE");
        assert_eq!(Rank::parse("EXPERT").map(Rank::name), Some("EXPERT"));
        assert_eq!(Rank::parse("BOSS"), None);
    }

    #[test]
    fn ores_have_values_and_stone_has_none() {
        assert_eq!(ore_value("minecraft:deepslate_diamond_ore"), Some(80));
        assert_eq!(ore_value("minecraft:ancient_debris"), Some(100));
        assert_eq!(ore_value("minecraft:nether_quartz_ore"), Some(5));
        assert_eq!(ore_value("minecraft:stone"), None);
        assert!(ore_score(80, 3.0) > ore_score(10, 0.0));
    }

    #[test]
    fn miners_and_guards_want_different_drops() {
        let rank = Rank::default();
        assert!(wants(Job::Miner, rank, None, "minecraft:stone_pickaxe"));
        assert!(!wants(Job::Miner, rank, None, "minecraft:iron_pickaxe"));
        let stone = Some("minecraft:stone_pickaxe");
        assert!(!wants(Job::Miner, rank, stone, "minecraft:wooden_pickaxe"));
        assert!(wants(Job::Miner, rank, stone, "minecraft:raw_iron"));
        assert!(!wants(Job::Miner, rank, stone, "minecraft:dirt"));
        assert!(wants(Job::Guard, rank, stone, "minecraft:iron_sword"));
        assert!(wants(Job::Guard, rank, None, "minecraft:leather_boots"));
        assert!(!wants(Job::Guard, rank, None, "minecraft:raw_iron"));
        assert!(!wants(Job::None, rank, None, "minecraft:diamond"));
    }

    #[test]
    fn swords_hit_harder_than_fists() {
        assert_eq!(blow_damage(None), 3.0);
        assert_eq!(blow_damage(Some("minecraft:stick")), 3.0);
        assert_eq!(blow_damage(Some("minecraft:iron_sword")), 8.0);
    }
}
