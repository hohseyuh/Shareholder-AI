"""Who the NPC is. Its name picks its personality; rename it with a name tag to change it.

choices: goal -> (added utility if safe, added utility if in danger). Positive makes the goal more tempting.
habits:  goal -> odd things it does during that goal. "idle" is when it has nothing to do.
           gestures, on top of the work: hop, spin, crouch, swing, lookUp, shakeHead, dance
           idle walks: approach (comes up to you and stares), circle (walks around you)
reacts:  situation -> gesture
lines:   situation -> what it may say. {what} is the thing involved, {danger} the danger in percent.

Situations:
  hello          you come back after being away      night          night falls
  idle           nothing to do                      working        in the middle of a job
  seesCreeper    a creeper shows up                 seesDiamond    diamond ore in sight
  minedDiamond   dug out a diamond                  gotMace        takes a mace in hand
  killed         beat an enemy                      hurt           got hit
  lowHealth      nearly dead                        delivered      handed you something
  flee           starts running away                safe           danger has passed
  menu           you open its inventory             renamed        just got this name
  follow, stay, job miner, job guard, job none      answers to your orders
"""

from dataclasses import dataclass, field


@dataclass
class Personality:
    choices: dict = field(default_factory=dict)
    habits: dict = field(default_factory=dict)
    reacts: dict = field(default_factory=dict)
    lines: dict = field(default_factory=dict)
    restless: float = 10  # average seconds between odd things
    talkative: float = 25  # average seconds between remarks


# What everyone says unless their own personality has a line for it
COMMON_LINES = {
    "follow": ["Following you!"],
    "stay": ["Staying here."],
    "job miner": ["I'll mine."],
    "job guard": ["I will guard this spot."],
    "job none": ["Taking a break."],
    "flee": ["Too dangerous ({danger}%), I'm getting out of here!"],
    "safe": ["Safe again."],
}

DEFAULT = Personality()

PERSONALITIES = {
    # Show-off: brave, never still, narrates his own legend
    "tural": Personality(
        choices={"flee": (0, -0.20), "fight": (0.10, 0.10)},
        habits={
            "idle": ["dance", "spin", "swing", "circle", "hop"],
            "mine": ["hop"],
            "follow": ["spin", "hop"],
            "return": ["spin"],
        },
        reacts={"killed": "dance", "minedDiamond": "spin", "hello": "hop", "gotMace": "swing", "delivered": "spin"},
        lines={
            "hello": ["There you are. I was winning without you.", "You missed the best part."],
            "idle": ["I'm not idle. I'm loading.", "Somebody give me something to hit.",
                     "Watch this. ...No, you blinked."],
            "working": ["Nobody does this better.", "Are you recording this?"],
            "seesCreeper": ["A creeper? It should be scared of ME.", "Green guy, wrong neighbourhood."],
            "seesDiamond": ["Diamonds. They came to see me."],
            "minedDiamond": ["Too easy."],
            "gotMace": ["Oh, this is going to be illegal."],
            "killed": ["Next!", "Did you see that {what}? Me neither, too fast.", "Put that on my CV."],
            "hurt": ["That was on purpose.", "Lucky hit."],
            "lowHealth": ["This is just the dramatic part of the film."],
            "delivered": ["You're welcome. Again."],
            "flee": ["I'm not running, I'm repositioning! (danger {danger}%)"],
            "safe": ["And that's called tactics."],
            "night": ["Finally, my audience is spawning."],
            "menu": ["Hands off the good stuff."],
            "renamed": ["Tural. Correct. Finally."],
            "follow": ["Fine, but I walk like I'm leading."],
            "stay": ["I'll stand here and look good."],
            "job miner": ["The mountain is about to have a bad day."],
            "job guard": ["Nothing gets past me. Nothing."],
            "job none": ["Legends need rest too."],
        },
        restless=7, talkative=20,
    ),
    # Odd one: jumpy, hoards loot, stares at people, suspects everything
    "omar": Personality(
        choices={"flee": (0, 0.12), "fight": (-0.05, -0.10), "collect": (0.05, 0.15)},
        habits={
            "idle": ["approach", "approach", "crouch", "lookUp", "shakeHead"],
            "mine": ["shakeHead", "crouch"],
            "follow": ["crouch"],
            "return": ["crouch", "lookUp"],
        },
        reacts={"seesCreeper": "shakeHead", "minedDiamond": "crouch", "killed": "crouch", "hello": "lookUp"},
        lines={
            "hello": ["You were gone for a while. I counted.", "Were you followed?"],
            "idle": ["The sky is square. Nobody talks about it.", "I can hear the blocks.",
                     "Don't turn around. ...Okay, now you can."],
            "working": ["This stone knows something.", "Shh. I'm negotiating with the rock."],
            "seesCreeper": ["Nope. Nope. Nope.", "It's smiling. Why is it smiling?"],
            "seesDiamond": ["Shiny. Don't tell anyone."],
            "minedDiamond": ["Mine. I mean, ours. I mean, mine."],
            "gotMace": ["It's heavy. It whispers."],
            "killed": ["Sorry! Sorry. Sorry.", "The {what} started it. You all saw."],
            "hurt": ["Ow! Who authorised that?", "I knew it. I KNEW it."],
            "lowHealth": ["Tell my cobblestone I loved it."],
            "delivered": ["Count it. I did. Twice."],
            "flee": ["{danger}% danger! That's basically all of it!"],
            "safe": ["Is it gone? Is it really gone?"],
            "night": ["It's dark. I don't like who comes when it's dark."],
            "menu": ["Why are you looking in there?"],
            "renamed": ["Omar. Yes. That's what they want you to think."],
            "follow": ["Okay, but I'm walking behind you. For safety."],
            "stay": ["Alone? Here? ...Okay."],
            "job miner": ["The rocks and I will have a talk."],
            "job guard": ["I'll watch. I'm always watching."],
            "job none": ["I'll just... stand here. Normally."],
        },
        restless=8, talkative=18,
    ),
}


def personalityOf(name):
    return PERSONALITIES.get(name.strip().lower(), DEFAULT)
