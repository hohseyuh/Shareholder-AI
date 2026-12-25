# Station 1: both characters, two animals and time to talk
function mcai:showcase/clear
tp @s 0 -60 9 180 -5
title @s times 5 50 15
title @s subtitle {"text": "Same brain, two personalities", "color": "gray"}
title @s title {"text": "Omar and Tural", "color": "gold"}
summon mcai:simple_npc -2.5 -60 3.5 {CustomName:'"Omar"',CustomNameVisible:1b,Rotation:[0f,0f],MinerClass:"APPRENTICE",SelectedSlot:0,Inventory:[]}
summon mcai:simple_npc 2.5 -60 3.5 {CustomName:'"Tural"',CustomNameVisible:1b,Rotation:[0f,0f],MinerClass:"APPRENTICE",SelectedSlot:0,Inventory:[]}
summon cow -7 -60 2 {Tags:["showcase"],PersistenceRequired:1b}
summon villager 7 -60 2 {Tags:["showcase"],PersistenceRequired:1b}
tellraw @s ["", {"text": "Wait for them to talk, sneak next to Omar, hit one, or try: ", "color": "gray"}, {"text": "[follow me]", "color": "aqua", "clickEvent": {"action": "suggest_command", "value": "follow me"}, "hoverEvent": {"action": "show_text", "contents": "Click, then press Enter"}}, " ", {"text": "[stay]", "color": "aqua", "clickEvent": {"action": "suggest_command", "value": "stay"}, "hoverEvent": {"action": "show_text", "contents": "Click, then press Enter"}}, " ", {"text": "[Rain]", "color": "gold", "clickEvent": {"action": "run_command", "value": "/function mcai:showcase/rain"}}, " ", {"text": "[Night]", "color": "gold", "clickEvent": {"action": "run_command", "value": "/function mcai:showcase/night"}}, " ", {"text": "[Back to the hub]", "color": "gold", "clickEvent": {"action": "run_command", "value": "/function mcai:showcase/hub"}}]
