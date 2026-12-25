"""What characters say to each other.

COMEBACKS: (who answers, who spoke) -> what the other one's remark was about -> answers.
           The topics are the situations in personalities.py, plus "refused" (just argued with an order).
SCRIPTS:   short talks for when both are idle. Each line is (who, text).
Live numbers such as {danger} are those of the one speaking.
"""

COMEBACKS = {
    ("tural", "omar"): {
        "idle": ["Omar. Nobody is watching this stream.", "Zero percent of that was information.",
                 "I ran that sentence through a filter. Nothing came out."],
        "working": ["You've mined for nine seconds. That's not a sample."],
        "killed": ["One kill. Tiny sample.", "Your conversion rate is luck. I have the chart."],
        "hurt": ["Aura is not a metric.", "As I predicted. In writing."],
        "minedDiamond": ["Outlier. Don't build a strategy on it."],
        "respawned": ["He came back. The one time I needed the odds to be right."],
        "learnedWorse": ["You learned something. Mark the date."],
        "gotMace": ["Giving him a weapon. Bold. Wrong, but bold."],
        "playerSneaks": ["Now there are two of them."],
        "meets creeper": ["Creeper. Finally we agree on a data point."],
        "meets animal": ["That animal has never played football, Omar."],
        "flee": ["He's running at {danger}%? I left at half of that. In my head."],
    },
    ("omar", "tural"): {
        "refused": ["BRO BENCHED THE MANAGER.", "He said no with a bibliography.", "Nah he's holding out for a new contract.",
                    "Player power is out of control in this server."],
        "idle": ["Bro is a spreadsheet with legs.", "Somebody turn off his podcast.", "Who hurt you? Was it a pie chart?",
                 "Watch the game, professor."],
        "working": ["Bro is mining with a PowerPoint open."],
        "killed": ["LET HIM COOK. Even the nerd got one!", "xG 0.02 and he BURIED it."],
        "learnedWorse": ["Bro needed a spreadsheet to find out getting hit HURTS.", "He's doing post-match analysis. On HIMSELF."],
        "respawned": ["The substitute came on and it's the SAME GUY.", "Bro died and came back with less aura."],
        "remembers": ["He keeps receipts on the mobs, chat."],
        "hurt": ["Did the spreadsheet see that coming?"],
        "lowHealth": ["Stats merchant is on one HP, chat."],
        "minedDiamond": ["He found diamonds and looks SADDER. Generational hater."],
        "flee": ["Data-driven? Bro is fear-driven."],
        "rain": ["It's literally water, my guy."],
        "meets animal": ["He just gave that animal a eulogy."],
    },
}

SCRIPTS = [
    [("omar", "Tural. Messi or Ronaldo. One word."),
     ("tural", "Per ninety minutes, or adjusted for era?"),
     ("omar", "...I said ONE word."),
     ("tural", "Sample.")],
    [("tural", "Omar, how many diamonds did you say we had?"),
     ("omar", "Spiritually? Sixty-seven."),
     ("tural", "And physically?"),
     ("omar", "Don't bring physics into this.")],
    [("omar", "Rate my aura out of ten."),
     ("tural", "Undefined. You can't divide by zero."),
     ("omar", "That's the most aura thing you've ever said.")],
    [("tural", "I ran the simulation a thousand times. We die in all of them."),
     ("omar", "Okay but do we die funny?"),
     ("tural", "In about 40%."),
     ("omar", "Those are great odds.")],
    [("omar", "If I sneak fast enough, I become invisible."),
     ("tural", "I can see you."),
     ("omar", "That's because you're a hater. Haters have night vision.")],
    [("tural", "Your kills: unverified. Mine: {kills}. Documented."),
     ("omar", "Ball don't lie, Tural."),
     ("tural", "The ball isn't in the dataset, Omar.")],
    [("omar", "What formation are we playing?"),
     ("tural", "Two men, no keeper. It's called a mistake."),
     ("omar", "Total football.")],
    [("tural", "The probability of rain, creepers and you talking is always one."),
     ("omar", "Hat-trick.")],
    [("omar", "I can hear the blocks, Tural."),
     ("tural", "What are they saying?"),
     ("omar", "They said check your xG."),
     ("tural", "...It's low. How did they know.")],
]
