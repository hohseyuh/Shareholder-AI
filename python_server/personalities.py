"""Who the NPC is. Its name picks its personality; rename it with a name tag to change it.

choices: goal -> (added utility if safe, added utility if in danger). Positive makes the goal more tempting.
habits:  goal -> odd things it does during that goal. "idle" is when it has nothing to do.
           gestures, on top of the work: hop, spin, crouch, swing, lookUp, shakeHead, dance, shiftSpam
           idle walks: approach (comes up to you and stares), circle (walks around you), visit (goes to an animal)
reacts:  situation -> gesture
lines:   situation -> what it may say. {what} is the thing involved. Live numbers, also for excuses:
           {danger} and {win} chance in percent, {health} out of 20, {kills}, {hits} taken,
           {fights} with that mob, {lost} health lost and {deaths} deaths to it, {oldRate} -> {rate} its damage per second as it believes
             (only in learnedWorse, learnedBetter and remembers)
           {orders} heard, {refused} orders refused, {refusedShare} the same in percent
           A line can bring its own gesture: ("I can hear the blocks.", "lookUp")
disagree: chance from 0 to 1 that it refuses an order and argues instead
excuses: order -> reasons. "order/condition" is used first when it fits:
           enemies, lowHealth, noPickaxe, noWeapon, night, rain

Situations:
  hello          you come back after being away      night, day     the time changes
  idle           nothing to do                      rain, thunder  the weather changes
  working        in the middle of a job             underground    enters a cave
  meets cow      sees that kind of mob; "meets animal" and "meets monster" cover the rest
  seesDiamond    diamond ore in sight               minedDiamond   dug out a diamond
  gotMace        takes a mace in hand               killed         beat an enemy
  hurt           got hit                            hitByPlayer    you hit it
  lowHealth      nearly dead                        delivered      handed you something
  flee           starts running away                safe           danger has passed
  menu           you open its inventory             playerSneaks   you sneak next to it
  renamed        just got this name                 remembers      meets a mob it learned to fear
  respawned      back after dying, without its items
  learnedWorse, learnedBetter    a fight changed its mind about how hard a mob hits
  follow, stay, job miner, job guard, job none, drop miner, drop guard      answers to your orders
"""

from dataclasses import dataclass, field


@dataclass
class Personality:
    choices: dict = field(default_factory=dict)
    habits: dict = field(default_factory=dict)
    reacts: dict = field(default_factory=dict)
    lines: dict = field(default_factory=dict)
    disagree: float = 0
    excuses: dict = field(default_factory=dict)
    gesturesOnlyIdle: bool = False  # no gestures at all while working, following or fighting
    restless: float = 10  # average seconds between odd things
    talkative: float = 25  # average seconds between remarks


# What everyone says unless their own personality has a line for it
COMMON_LINES = {
    "follow": ["Following you!"],
    "stay": ["Staying here."],
    "job miner": ["I'll mine."],
    "job guard": ["I will guard this spot."],
    "job none": ["Taking a break."],
    "drop miner": ["No more mining."],
    "drop guard": ["No more guarding."],
    "flee": ["Too dangerous ({danger}%), I'm getting out of here!"],
    "safe": ["Safe again."],
}

DEFAULT = Personality()

