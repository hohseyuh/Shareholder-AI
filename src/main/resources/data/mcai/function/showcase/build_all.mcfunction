# Slimes that spawned before the map was ready. Small ones do not split when they die.
execute as @e[type=slime] run data merge entity @s {Size:0}
kill @e[type=slime]
function mcai:showcase/clear
function mcai:showcase/build_plaza
function mcai:showcase/build_clock
function mcai:showcase/build_mine
function mcai:showcase/build_lab
function mcai:showcase/build_gate
function mcai:showcase/build_arena
forceload remove -80 -80 80 80
execute as @a at @s run function mcai:showcase/hub
