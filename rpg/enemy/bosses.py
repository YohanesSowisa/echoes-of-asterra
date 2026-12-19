"""
Echoes of Asterra - Enemy Bosses
World bosses: Mire Leviathan, Grand Usurper and the Aeon Sentinel.
"""
"""
Echoes of Asterra - Enemy Classes
Defines the base enemy class, specific enemy archetypes, and dropped loot items.
"""
import pygame
from typing import Tuple, List
from rpg.ai import EnemyAI


from rpg.enemy.base import Enemy
from rpg.enemy.wildlife import BogLeech
from rpg.enemy.conspiracy import ShadowAssassin
class MireLeviathanBoss(Enemy):
    """
    Tidal World Boss: Morvath, the Mire Leviathan.
    Colossal amphibious serpent boss residing in the Submerged Temple Sanctum.
    - Phase 1: High mobility, wide tail sweep strikes (AOE 80px), geyser eruptive water blasts.
    - Phase 2 (HP <= 50%): Enrages with Tidal Miasma Surge (ATK +4, Speed +0.6), summons Bog Leech reinforcements.
    - Drops: 2x Tidal Scale, 1x Conduit Core, 1x Sunken Relic, 150 Gold.
    """
    is_elite = True
    def __init__(self, pos: Tuple[float, float], groups: List[pygame.sprite.Group]) -> None:
        super().__init__(pos, groups, "Morvath, the Mire Leviathan", "boss")
        self.hp = 280
        self.max_hp = 280
        self.atk = 18
        self.defense = 6
        self.speed = 2.6
        self.xp_reward = 250
        self.gold_reward = 150
        self.attack_cooldown = 1.6
        self.kill_type = "mire_leviathan"
        self.enemy_key = "mire_leviathan"
        self.phase = 1
        self.is_enraged = False
        self.tail_sweep_timer = 0.0
        self.geyser_timer = 0.0

        # Boss scale hitbox
        self.hitbox = pygame.Rect(0, 0, 52, 44)
        self.hitbox.center = self.rect.center
        self.ai = EnemyAI(self.pos, vision_radius=420.0, attack_radius=90.0, patrol_radius=0.0)

        self.loot_table = {
            "Tidal Scale": 1.0,
            "Conduit Core": 1.0,
            "Sunken Relic": 1.0
        }

    def take_damage(self, amount: int) -> None:
        super().take_damage(amount)
        if self.hp <= 0:
            return

        # Check Phase 2 Shift at 50% HP
        if self.phase == 1 and self.hp <= self.max_hp // 2:
            self.phase = 2
            self.is_enraged = True
            self.atk += 4
            self.speed += 0.6
            self.attack_cooldown = 1.1
            if self.game:
                from rpg.combat import DamageNumber
                DamageNumber(self.rect.center, "🌊 TIDAL MIASMA SURGE! MORVATH ENRAGED!", (60, 220, 255), [self.game.ui_sprites], size=20)
                if hasattr(self.game, "camera"):
                    self.game.camera.trigger_shake(8.0, 250)
                if hasattr(self.game, "particles"):
                    self.game.particles.create_levelup_splash(self.rect.center)
                # Spawn 2 BogLeech reinforcements
                if hasattr(self.game, "visible_sprites") and hasattr(self.game, "enemies"):
                    b1 = BogLeech((self.pos.x - 40, self.pos.y + 30), [self.game.visible_sprites])
                    b2 = BogLeech((self.pos.x + 40, self.pos.y + 30), [self.game.visible_sprites])
                    b1.game = self.game
                    b2.game = self.game
                    self.game.enemies.extend([b1, b2])

    def die(self) -> None:
        if self.game and hasattr(self.game, "event_bus"):
            self.game.event_bus.emit(
                "boss_defeated",
                boss_id="mire_leviathan",
                boss_name=self.name,
                location="submerged_temple"
            )
        super().die()

