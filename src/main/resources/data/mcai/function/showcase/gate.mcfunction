# Station 4: mining, guarding and mining again
function mcai:showcase/clear
function mcai:showcase/build_gate
tp @s 0.5 -60 37.5 0 8
title @s times 5 50 15
title @s subtitle {"text": "Several goals: rules and utility", "color": "gray"}
title @s title {"text": "The Gate", "color": "gold"}
summon mcai:simple_npc 0.5 -60 45.5 {CustomName:'"Omar"',CustomNameVisible:1b,Rotation:[180f,0f],MinerClass:"APPRENTICE",SelectedSlot:0,Inventory:[{Slot:0b,id:"minecraft:stone_pickaxe",count:1},{Slot:1b,id:"minecraft:iron_sword",count:1}]}
tellraw @s ["", {"text": "First ", "color": "gray"}, {"text": "[mine and guard this place]", "color": "aqua", "clickEvent": {"action": "suggest_command", "value": "mine and guard this place"}, "hoverEvent": {"action": "show_text", "contents": "Click, then press Enter"}}, {"text": ", then ", "color": "gray"}, {"text": "[Send husks]", "color": "gold", "clickEvent": {"action": "run_command", "value": "/function mcai:showcase/husks"}}, {"text": " and later ", "color": "gray"}, {"text": "[stop mining]", "color": "aqua", "clickEvent": {"action": "suggest_command", "value": "stop mining"}, "hoverEvent": {"action": "show_text", "contents": "Click, then press Enter"}}, "  ", {"text": "[Back to the hub]", "color": "gold", "clickEvent": {"action": "run_command", "value": "/function mcai:showcase/hub"}}]
