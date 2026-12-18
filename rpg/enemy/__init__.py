"""
Echoes of Asterra - Enemy Package
Re-exports every enemy, boss and loot class for backward-compatible imports.
"""
from rpg.enemy.loot import DroppedItem
from rpg.enemy.base import Enemy, get_enemy_ui_fonts
from rpg.enemy.wildlife import (
    Slime, Wolf, SporeHostWolf, Skeleton, Mage, Goblin, Knight,
    ForestGuardian, BanditLeader, MireLurker, BogLeech, TempleGuardian, BanditRaider
)
from rpg.enemy.conspiracy import CorruptLieutenantBran, ShadowParasite, ShadowAssassin
from rpg.enemy.nemesis import NemesisCaptainEnemy, ChronoDoppelganger
from rpg.enemy.bosses import MireLeviathanBoss, GrandUsurperBoss, AeonSentinel

__all__ = [
    "DroppedItem", "Enemy", "get_enemy_ui_fonts",
    "Slime", "Wolf", "SporeHostWolf", "Skeleton", "Mage", "Goblin", "Knight",
    "ForestGuardian", "BanditLeader", "MireLurker", "BogLeech", "TempleGuardian", "BanditRaider",
    "CorruptLieutenantBran", "ShadowParasite", "ShadowAssassin",
    "NemesisCaptainEnemy", "ChronoDoppelganger",
    "MireLeviathanBoss", "GrandUsurperBoss", "AeonSentinel",
]
