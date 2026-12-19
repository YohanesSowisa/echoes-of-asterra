"""
Echoes of Asterra - Enemy Conspiracy
Shadow Syndicate enemies: corrupt officers, parasites and assassins.
"""
"""
Echoes of Asterra - Enemy Classes
Defines the base enemy class, specific enemy archetypes, and dropped loot items.
"""
import pygame
from typing import Tuple, List
from rpg.ai import EnemyAI


from rpg.enemy.base import Enemy
class CorruptLieutenantBran(Enemy):
    """
    Corrupt Guard Lieutenant serving as a peripheral operative for the Shadow Syndicate.
    Engages in heavy melee combat with sword strikes and shield deflection.
    """
    def __init__(self, pos: Tuple[float, float], groups: List[pygame.sprite.Group]) -> None:
        super().__init__(pos, groups, "Lieutenant Bran", "knight")
        self.suspect_id = "bran"
        self.hp = 120
        self.max_hp = 120
        self.atk = 18
        self.defense = 7
        self.speed = 2.4
        self.exp_reward = 100
        self.gold_reward = 50
        self.ai = EnemyAI(self.pos, vision_radius=320.0, attack_radius=44.0)
        self.loot_table = {
            "Syndicate Cipher Fragment #1": 1.0,
            "Red Potion": 0.50,
            "Iron Ore": 0.80
        }

    def die(self) -> None:
        if self.game and hasattr(self.game, "conspiracy_manager") and self.game.conspiracy_manager:
            self.game.conspiracy_manager.neutralize_suspect(self.suspect_id, getattr(self.game, "player", None))
        super().die()

class ShadowParasite(Enemy):
    """
    Spectral void parasite manipulating an afflicted NPC's mind.
    Engages in fast erratic movements with psychic Mind Flay pulses.
    """
    def __init__(self, pos: Tuple[float, float], groups: List[pygame.sprite.Group], target_npc_id: str = "garth") -> None:
        super().__init__(pos, groups, "Shadow Parasite", "mage")
        self.target_npc_id = target_npc_id
        self.hp = 85
        self.max_hp = 85
        self.atk = 14
        self.defense = 4
        self.speed = 2.8
        self.exp_reward = 80
        self.gold_reward = 40
        self.ai = EnemyAI(self.pos, vision_radius=350.0, attack_radius=50.0)
        self.loot_table = {
            "Shadow Residue": 1.0,
            "Blue Potion": 0.50,
            "Asterra Heart": 0.10
        }

    def die(self) -> None:
        if self.game:
            from rpg.combat import DamageNumber
            DamageNumber(self.rect.center, "✨ PARASITE EXORCISED!", (140, 220, 255), [self.game.ui_sprites], size=18)
            if hasattr(self.game, "particles"):
                self.game.particles.create_magic_sparkles(self.rect.center, (100, 200, 255))
            if hasattr(self.game, "sound_manager"):
                self.game.sound_manager.play_sound("magic")
            if hasattr(self.game, "conspiracy_manager") and self.game.conspiracy_manager:
                self.game.conspiracy_manager.exorcise_npc(self.target_npc_id, getattr(self.game, "player", None))
        super().die()

class ShadowAssassin(Enemy):
    """
    Agile stealth operative executing covert sabotage plots for the Shadow Syndicate.
    Possesses high movement speed and critical strike ambush lunges.
    """
    def __init__(self, pos: Tuple[float, float], groups: List[pygame.sprite.Group], sabotage_id: str = "sabotage_ruins_plaza") -> None:
        super().__init__(pos, groups, "Shadow Assassin", "hunter_forest")
        self.kill_type = "shadow_assassin"
        self.sabotage_id = sabotage_id
        self.hp = 95
        self.max_hp = 95
        self.atk = 17
        self.defense = 5
        self.speed = 3.6
        self.exp_reward = 75
        self.gold_reward = 35
        self.ai = EnemyAI(self.pos, vision_radius=360.0, attack_radius=42.0)
        self.loot_table = {
            "Shadow Residue": 0.60,
            "Red Potion": 0.40,
            "Iron Ore": 0.50
        }

    def die(self) -> None:
        if self.game:
            from rpg.combat import DamageNumber
            DamageNumber(self.rect.center, "⚔️ ASSASSIN ELIMINATED!", (255, 100, 100), [self.game.ui_sprites], size=16)
        super().die()
