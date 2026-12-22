import re

class IntentResolver:
    def __init__(self):
        # Define keyword mappings
        self.patterns = {
            "job miner": [r"mines?", r"miners?", r"mining", r"dig(s|ging)?", r"ores?", r"diamonds?"],
            "job guard": [r"guard(s|ing)?", r"protect(s|ing)?", r"fight(s|ing)?", r"attack(s|ing)?", r"watch(ing)?"],
            "job none": [r"stop working", r"relax", r"none", r"no job"],
            "follow": [r"follow(s|ing)?", r"come here", r"with me"],
            "stay": [r"stay(ing)?", r"stop", r"wait(ing)?"],
            "give loot": [r"loot", r"items?", r"stash", r"inventory", r"drop(s|ping)?"],
            "unequip": [r"unequip", r"give tool", r"give pickaxe"]
        }

    def resolve(self, text):
        if not text:
            return None

        # Clean the text
        text = text.lower().strip()

        # Check for matches
        for command, keywords in self.patterns.items():
            for pattern in keywords:
                # Whole words only, so "ore" does not match "more" or "before"
                if re.search(rf"\b(?:{pattern})\b", text):
                    return command
        
        # If no specific intent found, return the raw text 
        # so Minecraft's keyword logic can try to handle it.
        return text