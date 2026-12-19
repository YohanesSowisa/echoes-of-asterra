"""
Echoes of Asterra - Enemy Wildlife
Standard wilderness, cave, mire and caravan enemy archetypes.
"""
"""
Echoes of Asterra - Enemy Classes
Defines the base enemy class, specific enemy archetypes, and dropped loot items.
"""
import pygame
from typing import Tuple, List, Optional
from rpg.ai import EnemyAI


from rpg.enemy.base import Enemy
class Slime(Enemy):
    """Bouncing soft forest slimes. Sluggish speed, common drops."""
    def __init__(self, pos: Tuple[float, float], groups: List[pygame.sprite.Group]) -> None:
        super().__init__(pos, groups, "Slime", "slime")
        self.hp = 30
        self.max_hp = 30
        self.atk = 9
        self.defense = 1
        self.speed = 1.8
        self.xp_reward = 8
        self.gold_reward = 3
        self.attack_cooldown = 0.9

        # Loot drop chances
        self.loot_table = {
            "Forest Apple": 0.35,
            "Red Potion": 0.12
        }

        # Custom smaller hitbox
        self.hitbox = pygame.Rect(0, 0, 28, 16)
        self.hitbox.center = self.rect.center
        self.ai = EnemyAI(self.pos, vision_radius=300.0, attack_radius=48.0)

class Wolf(Enemy):
    """Agile forest canine. Fast speed, pounces, medium stats."""
    def __init__(self, pos: Tuple[float, float], groups: List[pygame.sprite.Group]) -> None:
        super().__init__(pos, groups, "Wolf", "wolf")
        self.hp = 55
        self.max_hp = 55
        self.atk = 12
        self.defense = 2
        self.speed = 3.2
        self.xp_reward = 16
        self.gold_reward = 6
        self.attack_cooldown = 1.2

        self.loot_table = {
            "Oak Wood": 0.35,
            "Baked Bread": 0.15
        }
        self.ai = EnemyAI(self.pos, vision_radius=380.0, attack_radius=54.0)

class SporeHostWolf(Enemy):
    """
    Mutated canine infected by Leyline Spore Rot (Ecology rot_level >= 60%).
    +25% ATK (15), infused with toxic spore aura.
    On death, erupts in a 60px toxic spore cloud dealing 15 damage and poisoning nearby entities.
    """
    def __init__(self, pos: Tuple[float, float], groups: List[pygame.sprite.Group]) -> None:
        super().__init__(pos, groups, "Spore-Host Wolf", "wolf")
        self.hp = 68
        self.max_hp = 68
        self.atk = 15
        self.defense = 3
        self.speed = 3.5
        self.xp_reward = 28
        self.gold_reward = 12
        self.attack_cooldown = 1.0
        self.kill_type = "spore_host_wolf"
        self.enemy_key = "spore_host_wolf"

        self.loot_table = {
            "Luminescent Spore": 0.60,
            "Mire Reed": 0.40,
            "Beast Leather": 0.50
        }
        self.ai = EnemyAI(self.pos, vision_radius=400.0, attack_radius=58.0)

    def die(self) -> None:
        # Trigger toxic spore death burst
        if self.game:
            from rpg.combat import DamageNumber
            DamageNumber(self.rect.center, "💥 SPORE BURST!", (120, 255, 100), [self.game.ui_sprites], size=16)
            if hasattr(self.game, "particles"):
                self.game.particles.create_magic_sparkles(self.rect.center, (80, 240, 90))
            if hasattr(self.game, "player") and self.game.player:
                p = self.game.player
                dist = (pygame.math.Vector2(self.rect.center) - p.pos).length()
                if dist <= 60.0:
                    p.take_damage(15)
        super().die()

