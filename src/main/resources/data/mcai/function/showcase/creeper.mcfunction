kill @e[type=creeper,tag=showcase]
execute unless entity @e[type=mcai:simple_npc] run tellraw @s {"text": "He is still dead. Wait a moment.", "color": "gray"}
execute at @e[type=mcai:simple_npc,limit=1,sort=nearest] run summon creeper ~4 ~ ~ {Tags:["showcase"],PersistenceRequired:1b}
