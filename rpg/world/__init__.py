"""
Echoes of Asterra - World Package
Re-exports the world manager and sprites for backward-compatible imports.
"""
from rpg.world.manager import WorldManager
from rpg.world.interactables import (
    WAYPOINT_POSITIONS, WaypointObelisk, PactAltarSprite, LeylineSprite, MireHerbSprite, SporeNestSprite
)
from rpg.world.props import ChestSprite, SettlementDecorationProp

__all__ = [
    "WorldManager", "WAYPOINT_POSITIONS", "WaypointObelisk", "PactAltarSprite",
    "LeylineSprite", "MireHerbSprite", "SporeNestSprite", "ChestSprite",
    "SettlementDecorationProp",
]
