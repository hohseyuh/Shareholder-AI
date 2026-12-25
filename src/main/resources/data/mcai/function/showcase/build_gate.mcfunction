# Station 4: a town wall with an open gate, and ore in front of it
fill -16 -60 34 16 -46 62 air
fill -14 -61 36 14 -61 60 dirt_path
fill -2 -61 36 2 -61 60 smooth_sandstone
fill -1 -61 44 1 -61 46 orange_terracotta
fill -13 -60 54 13 -55 55 stone_bricks
fill -2 -60 54 2 -57 55 air
setblock -13 -54 54 stone_brick_wall
setblock -11 -54 54 stone_brick_wall
setblock -9 -54 54 stone_brick_wall
setblock -7 -54 54 stone_brick_wall
setblock -5 -54 54 stone_brick_wall
setblock -3 -54 54 stone_brick_wall
setblock -1 -54 54 stone_brick_wall
setblock 1 -54 54 stone_brick_wall
setblock 3 -54 54 stone_brick_wall
setblock 5 -54 54 stone_brick_wall
setblock 7 -54 54 stone_brick_wall
setblock 9 -54 54 stone_brick_wall
setblock 11 -54 54 stone_brick_wall
setblock 13 -54 54 stone_brick_wall
fill -15 -60 52 -11 -52 56 stone_bricks
fill -15 -51 52 -11 -51 56 cut_copper
fill -14 -50 53 -12 -50 55 cut_copper
setblock -13 -49 54 lightning_rod
setblock -13 -56 51 red_wall_banner[facing=north]
fill 11 -60 52 15 -52 56 stone_bricks
fill 11 -51 52 15 -51 56 cut_copper
fill 12 -50 53 14 -50 55 cut_copper
setblock 13 -49 54 lightning_rod
setblock 13 -56 51 red_wall_banner[facing=north]
setblock -3 -57 53 wall_torch[facing=north]
setblock 3 -57 53 wall_torch[facing=north]
fill -7 -60 49 -5 -59 50 stone
fill 5 -60 49 7 -59 50 stone
# The ores
fill -7 -60 48 -5 -59 48 iron_ore
fill 5 -60 48 7 -59 48 iron_ore
setblock -7 -60 48 coal_ore
setblock 7 -60 48 coal_ore
fill 3 -60 42 7 -59 42 chiseled_sandstone
setblock 3 -59 41 dark_oak_wall_sign[facing=north]{is_waxed:1b,front_text:{has_glowing_text:1b,messages:['{"text": "SEND HUSKS", "color": "gold", "bold": true, "clickEvent": {"action": "run_command", "value": "/function mcai:showcase/husks"}}','{"text": "Two, through", "color": "white"}','{"text": "the gate", "color": "white"}','{"text": "", "color": "white"}']}}
setblock 5 -59 41 dark_oak_wall_sign[facing=north]{is_waxed:1b,front_text:{has_glowing_text:1b,messages:['{"text": "RESTART", "color": "gold", "bold": true, "clickEvent": {"action": "run_command", "value": "/function mcai:showcase/gate"}}','{"text": "", "color": "white"}','{"text": "", "color": "white"}','{"text": "", "color": "white"}']}}
setblock 7 -59 41 dark_oak_wall_sign[facing=north]{is_waxed:1b,front_text:{has_glowing_text:1b,messages:['{"text": "HUB", "color": "gold", "bold": true, "clickEvent": {"action": "run_command", "value": "/function mcai:showcase/hub"}}','{"text": "Back to the", "color": "white"}','{"text": "elephant clock", "color": "white"}','{"text": "", "color": "white"}']}}