class GrandUsurperBoss(Enemy):
    """
    Grand Inquisitor Vane, The Usurper (Pillar #2 Climax World Boss).
    Multi-phase boss commanding the Shadow Syndicate:
    Phase 1: Heavy Void blade strikes and Shadow Thrust.
    Phase 2 (<50% HP): Usurper's Dominion (+4 DEF, summons 2x ShadowAssassin bodyguards, Abyssal Guillotine).
    """
    is_elite = True
    def __init__(self, pos: Tuple[float, float], groups: List[pygame.sprite.Group]) -> None:
        super().__init__(pos, groups, "Grand Inquisitor Vane", "knight")
        self.hp = 320
        self.max_hp = 320
        self.atk = 20
        self.defense = 8
        self.speed = 2.6
        self.exp_reward = 300
        self.gold_reward = 200
        self.is_boss = True
        self.phase_2_triggered = False
        self.ai = EnemyAI(self.pos, vision_radius=420.0, attack_radius=55.0)
        self.loot_table = {
            "Usurper's Royal Signet Ring": 1.0,
            "Crown of Shadows": 1.0,
            "Shadow Residue": 1.0,
            "Starlight Crystal": 0.80
        }

    def take_damage(self, amount: int) -> None:
        super().take_damage(amount)
        # Phase 2 Enrage Trigger (<50% HP)
        if not self.phase_2_triggered and self.hp > 0 and self.hp <= (self.max_hp * 0.5):
            self.phase_2_triggered = True
            self.defense += 4
            self.atk += 4
            self.speed = 3.0
            if self.game:
                from rpg.combat import DamageNumber
                DamageNumber(self.rect.center, "👑 USURPER'S DOMINION ACTIVATED!", (255, 60, 60), [self.game.ui_sprites], size=22)
                if hasattr(self.game, "particles"):
                    self.game.particles.create_kill_splash(self.rect.center, (180, 40, 220))
                if hasattr(self.game, "sound_manager"):
                    self.game.sound_manager.play_sound("boss_roar")
                
                # Summon 2x ShadowAssassin bodyguards
                for offset_x in [-48, 48]:
                    spawn_pos = (self.pos.x + offset_x, self.pos.y)
                    assassin = ShadowAssassin(spawn_pos, [self.game.visible_sprites])
                    assassin.game = self.game
                    assassin.sound_manager = self.game.sound_manager
                    assassin.particles = self.game.particles
                    self.game.enemies.append(assassin)

    def die(self) -> None:
        if self.game:
            if hasattr(self.game, "event_bus") and self.game.event_bus:
                self.game.event_bus.emit(
                    "boss_defeated",
                    boss_id="grand_usurper",
                    boss_name=self.name,
                    location="dungeon"
                )
            from rpg.combat import DamageNumber
            DamageNumber(self.rect.center, "👑 THE USURPER HAS FALLEN!", (255, 215, 0), [self.game.ui_sprites], size=22)
            if hasattr(self.game, "particles"):
                self.game.particles.create_levelup_splash(self.rect.center)
            if hasattr(self.game, "sound_manager"):
                self.game.sound_manager.play_sound("triumph")
            if hasattr(self.game, "conspiracy_manager") and self.game.conspiracy_manager:
                self.game.conspiracy_manager.resolve_conspiracy(getattr(self.game, "player", None))
        super().die()

class AeonSentinel(Enemy):
    """
    Primordial Climax Boss guarding the Spacetime Fabric.
    Features massive temporal health, heavy defenses, spacetime shockwaves, and guaranteed Aeon Core drop.
    """
    is_elite = True
    def __init__(
        self,
        pos: Tuple[float, float],
        groups: List[pygame.sprite.Group],
        level: int = 10
    ) -> None:
        super().__init__(pos, groups, "Aeon Sentinel", "knight")
        self.enemy_type = "aeon_sentinel"
        self.is_boss = True
        self.level = level
        self.max_hp = 450.0
        self.hp = 450.0
        self.atk = 38.0
        self.defense = 18.0
        self.speed = 2.0
        self.xp_reward = 350
        self.gold_reward = 300
        self.attack_cooldown = 1.0
        self.ai = EnemyAI(self.pos, vision_radius=450.0, attack_radius=60.0)
        self.loot_table = {
            "Aeon Core": 1.0,
            "Topaz": 1.0,
            "Ancient Relic": 1.0
        }

    def die(self) -> None:
        if self.game:
            from rpg.combat import DamageNumber
            DamageNumber(self.rect.center, "🌌 CONTINUUM STABILIZED!", (220, 180, 255), [self.game.ui_sprites], size=18)
            player = getattr(self.game, "player", None)
            if hasattr(self.game, "chrono_manager") and self.game.chrono_manager:
                self.game.chrono_manager.on_aeon_sentinel_defeated(player)
            if hasattr(self.game, "event_bus") and self.game.event_bus:
                self.game.event_bus.emit("aeon_sentinel_defeated", boss_name=self.name)
        super().die()
