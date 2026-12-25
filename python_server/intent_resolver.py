import re


STOP = r"(?:stop|don't|do not|no more)"
JOINERS = r"\s*(\b(?:and|or|then|but|while|also)\b|[,;.!&+])\s*"


class IntentResolver:
    def __init__(self):
        # Checked in order, so "stop mining" is found before "mining"
        self.patterns = [
            ("drop miner", [rf"{STOP} (mine|mining|dig|digging)"]),
            ("drop guard", [rf"{STOP} (guard|guarding|protect|protecting|fight|fighting|attack|attacking|watch|watching)"]),
            ("job none", [rf"{STOP} (work|working)", r"relax", r"none", r"no job"]),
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

    def resolveAll(self, text):
        """Return every command in the text: "mine and guard this place" holds two."""
        pieces = re.split(JOINERS, (text or "").lower())
        commands, stopping = [], False
        for i in range(0, len(pieces), 2):
            part, joiner = pieces[i], pieces[i - 1] if i else None
            # "stop mining and guarding" and "don't mine or guard" stop both
            if stopping and (joiner == "or" or joiner in ("and", ",") and re.match(r"\w+ing\b", part)):
                part = "stop " + part
            stopping = bool(re.search(rf"\b{STOP}\b", part))
            command = self.resolve(part)
            if command and command not in commands:
                commands.append(command)
        # "guard and stay here" still guards, and "follow me and guard" protects the player on the way
        return sorted(commands, key=lambda command: {"stay": 0, "follow": 2}.get(command, 1))

    def resolve(self, text):
        """Return the first command in the text, or None if there is none."""
        if not text:
            return None

        text = text.lower().strip()
        for command, keywords in self.patterns:
            for pattern in keywords:
                # Whole words only, so "ore" does not match "more" or "before"
                if re.search(rf"\b(?:{pattern})\b", text):
                    return command
        return None