class Skeleton(Enemy):
    """Armored undead warrior. Medium health and damage."""
    def __init__(self, pos: Tuple[float, float], groups: List[pygame.sprite.Group]) -> None:
        super().__init__(pos, groups, "Skeleton", "skeleton")
        self.hp = 95
        self.max_hp = 95
        self.atk = 26
        self.defense = 5
        self.speed = 2.4
        self.xp_reward = 35
        self.gold_reward = 12
        self.attack_cooldown = 1.0

        self.loot_table = {
            "Iron Ore": 0.40,
            "Steel Blade": 0.05
        }
        self.ai = EnemyAI(self.pos, vision_radius=340.0, attack_radius=56.0)

class Mage(Enemy):
    """Ranged spellcaster. Spawns dark bolt magic projectiles."""
    def __init__(self, pos: Tuple[float, float], groups: List[pygame.sprite.Group]) -> None:
        super().__init__(pos, groups, "Shadow Mage", "mage")
        self.hp = 60
        self.max_hp = 60
        self.atk = 10
        self.defense = 2
        self.magic = 24
        self.speed = 2.2
        self.xp_reward = 40
        self.gold_reward = 15
        self.attack_cooldown = 1.2

        self.loot_table = {
            "Blue Potion": 0.35,
            "Glow Amulet": 0.06
        }
        self.ai = EnemyAI(self.pos, vision_radius=420.0, attack_radius=220.0)

    def perform_attack(self) -> None:
        """Casts a dark bolt spell projectile towards the player."""
        self.state = "attack"
        self.frame_index = 0.0
        self.attack_timer = self.attack_cooldown

        self.sound_manager.play_sound("magic")

        to_player = self.game.player.pos - self.pos
        if to_player.length_squared() > 0:
            to_player = to_player.normalize()

        if abs(to_player.x) > abs(to_player.y):
            self.direction = "right" if to_player.x > 0 else "left"
        else:
            self.direction = "down" if to_player.y > 0 else "up"

        from rpg.combat import Projectile
        Projectile(
            pos=self.rect.center,
            direction=self.direction,
            speed=320.0,
            damage=14 + self.magic,
            is_magic=True,
            proj_type="dark_bolt",
            groups=[self.game.visible_sprites, self.game.projectiles],
            attacker=self
        )

class Goblin(Enemy):
    """Small fast scavenger. Steals items and flees quickly."""
    def __init__(self, pos: Tuple[float, float], groups: List[pygame.sprite.Group]) -> None:
        super().__init__(pos, groups, "Goblin", "goblin")
        self.hp = 45
        self.max_hp = 45
        self.atk = 14
        self.defense = 1
        self.speed = 3.0
        self.xp_reward = 18
        self.gold_reward = 7
        self.attack_cooldown = 0.7


        self.loot_table = {
            "Iron Ore": 0.25,
            "Forest Apple": 0.30,
            "Red Potion": 0.15
        }
        self.ai = EnemyAI(self.pos, vision_radius=320.0, attack_radius=40.0)

class Knight(Enemy):
    """Heavy armored knight. High health, defense, and high damage."""
    def __init__(self, pos: Tuple[float, float], groups: List[pygame.sprite.Group]) -> None:
        super().__init__(pos, groups, "Corrupted Knight", "knight")
        self.hp = 90
        self.max_hp = 90
        self.atk = 18
        self.defense = 6  # Blocks high amount of damage
        self.speed = 1.5
        self.xp_reward = 60
        self.gold_reward = 35
        self.attack_cooldown = 1.8

        self.loot_table = {
            "Iron Ore": 0.50,
            "Iron Aegis": 0.08,
            "Iron Helmet": 0.12
        }
        self.ai = EnemyAI(self.pos, vision_radius=300.0, attack_radius=52.0)

