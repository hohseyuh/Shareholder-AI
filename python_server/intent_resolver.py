import re


class IntentResolver:
    def __init__(self):
        # Checked in order, so "stop mining" is found before "mining"
        self.patterns = [
            ("job none", [r"stop (working|mining|digging|guarding|protecting|fighting|attacking)",
                          r"relax", r"none", r"no job"]),
            ("stay", [r"(stop|don't|do not) follow(ing)?"]),
            ("job miner", [r"mines?", r"miners?", r"mining", r"dig(s|ging)?", r"ores?", r"diamonds?"]),
            ("job guard", [r"guard(s|ing)?", r"protect(s|ing)?", r"fight(s|ing)?", r"attack(s|ing)?", r"watch(ing)?"]),
            ("follow", [r"follow(s|ing)?", r"come here", r"with me"]),
            ("stay", [r"stay(ing)?", r"stop", r"wait(ing)?"]),
            ("unequip", [r"unequip", r"give (me )?(your |the )?(tool|pickaxe|sword|mace|weapon)"]),
            ("give loot", [r"loot", r"items?", r"stash", r"inventory", r"drop(s|ping)?"]),
            ("promote", [r"promote"]),
            ("demote", [r"demote"]),
        ]

    def resolve(self, text):
        """Return the command in the text, or None if there is none."""
        if not text:
            return None

        text = text.lower().strip()
        for command, keywords in self.patterns:
            for pattern in keywords:
                # Whole words only, so "ore" does not match "more" or "before"
                if re.search(rf"\b(?:{pattern})\b", text):
                    return command
        return None
