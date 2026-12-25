# Station 2: he plans a detour for the iron pickaxe, but only once he is allowed to use it
function mcai:showcase/clear
function mcai:showcase/build_mine
tp @s 36.5 -60 0.5 -90 5
title @s times 5 50 15
title @s subtitle {"text": "Search: A* plans the tools", "color": "gray"}
title @s title {"text": "The Mine", "color": "gold"}
summon mcai:simple_npc 44.5 -60 0.5 {CustomName:'"Omar"',CustomNameVisible:1b,Rotation:[-90f,0f],MinerClass:"APPRENTICE",SelectedSlot:0,Inventory:[{Slot:0b,id:"minecraft:stone_pickaxe",count:1}]}
summon item 45.5 -60 4.5 {Age:-32768s,PickupDelay:0s,Motion:[0.0,0.0,0.0],Item:{id:"minecraft:iron_pickaxe",count:1}}
tellraw @s ["", {"text": "First ", "color": "gray"}, {"text": "[mine]", "color": "aqua", "clickEvent": {"action": "suggest_command", "value": "mine"}, "hoverEvent": {"action": "show_text", "contents": "Click, then press Enter"}}, {"text": ". Diamond needs the iron pickaxe on the floor, so then ", "color": "gray"}, {"text": "[promote]", "color": "aqua", "clickEvent": {"action": "suggest_command", "value": "promote"}, "hoverEvent": {"action": "show_text", "contents": "Click, then press Enter"}}, {"text": ". At the end ", "color": "gray"}, {"text": "[give me your loot]", "color": "aqua", "clickEvent": {"action": "suggest_command", "value": "give me your loot"}, "hoverEvent": {"action": "show_text", "contents": "Click, then press Enter"}}, "  ", {"text": "[Back to the hub]", "color": "gold", "clickEvent": {"action": "run_command", "value": "/function mcai:showcase/hub"}}]
