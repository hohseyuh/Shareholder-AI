# The elephant clock that al-Jazari designed around 1200
kill @e[type=glow_item_frame,x=-12,y=-60,z=-12,dx=24,dy=25,dz=24]
fill -4 -60 -6 -3 -58 -5 gray_concrete
fill -4 -60 -6 -3 -60 -5 light_gray_concrete
fill -4 -60 -3 -3 -58 -2 gray_concrete
fill -4 -60 -3 -3 -60 -2 light_gray_concrete
fill 2 -60 -6 3 -58 -5 gray_concrete
fill 2 -60 -6 3 -60 -5 light_gray_concrete
fill 2 -60 -3 3 -58 -2 gray_concrete
fill 2 -60 -3 3 -60 -2 light_gray_concrete
fill -4 -57 -6 3 -54 -2 gray_concrete
fill 4 -56 -5 6 -53 -3 gray_concrete
fill 4 -56 -7 4 -54 -6 light_gray_concrete
fill 4 -56 -2 4 -54 -1 light_gray_concrete
fill 7 -57 -4 7 -55 -4 gray_concrete
fill 8 -59 -4 8 -56 -4 gray_concrete
setblock 9 -59 -4 light_gray_concrete
setblock 6 -54 -3 black_concrete
setblock 6 -54 -5 black_concrete
setblock 7 -56 -3 end_rod[facing=east]
setblock 7 -56 -5 end_rod[facing=east]
fill -5 -57 -4 -5 -55 -4 light_gray_concrete
# Blanket and saddle
fill -3 -53 -6 2 -53 -2 red_concrete
fill -3 -55 -1 2 -53 -1 red_concrete
fill -3 -55 -7 2 -53 -7 red_concrete
fill -3 -56 -1 2 -56 -1 gold_block
fill -3 -56 -7 2 -56 -7 gold_block
# The tower with the clock
fill -3 -52 -6 -3 -48 -6 cut_copper
fill -3 -52 -2 -3 -48 -2 cut_copper
fill 2 -52 -6 2 -48 -6 cut_copper
fill 2 -52 -2 2 -48 -2 cut_copper
fill -2 -52 -3 1 -48 -3 white_terracotta
fill -2 -52 -5 1 -48 -5 white_terracotta
fill -1 -51 -3 0 -49 -3 gold_block
fill -4 -47 -7 3 -47 -1 dark_prismarine
fill -3 -46 -6 2 -46 -2 gold_block
fill -2 -45 -5 1 -44 -3 gold_block
fill -1 -43 -4 0 -43 -4 gold_block
setblock 0 -42 -4 lightning_rod
setblock -4 -48 -7 lantern[hanging=true]
setblock 3 -48 -7 lantern[hanging=true]
setblock -4 -48 -1 lantern[hanging=true]
setblock 3 -48 -1 lantern[hanging=true]
summon glow_item_frame -1 -50 -2 {Facing:3b,Fixed:1b,Invisible:1b,Invulnerable:1b,Item:{id:"minecraft:clock",count:1}}
summon glow_item_frame 0 -50 -2 {Facing:3b,Fixed:1b,Invisible:1b,Invulnerable:1b,Item:{id:"minecraft:clock",count:1}}
