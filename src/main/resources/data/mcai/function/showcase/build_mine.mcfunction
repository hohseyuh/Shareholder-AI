# Station 2: a cave with three kinds of ore
fill 38 -60 -10 60 -48 10 air
fill 36 -61 -6 44 -61 6 coarse_dirt
fill 42 -60 -9 58 -56 9 stone
fill 43 -55 -8 57 -54 8 andesite
fill 45 -53 -6 55 -52 6 stone
fill 48 -51 -3 53 -51 3 mossy_cobblestone
fill 42 -60 -5 51 -57 5 air
fill 42 -61 -5 51 -61 5 gravel
fill 42 -60 -6 42 -56 -6 dark_oak_log
fill 42 -60 6 42 -56 6 dark_oak_log
fill 42 -56 -6 42 -56 6 dark_oak_log[axis=z]
setblock 44 -57 -3 lantern[hanging=true]
setblock 44 -57 3 lantern[hanging=true]
setblock 49 -57 -3 lantern[hanging=true]
setblock 49 -57 3 lantern[hanging=true]
# The ores stick out of the wall, so he sees them from everywhere
setblock 51 -60 -3 coal_ore
setblock 51 -59 -3 coal_ore
setblock 51 -60 0 diamond_ore
setblock 51 -59 0 diamond_ore
setblock 51 -60 3 iron_ore
setblock 51 -59 3 iron_ore
fill 41 -60 -7 41 -59 -7 chiseled_sandstone
fill 41 -60 7 41 -59 9 chiseled_sandstone
setblock 40 -59 7 dark_oak_wall_sign[facing=west]{is_waxed:1b,front_text:{has_glowing_text:1b,messages:['{"text": "RESTART", "color": "gold", "bold": true, "clickEvent": {"action": "run_command", "value": "/function mcai:showcase/mine"}}','{"text": "", "color": "white"}','{"text": "", "color": "white"}','{"text": "", "color": "white"}']}}
setblock 40 -59 9 dark_oak_wall_sign[facing=west]{is_waxed:1b,front_text:{has_glowing_text:1b,messages:['{"text": "HUB", "color": "gold", "bold": true, "clickEvent": {"action": "run_command", "value": "/function mcai:showcase/hub"}}','{"text": "Back to the", "color": "white"}','{"text": "elephant clock", "color": "white"}','{"text": "", "color": "white"}']}}