class ForestGuardian(Enemy):
    """Corrupted Forest Guardian mini-boss. Defeating it emits 'boss_forest_guardian' event
    into world_state.completed_event_ids, which is required to unlock MAP_CAVE."""
    is_elite = True
    def __init__(self, pos: Tuple[float, float], groups: List[pygame.sprite.Group]) -> None:
        super().__init__(pos, groups, "Forest Guardian", "wolf")
        self.hp = 200
        self.max_hp = 200
        self.atk = 16
        self.defense = 5
        self.speed = 2.2
        self.xp_reward = 150
        self.gold_reward = 80
        self.attack_cooldown = 1.4
        self.kill_type = "forest_guardian"
        self.enemy_key = "forest_guardian"

        self.loot_table = {
            "Oak Wood": 0.80,
            "Forest Apple": 1.00,
            "Glow Amulet": 0.25,
            "Red Potion": 0.50
        }
        self.ai = EnemyAI(self.pos, vision_radius=400.0, attack_radius=56.0)

    def die(self) -> None:
        """Emits boss_forest_guardian completion flag into world_state on death."""
        if self.game and hasattr(self.game, "world_state"):
            self.game.world_state.completed_event_ids.add("boss_forest_guardian")
        if self.game and hasattr(self.game, "event_bus"):
            self.game.event_bus.emit("boss_defeated", boss_id="forest_guardian", boss_name=self.name)
        super().die()

class BanditLeader(Enemy):
    """Bandit Warlord mini-boss in the Ruins. Defeating it emits 'boss_bandit_leader' event
    into world_state.completed_event_ids, which is required to unlock MAP_RUINS access paths."""
    is_elite = True
    def __init__(self, pos: Tuple[float, float], groups: List[pygame.sprite.Group]) -> None:
        super().__init__(pos, groups, "Bandit Warlord", "knight")
        self.hp = 280
        self.max_hp = 280
        self.atk = 20
        self.defense = 6
        self.speed = 2.0
        self.xp_reward = 200
        self.gold_reward = 120
        self.attack_cooldown = 1.5
        self.kill_type = "bandit_leader"
        self.enemy_key = "bandit_leader"

        self.loot_table = {
            "Iron Ore": 0.60,
            "Steel Blade": 0.20,
            "Ancient Relic": 0.30,
            "Red Potion": 0.50
        }
        self.ai = EnemyAI(self.pos, vision_radius=380.0, attack_radius=54.0)

    def update(self, dt: float) -> None:
        # Field Dressing HP Recovery (Pillar #5 Phase 2)
        if self.hp < self.max_hp:
            is_embargoed = False
            if self.game and hasattr(self.game, "monopoly_manager") and self.game.monopoly_manager:
                is_embargoed = self.game.monopoly_manager.is_faction_embargoed("bandits", "medicinal_herb")
            if not is_embargoed:
                self.hp = min(float(self.max_hp), self.hp + 3.0 * dt)
        super().update(dt)

    def die(self) -> None:
        """Emits boss_bandit_leader completion flag into world_state on death."""
        if self.game and hasattr(self.game, "world_state"):
            self.game.world_state.completed_event_ids.add("boss_bandit_leader")
        if self.game and hasattr(self.game, "event_bus"):
            self.game.event_bus.emit("boss_defeated", boss_id="bandit_leader", boss_name=self.name)
        super().die()

class MireLurker(Enemy):
    """Amphibious wetland stalker. Camouflages in murky mire waters and pounces."""
    def __init__(self, pos: Tuple[float, float], groups: List[pygame.sprite.Group]) -> None:
        super().__init__(pos, groups, "Mire Lurker", "goblin")
        self.hp = 65
        self.max_hp = 65
        self.atk = 14
        self.defense = 3
        self.speed = 2.8
        self.xp_reward = 22
        self.gold_reward = 8
        self.attack_cooldown = 1.0
        self.kill_type = "mire_lurker"
        self.enemy_key = "mire_lurker"
        self.loot_table = {
            "Mire Reed": 0.60,
            "Sunken Relic": 0.15,
            "Red Potion": 0.20
        }
        self.ai = EnemyAI(self.pos, vision_radius=320.0, attack_radius=50.0)