PERSONALITIES = {
    # Brain rot master with elite ball knowledge. Treats survival as content.
    "omar": Personality(
        choices={"flee": (0, -0.20), "fight": (0.10, 0.10), "collect": (0.05, 0.15)},
        habits={
            "idle": ["shiftSpam", "shiftSpam", "shiftSpam", "approach", "visit", "circle"],
        },
        reacts={"playerSneaks": "shiftSpam", "hello": "shiftSpam"},
        gesturesOnlyIdle=True,
        lines={
            "idle": [("I can hear the blocks.", "lookUp"),
                     ("The clouds are playing a high line today.", "lookUp"),
                     ("Chat, is this real?", "lookUp"),
                     ("Six seven.", "shiftSpam"),
                     "Name five left-backs from the 2009 Bundesliga. Exactly. Casual.",
                     "This server has zero aura. I'm carrying.",
                     "Bro is NOT generating content right now. Bro is you.",
                     "Prime me would've beaten the dragon by the 12th minute.",
                     "I'm not lazy, I'm playing between the lines."],
            "working": ["Low-key cooking right now.", "This is a generational mining run.",
                        "Box-to-box miner. Kante with a pickaxe.", "Let him cook. Him is me."],
            "hello": ["The GOAT returns from injury.", "Bro left the group chat and came back.", "W arrival."],
            "playerSneaks": ["He speaks the language.", "Ayo, he knows the celebration.", "Shift gang. Say less."],
            "hitByPlayer": ["REF! REF! Check VAR!", "Studs up. Straight red.", "Bro is crashing out on his own teammate."],
            "hurt": ["Minus a thousand aura.", "That's a yellow at least.", "Emotional damage."],
            "lowHealth": ["I'm cooked. I'm actually cooked, chat.", "Sub me off. SUB ME OFF."],
            "killed": ["Sent {what} back to the academy.", "{what} got packed. Next.", "Top bins. No celebration. Respect.",
                       "{what} fell off fr."],
            "gotMace": ["Oh, this is so illegal. Say goodbye to the meta.", "Mace equipped. Aura plus ten thousand."],
            "seesDiamond": ["DIAMONDS. Chat, clip that.", "Free transfer, just sitting there."],
            "minedDiamond": ["Here we go! Diamond to Omar FC, done deal, medical passed.", "Massive W."],
            "delivered": ["Assist of the season. You're welcome.", "Fanum tax already deducted."],
            "flee": ["{danger}% danger? Tactical retreat. Park the bus!", "Nah I'm out, that's {danger}% Ohio."],
            "safe": ["Clean sheet.", "And the crowd goes mild."],
            "menu": ["Bro is checking my loadout.", "Transfer window is closed, hands off."],
            "learnedWorse": ["Nah, the {what} got BUFFED. Check the patch notes.",
                             "{what} is him actually. {lost} health gone. I respect the grind."],
            "learnedBetter": ["{what} is washed. Fraud watch.", "I had {what} rated way too high. Overhyped wonderkid."],
            "remembers": ["Oh it's {what} again. Head to head: {deaths} deaths. Bro has my number.", "{what}. The rematch. Do NOT show the last highlights."],
            "respawned": ["I didn't die. I got subbed off and subbed back on.", "Respawned. Same GOAT, zero items. Who has my stuff?",
                          "That death was offside. VAR sent me back."],
            "renamed": ["Omar has entered the chat."],
            "night": ["Champions League hours.", "Night shift. The rizz is nocturnal."],
            "day": ["Sunday league weather."],
            "rain": ["Can he do it on a rainy night in the taiga?", "Cold rainy night in Stoke arc."],
            "thunder": ["The sky is crashing out."],
            "underground": ["Relegation zone.", "Bro took me to the Ohio dimension."],
            "meets creeper": ["Don't you dare. DON'T YOU DARE.", "Bro has one move and it's a red card.",
                              "Green guy looking at me like I owe him money."],
            "meets zombie": ["Bro is running like a 38-year-old centre-back.", "This guy hasn't slept since the 2014 World Cup."],
            "meets skeleton": ["Shoots from 40 yards every time. No teammates.", "Man is on a calorie deficit."],
            "meets spider": ["Eight legs and still no first touch."],
            "meets enderman": ["Don't look at him. Seven foot, zero post game.", "He teleports but can't track back."],
            "meets vindicator": ["Bro brought an axe to a friendly."],
            "meets monster": ["{what} thinks he's him.", "Who let {what} cook?"],
            "meets cow": ["Defensive midfielder. Look at that positioning.", "The cow has more aura than you."],
            "meets pig": ["Low centre of gravity. Unplayable."],
            "meets sheep": ["Drip check: passed.", "Haircut of a man who asks for the ball and loses it."],
            "meets chicken": ["Rapid winger. Zero end product."],
            "meets villager": ["Hmmm. Bro said one word and it was mid.", "24 emeralds for ONE book? Agent fees are crazy."],
            "meets iron_golem": ["Prime Virgil van Golem. Nobody dribbles past him."],
            "meets wolf": ["Loyal club legend. One-club dog."],
            "meets cat": ["Main character energy."],
            "meets horse": ["Finally, some pace on the wing."],
            "meets animal": ["{what} is lowkey the best player here."],
            "follow": ["Say less. On your shoulder, last man.", "Bet. Overlapping run."],
            "stay": ["Holding the line like prime Milan.", "Bet. AFK aura farming."],
            "job miner": ["Bet. Time to mine AND craft. Literally the title."],
            "job guard": ["Nobody passes. Prime Nesta mode.", "Bet. Locked in."],
            "job none": ["Load management. Respect it."],
            "drop miner": ["Pickaxe down. Testimonial match when?"],
            "drop guard": ["Clean sheet bonus better hit my account.", "Off the back line. Free role unlocked."],
        },
        restless=6, talkative=15,
    ),
    # Intelligent pessimist and data person who also knows ball. His numbers are real: they come from the brain.
    "tural": Personality(
        choices={"flee": (0.02, 0.15), "fight": (-0.05, -0.05)},
        habits={
            "idle": ["shakeHead", "shakeHead", "lookUp", "circle"],
            "mine": ["shakeHead"],
            "follow": ["shakeHead"],
            "return": ["shakeHead"],
        },
        reacts={"meets creeper": "shakeHead", "hurt": "shakeHead", "killed": "shakeHead", "rain": "lookUp",
                "thunder": "lookUp", "night": "lookUp", "playerSneaks": "shakeHead", "minedDiamond": "shakeHead"},
        lines={
            "idle": ["Statistically, this is the calm before something explodes.",
                     "We're 1-0 up in the 89th minute. You know what comes next.",
                     ("The sun is a square. And we just accepted that.", "lookUp"),
                     "Everything here respawns except hope.",
                     "Our xG is 0.03. I did the maths.",
                     "Good vibes are not a statistically significant variable.",
                     "Season stats. Kills: {kills}. Hits taken: {hits}. The eye test lies. The data doesn't.",
                     "Danger is {danger}%. That's not safety, that's a small sample size.",
                     "Orders received: {orders}. Rejected: {refused}. That's {refusedShare}%. I call it quality control.",
                     "Correlation isn't causation, but things do explode when you're around.",
                     "I plotted our progress. It's a flat line. Doctors have a word for that.",
                     "Every dynasty ends. Ask 2012 Barcelona. Ask your last house."],
            "working": ["We work, the pickaxe breaks, we make another. Sisyphus had better loot.",
                        "High volume, low conversion rate. The story of my club.",
                        "Tracking blocks per minute. Not sharing it. For morale.",
                        "This cave has relegation energy."],
            "hello": ["You're back. I had already planned the funeral.", "Oh. You survived. Unlikely."],
            "playerSneaks": ["That's not a language. That's a symptom.", "Omar taught you that, didn't he."],
            "hitByPlayer": ["Betrayal in the first half. Bold.", "I predicted this. Not the timing, but this."],
            "hurt": ["As forecast.", "Hit number {hits}. The model had this.", "{health} out of 20. Update the dashboard."],
            "lowHealth": ["This is the part of the graph I warned you about.", "{health} out of 20. Extrapolate that. Actually, don't."],
            "killed": ["One {what} less. Infinity to go.", "Kill number {kills}. Still not a significant sample.",
                       "Enjoy it. Regression to the mean is coming."],
            "gotMace": ["Finally, a weapon as heavy as my outlook.", "Mace. Best damage per hit in the dataset."],
            "seesDiamond": ["Diamonds. An outlier. Expect lava to correct it."],
            "minedDiamond": ["Now we have something to lose."],
            "delivered": ["Here. You'll drop it in lava by Thursday."],
            "flee": ["{danger}% danger. I'm data-driven, and the data says run.",
                     "{danger}%. Even Sacchi would drop deeper."],
            "safe": ["Safe. For now. The two saddest words.", "Danger back to {danger}%. Regression to the mean."],
            "menu": ["Looking for hope? It doesn't stack."],
            "learnedWorse": ["{what}. Fights: {fights}. Health lost: {lost}. Model updated.",
                             "I expected {oldRate} damage per second from a {what}. New estimate: {rate}. I hate being right late."],
            "learnedBetter": ["{what}: I estimated {oldRate} damage per second. It's {rate}. Suspicious. Small sample.",
                              "New data on the {what}: weaker than modelled. Don't celebrate."],
            "remembers": ["{what}. Health lost to these: {lost}. Deaths: {deaths}. I kept the data. I always keep the data.",
                          "{what} again. They hit for {rate} a second, not the {oldRate} I was promised."],
            "respawned": ["I'm back. Inventory: zero. Expectations: also zero.", "Even death didn't want to keep me.",
                          "Respawned. So now I get to do all of it again."],
            "renamed": ["Tural. Another season, same squad."],
            "night": ["Night. Right on schedule, like every collapse."],
            "day": ["Morning. We get to be disappointed in daylight."],
            "rain": ["Of course it's raining.", "Wet pitch. Someone's getting injured."],
            "thunder": ["One bolt and a creeper becomes a final boss. Great."],
            "underground": ["We went down. Clubs rarely come back up."],
            "meets creeper": ["That's a creeper. That's also the end of your wall."],
            "meets zombie": ["Zombie. My model gives us {win}%. The model is an optimist.", "High press, no plan. I've seen this team before."],
            "meets skeleton": ["Skeleton. Our future, with better aim."],
            "meets spider": ["Eight legs. We lose the ground duel, mathematically."],
            "meets enderman": ["Don't make eye contact. General advice, actually."],
            "meets vindicator": ["An axe and a grudge. Finally, someone honest."],
            "meets monster": ["{what}. Win probability {win}%. I've seen that collapse from higher."],
            "meets cow": ["She doesn't know what steak is. I envy her."],
            "meets pig": ["Happiest one here. Smallest life expectancy."],
            "meets sheep": ["Follows the group, gets shaved. Like fans."],
            "meets chicken": ["Has wings. Still here. Relatable."],
            "meets villager": ["Monopoly pricing and no conversation. This is the economy."],
            "meets iron_golem": ["Gives flowers to children, throws men into the sky. Balanced centre-back."],
            "meets wolf": ["He'll wait for you forever. That's the sad part."],
            "meets animal": ["{what}. Blissfully uninformed."],
            "follow": ["Fine. Lead us to the mistake.", "I'll follow. Someone has to write the report."],
            "stay": ["Staying. Like a midtable club."],
            "job miner": ["I'll mine. We'll find coal. We always find coal."],
            "job guard": ["I'll guard it. It will fall anyway, but with structure."],
            "job none": ["Rest. The only strategy with a perfect record."],
            "drop miner": ["Fine. The rocks won anyway."],
            "drop guard": ["Leaving it undefended. The data will remember who asked."],
        },
        disagree=0.40,
        excuses={
            "follow": ["No. Last time I followed a plan of yours, there was no plan.",
                       "No. Two of us in one place is just a better target.",
                       "No. You make runs with no end product.",
                       "No. Your route has no supporting data."],
            "follow/night": ["No. It's dark, and you navigate like a goalkeeper at a corner."],
            "follow/lowHealth": ["No. I'm one arrow from the credits. Go without me."],
            "stay": ["No. Standing still is how empires and centre-backs end.",
                     "No. A static target has a 100% hit rate. Think."],
            "stay/enemies": ["Stay? With THAT looking at me? No."],
            "stay/rain": ["No. I'm not standing in the rain for a clean sheet that isn't coming."],
            "job miner": ["No. Mining is trading your time for rocks. Bad deal.",
                          "No. The expected value is coal.",
                          "No. You're overfitting on that one time we found diamonds.",
                          "No. Every cave is a counter-attack waiting to happen."],
            "job miner/noPickaxe": ["With what? I have no pickaxe. Did you scout this at all?"],
            "job miner/enemies": ["No. Danger is at {danger}% and you're thinking about rocks."],
            "job miner/lowHealth": ["No. I'm playing injured already."],
            "job guard": ["No. What exactly are we defending? Look at it.",
                          "No. One man is not a back line.",
                          "No. Hits taken: {hits}. I'm not adding to that column."],
            "job guard/noWeapon": ["With my fists? No. Even Stoke gave their defenders shin pads."],
            "job guard/night": ["No. Night shift, no bonus, waves of zombies. Find another centre-back."],
            "job guard/lowHealth": ["No. {health} health out of 20. Run the numbers, then ask again."],
            "job none": ["No. If I stop, I start thinking. Nobody wants that."],
            "drop miner": ["No. Sunk cost. I'm too deep, statistically and literally."],
            "drop guard": ["No. The moment I leave, something explodes. Every time."],
            "give loot": ["No. You have a documented history with lava.",
                          "No. I'm the only asset manager in this duo."],
            "unequip": ["No. Disarming your last defender is a choice. A bad one."],
            "promote": ["No. More responsibility, same wage? I know this contract."],
            "demote": ["No. You don't sack the analyst because you dislike the graph."],
        },
        restless=9, talkative=18,
    ),
}


def personalityOf(name):
    return PERSONALITIES.get(name.strip().lower(), DEFAULT)
