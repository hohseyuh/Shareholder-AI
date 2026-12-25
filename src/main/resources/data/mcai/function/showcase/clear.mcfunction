# Removes everyone and everything the last scene left behind
npcs clear
kill @e[tag=showcase]
kill @e[type=item]
kill @e[type=arrow]
schedule clear mcai:showcase/calm
function mcai:showcase/calm
