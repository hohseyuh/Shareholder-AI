# Station 3: he thinks every mob hits equally hard, until one teaches him otherwise
function mcai:showcase/clear
function mcai:showcase/build_lab
tp @s -37.5 -60 0.5 90 8
title @s times 5 50 15
title @s subtitle {"text": "Learning: beliefs change with experience", "color": "gray"}
title @s title {"text": "The Lab", "color": "gold"}
summon mcai:simple_npc -46.5 -60 0.5 {CustomName:'"Tural"',CustomNameVisible:1b,Rotation:[-90f,0f],MinerClass:"APPRENTICE",SelectedSlot:0,Inventory:[{Slot:1b,id:"minecraft:raw_gold",count:3},{Slot:2b,id:"minecraft:poppy",count:1}]}
tellraw @s ["", {"text": "Send one, watch him die, wait 5 seconds for him to return, and send another. ", "color": "gray"}, {"text": "[Send a creeper]", "color": "gold", "clickEvent": {"action": "run_command", "value": "/function mcai:showcase/creeper"}}, " ", {"text": "[Back to the hub]", "color": "gold", "clickEvent": {"action": "run_command", "value": "/function mcai:showcase/hub"}}]
