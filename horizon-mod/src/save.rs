//! What an NPC keeps across a save: job, rank, guard post and backpack.
use crate::logic::{Job, Rank};
use mod_api::{AttachmentCodec, AttachmentError, AttachmentType, Compound, Tag};

#[derive(Clone, Debug, Default, PartialEq)]
pub struct Saved {
    /// Whether the NPC was given its name; an NPC that comes back from disk keeps the one it has.
    pub named: bool,
    pub job: Job,
    pub rank: Rank,
    pub guard_post: Option<[i32; 3]>,
    /// Backpack stacks in the game's own saved form: the codec has no host to decode them with.
    pub pack: Vec<Compound>,
}

pub static SAVED: AttachmentType<Saved> = AttachmentType {
    namespace: "mcai",
    name: "npc",
    default: Saved::default,
    codec: Some(AttachmentCodec { encode, decode }),
    copy_on_death: false,
    sync: false,
};

fn encode(saved: &Saved) -> Result<Compound, AttachmentError> {
    let mut data = Compound::from([
        ("named".into(), Tag::Byte(saved.named.into())),
        ("job".into(), Tag::String(saved.job.name().into())),
        ("rank".into(), Tag::String(saved.rank.name().into())),
        (
            "pack".into(),
            Tag::List(saved.pack.iter().cloned().map(Tag::Compound).collect()),
        ),
    ]);
    if let Some(post) = saved.guard_post {
        data.insert("guard_post".into(), Tag::IntArray(post.into()));
    }
    Ok(data)
}

fn decode(data: &Compound) -> Result<Saved, AttachmentError> {
    let text = |key: &str| match data.get(&key.into()) {
        Some(Tag::String(text)) => Some(text.to_string_lossy()),
        _ => None,
    };
    Ok(Saved {
        named: matches!(data.get(&"named".into()), Some(Tag::Byte(1))),
        job: text("job")
            .and_then(|name| Job::parse(&name))
            .unwrap_or_default(),
        rank: text("rank")
            .and_then(|name| Rank::parse(&name))
            .unwrap_or_default(),
        guard_post: match data.get(&"guard_post".into()) {
            Some(Tag::IntArray(post)) => post.as_slice().try_into().ok(),
            _ => None,
        },
        pack: match data.get(&"pack".into()) {
            Some(Tag::List(stacks)) => stacks
                .iter()
                .filter_map(|stack| match stack {
                    Tag::Compound(stack) => Some(stack.clone()),
                    _ => None,
                })
                .collect(),
            _ => Vec::new(),
        },
    })
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_save_reads_back_the_same() {
        let stack = Compound::from([("id".into(), Tag::String("minecraft:raw_iron".into()))]);
        for guard_post in [None, Some([-12, 64, 900])] {
            let saved = Saved {
                named: true,
                job: Job::Guard,
                rank: Rank::parse("EXPERT").unwrap(),
                guard_post,
                pack: vec![stack.clone()],
            };
            assert_eq!(decode(&encode(&saved).unwrap()), Ok(saved));
        }
    }

    #[test]
    fn missing_fields_fall_back_to_defaults() {
        assert_eq!(decode(&Compound::new()), Ok(Saved::default()));
    }
}