class BogLeech(Enemy):
    """Swarming marsh parasite. Fast, attaches on hit to inflict movement slow."""
    def __init__(self, pos: Tuple[float, float], groups: List[pygame.sprite.Group]) -> None:
        super().__init__(pos, groups, "Bog Leech", "slime")
        self.hp = 35
        self.max_hp = 35
        self.atk = 8
        self.defense = 1
        self.speed = 3.4
        self.xp_reward = 12
        self.gold_reward = 4
        self.attack_cooldown = 0.8
        self.kill_type = "bog_leech"
        self.enemy_key = "bog_leech"
        self.loot_table = {
            "Leech Mucus": 0.50,
            "Mire Reed": 0.30
        }
        self.ai = EnemyAI(self.pos, vision_radius=280.0, attack_radius=36.0)

class TempleGuardian(Enemy):
    """Ancient stone construct safeguarding the Submerged Temple. High defense and poise."""
    def __init__(self, pos: Tuple[float, float], groups: List[pygame.sprite.Group]) -> None:
        super().__init__(pos, groups, "Temple Guardian", "knight")
        self.hp = 90
        self.max_hp = 90
        self.atk = 16
        self.defense = 8
        self.speed = 2.2
        self.xp_reward = 35
        self.gold_reward = 15
        self.attack_cooldown = 1.3
        self.kill_type = "temple_guardian"
        self.enemy_key = "temple_guardian"
        self.loot_table = {
            "Tidal Scale": 0.30,
            "Iron Ore": 0.50,
            "Starlight Crystal": 0.15
        }
        self.ai = EnemyAI(self.pos, vision_radius=340.0, attack_radius=52.0)

class BanditRaider(Enemy):
    """
    Mercenary bandit ambushing trade caravans across regional roads (Pillar #3 Phase 3).
    High agility raider targeting supply convoys and player escorts.
    """
    def __init__(self, pos: Tuple[float, float], groups: List[pygame.sprite.Group], caravan_target_id: Optional[int] = None) -> None:
        super().__init__(pos, groups, "Bandit Raider", "goblin")
        self.hp = 85
        self.max_hp = 85
        self.atk = 15
        self.defense = 4
        self.speed = 3.2
        self.exp_reward = 45
        self.gold_reward = 20
        self.caravan_target_id = caravan_target_id
        self.ai = EnemyAI(self.pos, vision_radius=320.0, attack_radius=38.0)
        self.loot_table = {
            "Iron Ore": 0.50,
            "Red Potion": 0.35,
            "Herb": 0.60
        }

    def update(self, dt: float) -> None:
        # Field Dressing HP Recovery (Pillar #5 Phase 2)
        if self.hp < self.max_hp:
            is_embargoed = False
            if self.game and hasattr(self.game, "monopoly_manager") and self.game.monopoly_manager:
                is_embargoed = self.game.monopoly_manager.is_faction_embargoed("bandits", "medicinal_herb")
            if not is_embargoed:
                self.hp = min(float(self.max_hp), self.hp + 2.0 * dt)
        super().update(dt)

    def die(self) -> None:
        if self.game:
            from rpg.combat import DamageNumber
            DamageNumber(self.rect.center, "💀 RAIDER DEFEATED!", (255, 180, 50), [self.game.ui_sprites], size=14)
            # Notify caravan manager if associated with an ambush
            if hasattr(self.game, "living_world") and hasattr(self.game.living_world, "caravans"):
                self.game.living_world.caravans.on_ambush_enemy_killed(self.caravan_target_id, getattr(self.game, "player", None))
            elif hasattr(self.game, "caravans") and self.game.caravans:
                self.game.caravans.on_ambush_enemy_killed(self.caravan_target_id, getattr(self.game, "player", None))
            elif hasattr(self.game, "caravan_manager") and self.game.caravan_manager:
                self.game.caravan_manager.on_ambush_enemy_killed(self.caravan_target_id, getattr(self.game, "player", None))
        super().die()
