# Station 5: the mace, wind charges and Wind Burst
function mcai:showcase/clear
function mcai:showcase/build_arena
tp @s 0.5 -55 -33.5 180 25
title @s times 5 50 15
title @s subtitle {"text": "Utility: is this fight worth it?", "color": "gray"}
title @s title {"text": "The Arena", "color": "gold"}
summon mcai:simple_npc 0.5 -60 -46.5 {CustomName:'"Omar"',CustomNameVisible:1b,Rotation:[0f,0f],MinerClass:"APPRENTICE",SelectedSlot:0,Inventory:[{Slot:0b,id:"minecraft:mace",count:1},{Slot:1b,id:"minecraft:wind_charge",count:16}]}
tellraw @s ["", {"text": "First ", "color": "gray"}, {"text": "[guard here]", "color": "aqua", "clickEvent": {"action": "suggest_command", "value": "guard here"}, "hoverEvent": {"action": "show_text", "contents": "Click, then press Enter"}}, {"text": ", then ", "color": "gray"}, {"text": "[Send husks]", "color": "gold", "clickEvent": {"action": "run_command", "value": "/function mcai:showcase/wave"}}, "  ", {"text": "[Back to the hub]", "color": "gold", "clickEvent": {"action": "run_command", "value": "/function mcai:showcase/hub"}}]
