# Builds Jazari's Workshop. Only for a new, default Superflat world: it replaces what stands there.
execute unless block 0 -63 0 dirt run tellraw @s {"text": "Jazari's Workshop needs a new Superflat world. Nothing was changed.", "color": "red"}
execute unless block 0 -63 0 dirt run return fail
gamerule doMobSpawning false
gamerule doDaylightCycle false
gamerule doWeatherCycle false
gamerule mobGriefing false
gamerule sendCommandFeedback false
gamerule doInsomnia false
difficulty normal
gamemode creative @a
setworldspawn 0 -60 11 180
forceload add -80 -80 80 80
tp @a 0 -60 11 180 -12
# The chunks need a moment to load
schedule function mcai:showcase/build_all 3s
