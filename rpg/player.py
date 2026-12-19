"""
Echoes of Asterra - Player Entity
Manages player movement, combat inputs, animations, stat scaling, inventory/gear, and skills.
"""
import pygame
import random
from typing import List, Any, Tuple
from rpg.sprite import BaseSprite
from rpg.constants import (
    DIR_DOWN, DIR_UP, DIR_LEFT, DIR_RIGHT,
    STATE_GAME_OVER, MAP_VILLAGE, ITEM_WEAPON, ITEM_SHIELD,
    SKILL_DASH, SKILL_HEALING, SKILL_FIREBALL, SKILL_ICE_SPIKE, SKILL_SWORD_MASTERY
)
from rpg.settings import (
    TILE_SIZE, PLAYER_RUN_MULTIPLIER, PLAYER_ROLL_SPEED,
    PLAYER_ROLL_DURATION, PLAYER_ROLL_COOLDOWN
)
from rpg.inventory import Inventory
from rpg.equipment import Equipment
from rpg.skills import SkillManager
from rpg.animation import entity_assets
from rpg.combat import DamageNumber
from rpg.collision import CollisionSystem

class Player(BaseSprite):
    """
    Main playable hero. Receives inputs, coordinates inventory/gear,
    moves, collides, attacks, blocks, and levels up.
    """
    def __init__(self, pos: Tuple[float, float], groups: List[pygame.sprite.Group], sound_manager: Any, particles: Any) -> None:
        super().__init__(pos, groups, layer=1)
        self.sound_manager = sound_manager
        self.particles = particles
        self.game = None  # Bound during game engine startup

        # --- BASE STATS (Level 1 - Re-balanced Difficulty) ---
        self.level = 1
        self.xp = 0
        self.xp_needed = 180
        self.gold = 10
        self.kill_count = 0
        self.titles: set = set()
        self.stamina_regen_rate = 14.0
        self.potion_cooldown_timer = 0.0

        # Town Return / Waypoint Recall Channeling
        self.is_channeling_recall = False
        self.recall_channel_timer = 0.0
        self.recall_channel_duration = 3.0

        self.base_max_hp = 100
        self.base_max_mana = 50
        self.base_max_stamina = 100

        self.base_atk = 10
        self.base_def = 2
        self.base_magic = 8
        self.base_speed = 3.2
        self.base_crit = 5  # percent

        # --- DYNAMIC/DERIVED STATS ---
        # Recalculated by inventory equipment updates
        self.max_hp = self.base_max_hp
        self.max_mana = self.base_max_mana
        self.max_stamina = self.base_max_stamina

        self.hp = self.max_hp
        self.mana = self.max_mana
        self.stamina = self.max_stamina

        self.atk = self.base_atk
        self.defense = self.base_def
        self.magic = self.base_magic
        self.speed = self.base_speed
        self.crit_chance = self.base_crit

        # --- MOVEMENT & PHYSICS ---
        self.velocity = pygame.math.Vector2(0, 0)
        # Custom tight combat hitbox (bottom half of character)
        self.hitbox = pygame.Rect(0, 0, 24, 20)
        self.hitbox.center = self.rect.center

        self.direction = DIR_DOWN
        self.state = "idle"
        self.is_running = False
        self.is_blocking = False

        # Knockback physical impulse
        self.knockback_vector = pygame.math.Vector2(0, 0)
        self.knockback_duration = 0.0

        # --- RECOVERY & REGEN TICKERS ---
        self.mana_regen_rate = 3.0  # mana per sec
        self.stamina_regen_rate = 15.0  # stamina per sec
        self.out_of_combat_timer: float = 5.0  # seconds since last combat action
        self.hp_regen_accumulator: float = 0.0
        self.regen_sparkle_timer: float = 0.0


        # --- TIMER COOLDOWNS & ELIXIR BUFFS ---
        self.action_timer = 0.0
        self.roll_cooldown_timer = 0.0
        self.i_frames_timer = 0.0
        self.is_invincible = False
        self.attack_cooldown_timer = 0.0
        self.waterstrider_timer: float = 0.0
        self.cleansing_draught_timer: float = 0.0
        self.leyline_surge_timer: float = 0.0
        self.slow_timer: float = 0.0
        self.slow_multiplier: float = 0.5

        # --- PARRY & PERFECT DODGE SYSTEM ---
        self.parry_window_timer = 0.0
        self.perfect_dodge_window = 0.0
        self._was_blocking_last_frame = False

        # --- COMBO SYSTEM ---
        self.combo_count = 0
        self.combo_timer = 0.0
        self.COMBO_WINDOW = 0.60

        # --- INVENTORY, GEAR, & SKILLS ---
        self.inventory = Inventory(24)
        self.equipment = Equipment()
        self.skill_manager = SkillManager()
        self.skill_manager.check_unlocks(self.level)

        # Skill buffs/shields
        self.has_shield_active = False

        # --- ELEMENTAL STATUS VULNERABILITY ---
        self.elemental_statuses: dict = {}  # element_name -> remaining_duration
        self.dot_tick_timer: float = 0.0    # DOT damage tick interval

        # --- GRAPHICS FRAME ---
        self.frame_index = 0.0
        self.prev_state = "idle"
        self.prev_direction = DIR_DOWN

        # Add basic starting items
        self.add_starter_items()

    def add_starter_items(self) -> None:
        """Grants the player basic starting consumables."""
        from rpg.items import create_item
        pot = create_item("Red Potion", 3)
        mp_pot = create_item("Blue Potion", 2)
        bread = create_item("Baked Bread", 2)

        if pot: self.inventory.add_item(pot)
        if mp_pot: self.inventory.add_item(mp_pot)
        if bread: self.inventory.add_item(bread)

    def reset_run_state(self) -> None:
        """Restores the hero to a fresh level-1 run without replacing the object."""
        self.level = 1
        self.xp = 0
        self.xp_needed = 180
        self.gold = 10
        self.kill_count = 0
        self.titles = set()
        self.potion_cooldown_timer = 0.0
        self.slow_timer = 0.0
        self.slow_multiplier = 0.5

        self.is_channeling_recall = False
        self.recall_channel_timer = 0.0
        self.recall_channel_duration = 3.0

        self.base_max_hp = 100
        self.base_max_mana = 50
        self.base_max_stamina = 100
        self.base_atk = 10
        self.base_def = 2
        self.base_magic = 8
        self.base_speed = 3.2
        self.base_crit = 5

        self.max_hp = self.base_max_hp
        self.max_mana = self.base_max_mana
        self.max_stamina = self.base_max_stamina
        self.hp = self.max_hp
        self.mana = self.max_mana
        self.stamina = self.max_stamina

        self.atk = self.base_atk
        self.defense = self.base_def
        self.magic = self.base_magic
        self.speed = self.base_speed
        self.crit_chance = self.base_crit

        self.velocity.update(0, 0)
        self.direction = DIR_DOWN
        self.state = "idle"
        self.is_running = False
        self.is_blocking = False

        self.knockback_vector.update(0, 0)
        self.knockback_duration = 0.0

        self.out_of_combat_timer = 5.0
        self.hp_regen_accumulator = 0.0
        self.regen_sparkle_timer = 0.0

        self.action_timer = 0.0
        self.roll_cooldown_timer = 0.0
        self.i_frames_timer = 0.0
        self.is_invincible = False
        self.attack_cooldown_timer = 0.0
        self.waterstrider_timer = 0.0
        self.cleansing_draught_timer = 0.0
        self.leyline_surge_timer = 0.0

        self.parry_window_timer = 0.0
        self.perfect_dodge_window = 0.0
        self._was_blocking_last_frame = False

        self.combo_count = 0
        self.combo_timer = 0.0

        self.inventory = Inventory(24)
        self.equipment = Equipment()
        self.skill_manager = SkillManager()
        self.skill_manager.check_unlocks(self.level)
        self.has_shield_active = False

        self.elemental_statuses = {}
        self.dot_tick_timer = 0.0

        self.frame_index = 0.0
        self.prev_state = "idle"
        self.prev_direction = DIR_DOWN

        self.add_starter_items()

    def trigger_invincibility(self, duration_ms: float) -> None:
        """Gives the player temporary damage invincibility frames."""
        self.i_frames_timer = duration_ms / 1000.0
        self.is_invincible = True

    def apply_slow_effect(self, duration: float) -> None:
        """Applies a movement slow debuff (e.g. from ice hazards)."""
        self.slow_timer = max(self.slow_timer, duration)

    def gain_xp(self, amount: int) -> None:
        """Gains experience points and handles level ups."""
        self.xp += amount
        if self.xp >= self.xp_needed:
            self.xp -= self.xp_needed
            self.level_up()

    def level_up(self) -> None:
        """Triggers player stat growth and skill unlocks on level up."""
        self.level += 1
        self.xp_needed = int(180 * (self.level ** 1.5))

        # Grow base stats
        self.base_max_hp += 12
        self.base_max_mana += 6
        self.base_max_stamina += 5
        self.base_atk += 2
        self.base_def += 1
        self.base_magic += 2

        # Recalculate stats with equipment modifiers
        self.equipment.recalculate_player_stats(self)

        # Partially restore HP/Mana (50% max recovery for realistic survival tension)
        self.hp = min(self.max_hp, self.hp + self.max_hp // 2)
        self.mana = min(self.max_mana, self.mana + self.max_mana // 2)
        self.stamina = self.max_stamina


        # Play Levelup sound and spark particles
        self.sound_manager.play_sound("levelup")
        self.particles.create_levelup_splash(self.hitbox.center)

        # Float text
        DamageNumber(self.rect.center, f"LEVEL UP! ({self.level})", (200, 60, 200), [self.game.ui_sprites], size=22)

        if hasattr(self, "game") and hasattr(self.game, "event_bus"):
            self.game.event_bus.emit("level_up", level=self.level, player=self, game=self.game)
            self.game.event_bus.emit("first_levelup")

        # Check skill unlocks
        newly_unlocked = self.skill_manager.check_unlocks(self.level)
        for skill_name in newly_unlocked:
            DamageNumber((self.rect.centerx, self.rect.centery - 24), f"Unlocked {skill_name}!", (250, 150, 10), [self.game.ui_sprites], size=16)

    def add_gold(self, amount: int) -> None:
        """Adds gold to player and emits gold_gained event."""
        self.gold = max(0, self.gold + amount)
        if hasattr(self, "game") and hasattr(self.game, "event_bus") and self.game.event_bus:
            self.game.event_bus.emit("gold_gained", amount=amount, total_gold=self.gold, player=self, game=self.game)


    def start_recall(self) -> Tuple[bool, str]:
        """Initiates Town Return / Waypoint Recall channeling."""
        if self.is_channeling_recall:
            return False, "Already channeling recall."
        if self.hp <= 0 or self.state == "dead":
            return False, "Cannot recall while dead."

        self.is_channeling_recall = True
        self.recall_channel_timer = 3.0
        self.recall_channel_duration = 3.0
        if hasattr(self, "game") and self.game and hasattr(self.game, "notification_manager"):
            from rpg.notification import NotificationPriority
            self.game.notification_manager.push_toast("✨ Channeling Recall to Town... (Do not move)", NotificationPriority.HIGH, (0, 220, 255))
        return True, "Channeling recall."

    def take_damage(self, amount: int) -> None:
        """Applies damage to health, triggers death sequence if HP is empty."""
        self.out_of_combat_timer = 0.0
        if self.is_channeling_recall:
            self.is_channeling_recall = False
            self.recall_channel_timer = 0.0
            if hasattr(self, "game") and self.game and hasattr(self.game, "notification_manager"):
                from rpg.notification import NotificationPriority
                self.game.notification_manager.push_toast("Recall interrupted by damage!", NotificationPriority.MEDIUM, (255, 100, 100))

        # Check pact damage taken modifier (e.g. +20% damage at night for Solar Seraph)
        if hasattr(self, "game") and self.game and hasattr(self.game, "pact_manager") and self.game.pact_manager:
            ws = getattr(self.game, "world_state", None)
            is_night = getattr(ws, "is_night", False) if ws else False
            dmg_mult = self.game.pact_manager.get_damage_taken_multiplier(is_night=is_night)
            amount = int(amount * dmg_mult)

        self.hp = max(0, self.hp - amount)
        if self.hp <= 0:
            self.state = "dead"
            self.velocity = pygame.math.Vector2(0, 0)
            self.knockback_duration = 0.0
            self.knockback_vector = pygame.math.Vector2(0, 0)
            self.action_timer = 2.0  # dead animation duration before game over
            self.sound_manager.play_sound("gameover")

    def execute_pact_ability(self) -> Tuple[bool, str]:
        """Executes the active Soul Pact signature primordial spell."""
        if not hasattr(self, "game") or not hasattr(self.game, "pact_manager") or not self.game.pact_manager:
            return False, "No pact manager available."
        enemies = getattr(self.game, "enemies", None) or []
        enemy_list = list(enemies)
        success, msg = self.game.pact_manager.cast_pact_ability(self, enemy_list)
        if success:
            active_p = self.game.pact_manager.state.active_pact_id
            col = (255, 220, 80) if active_p == "solar" else ((160, 60, 240) if active_p == "void" else (240, 160, 40))
            from rpg.combat import DamageNumber
            DamageNumber(self.rect.center, msg, col, [self.game.ui_sprites], size=16)
        return success, msg

    def apply_elemental_status(self, element: str, duration: float, attacker=None) -> None:
        """Applies an elemental status effect to the player (fire DOT, ice slow, poison DOT)."""
        from rpg.constants import ELEMENT_FIRE, ELEMENT_ICE, ELEMENT_POISON
        # Refresh or apply new status
        self.elemental_statuses[element] = max(
            self.elemental_statuses.get(element, 0.0), duration
        )
        # Immediate slow effect for ice
        if element == ELEMENT_ICE and hasattr(self, 'apply_slow_effect'):
            self.apply_slow_effect(duration * 0.5)

        from rpg.combat import DamageNumber
        elem_labels = {
            ELEMENT_FIRE: ("BURNING!", (255, 100, 30)),
            ELEMENT_ICE: ("FROZEN!", (60, 200, 255)),
            ELEMENT_POISON: ("POISONED!", (140, 255, 60)),
        }
        label, color = elem_labels.get(element, (f"{element.upper()}!", (200, 200, 200)))
        DamageNumber(self.rect.center, label, color, [self.game.ui_sprites], size=16)


    def perform_attack(self) -> None:
        """Triggers weapon combo strikes and finishers."""
        self.out_of_combat_timer = 0.0
        if self.state in ["attack", "roll", "dead"]:
            return


        if hasattr(self, "game") and hasattr(self.game, "event_bus"):
            self.game.event_bus.emit("first_combat")


        from rpg.weapon_types import WEAPON_CLASSES, WEAPON_SWORD
        eq_weapon = self.equipment.slots.get(ITEM_WEAPON)
        weapon_class = getattr(eq_weapon, "weapon_class", WEAPON_SWORD) if eq_weapon else WEAPON_SWORD
        wc = WEAPON_CLASSES.get(weapon_class, WEAPON_CLASSES[WEAPON_SWORD])

        # Evaluate if current attack is a Finisher strike
        is_finisher = (self.combo_count >= wc.combo_length)

        self.state = "attack"
        self.frame_index = 0.0
        self.action_timer = wc.attack_speed
        self.attack_cooldown_timer = wc.attack_speed + 0.1

        # Play attack sound
        if weapon_class == "axe":
            self.sound_manager.play_sound("sword")
        elif weapon_class == "hammer":
            self.sound_manager.play_sound("hit")
        elif weapon_class == "spear":
            self.sound_manager.play_sound("sword")
        elif weapon_class == "dagger":
            self.sound_manager.play_sound("click")
        else:
            self.sound_manager.play_sound("sword")

        # Range box scaled by WeaponClass and Soul Pact
        range_mult = wc.range_multiplier
        if hasattr(self, "game") and self.game and hasattr(self.game, "pact_manager") and self.game.pact_manager:
            range_mult *= self.game.pact_manager.get_attack_range_multiplier()

        sweep_w = int(TILE_SIZE * range_mult)
        sweep_h = int(TILE_SIZE * range_mult)
        if is_finisher and wc.finisher_aoe:
            sweep_w = int(TILE_SIZE * 2.2 * (range_mult / wc.range_multiplier))
            sweep_h = int(TILE_SIZE * 2.2 * (range_mult / wc.range_multiplier))
            sweep_rect = pygame.Rect(0, 0, sweep_w, sweep_h)
            sweep_rect.center = self.hitbox.center
        else:
            sweep_rect = pygame.Rect(0, 0, sweep_w, sweep_h)
            if self.direction == DIR_DOWN:
                sweep_rect.midtop = self.hitbox.midbottom
                sweep_rect.y += 4
            elif self.direction == DIR_UP:
                sweep_rect.midbottom = self.hitbox.midtop
                sweep_rect.y -= 4
            elif self.direction == DIR_LEFT:
                sweep_rect.midright = self.hitbox.midleft
                sweep_rect.x -= 4
            elif self.direction == DIR_RIGHT:
                sweep_rect.midleft = self.hitbox.midright
                sweep_rect.x += 4

        # Finisher notification with weapon-class specific name
        dmg_mult = wc.finisher_damage_mult if is_finisher else 1.0
        if is_finisher:
            finisher_label = wc.finisher_name.upper() if wc.finisher_name else "FINISHER"
            DamageNumber(self.rect.center, f"{finisher_label}!", (255, 200, 40), [self.game.ui_sprites], size=22)
            if hasattr(self.game, "camera"):
                self.game.camera.trigger_shake(6.0, 150)
            # Finisher invincibility (Dagger: Shadow Strike)
            if wc.finisher_invincibility_ms > 0:
                self.trigger_invincibility(wc.finisher_invincibility_ms)
            # Finisher crit bonus (Spear: guaranteed crit, Dagger: +50%)
            if wc.finisher_crit_bonus > 0:
                self.crit_chance += wc.finisher_crit_bonus

        # Apply Sword Mastery passive bonus if unlocked
        atk_boost = 4 if self.skill_manager.skills[SKILL_SWORD_MASTERY].unlocked else 0
        self.atk += atk_boost

        # Execute hit registration against active enemies
        from rpg.combat import CombatSystem
        hit_count = 0
        for enemy in list(self.game.enemies):
            if enemy.hp > 0 and sweep_rect.colliderect(enemy.hitbox):
                hit_success = CombatSystem.execute_hit(
                    self, enemy, [self.game.ui_sprites],
                    is_magic=False,
                    armor_pierce=wc.armor_pierce,
                    damage_multiplier=dmg_mult,
                    stun_duration=wc.stun_duration if is_finisher else 0.0
                )
                if hit_success:
                    hit_count += 1
                    # Apply finisher poise multiplier
                    if is_finisher and hasattr(enemy, 'take_poise_damage') and wc.finisher_poise_mult > 1.0:
                        bonus_poise = 12.0 * (wc.finisher_poise_mult - 1.0)
                        enemy.take_poise_damage(bonus_poise)
                    # Void Pulse visual spark on hit
                    if hasattr(self, "game") and self.game and hasattr(self.game, "pact_manager") and self.game.pact_manager:
                        if self.game.pact_manager.state.active_pact_id == "void":
                            self.particles.create_magic_sparkles(enemy.hitbox.center, (180, 50, 240))

        # ONLY update combo count if attack successfully hit an enemy
        if hit_count > 0:
            # Wire style scoring events
            if hasattr(self, 'game') and hasattr(self.game, 'style_scoring'):
                self.game.style_scoring.on_combo_hit(self.combo_count)
                if is_finisher:
                    self.game.style_scoring.on_finisher()

            if is_finisher:
                self.combo_count = 0
                self.combo_timer = 0.0
            else:
                self.combo_count += 1
                self.combo_timer = self.COMBO_WINDOW

        self.atk -= atk_boost
        # Restore crit chance if finisher bonus was applied
        if is_finisher and wc.finisher_crit_bonus > 0:
            self.crit_chance -= wc.finisher_crit_bonus

    def perform_roll(self) -> None:
        """Initiates a dodge roll maneuver (supports attack animation canceling & perfect dodge timing)."""
        if self.state in ["roll", "dead"]:
            return

        stamina_cost = 15
        if hasattr(self, "game") and self.game and hasattr(self.game, "pact_manager") and self.game.pact_manager:
            stamina_cost = int(stamina_cost * self.game.pact_manager.get_stamina_cost_multiplier())

        if self.stamina < stamina_cost:
            return

        self.stamina -= stamina_cost
        self.state = "roll"
        self.frame_index = 0.0
        self.action_timer = PLAYER_ROLL_DURATION / 1000.0
        self.roll_cooldown_timer = PLAYER_ROLL_COOLDOWN / 1000.0
        self.perfect_dodge_window = 0.22  # 220ms perfect dodge window

        # Grant invincibility frames during roll
        self.trigger_invincibility(PLAYER_ROLL_DURATION)

        # Wire style scoring: perfect dodge (roll during enemy attack window)
        if self.perfect_dodge_window > 0 and hasattr(self, 'game') and hasattr(self.game, 'style_scoring'):
            self.game.style_scoring.on_perfect_dodge()

        # Trigger wind shockwaves & cyan motion ghost afterimage
        self.particles.create_dash_trail(self.rect.topleft, self.direction, self.image)
        self.sound_manager.play_sound("sword")


    def handle_skill_casts_for_slot(self, slot_num: int) -> bool:
        """Casts the skill associated with hotbar slot_num (1-4). Returns True if cast succeeded."""
        if self.state in ["roll", "dead"]:
            return False

        skill_map = {1: SKILL_FIREBALL, 2: SKILL_ICE_SPIKE, 3: SKILL_HEALING, 4: SKILL_DASH}
        skill_name = skill_map.get(slot_num)
        if not skill_name:
            return False

        if self.skill_manager.cast(skill_name, self):
            self.execute_skill_effect(skill_name)
            if hasattr(self, "game") and hasattr(self.game, "event_bus"):
                self.game.event_bus.emit("skill_casted", skill_name=skill_name, player=self)
            return True
        return False

    def handle_skill_casts(self, input_handler: Any) -> None:
        """Maps quick skill casting keys (F1-F4) to skill effects."""
        if self.state in ["roll", "dead"]:
            return

        # Map active key triggers
        skill_name = None

        if input_handler.consume_action("skill_4"):  # F4: Dash
            skill_name = SKILL_DASH
        elif input_handler.consume_action("skill_3"): # F3: Healing
            skill_name = SKILL_HEALING
        elif input_handler.consume_action("skill_1"): # F1: Fireball
            skill_name = SKILL_FIREBALL
        elif input_handler.consume_action("skill_2"): # F2: Ice Spike
            skill_name = SKILL_ICE_SPIKE

        if not skill_name:
            return

        # Attempt to cast via manager
        if self.skill_manager.cast(skill_name, self):
            self.execute_skill_effect(skill_name)
            if hasattr(self, "game") and hasattr(self.game, "event_bus"):
                self.game.event_bus.emit("skill_casted", skill_name=skill_name, player=self)



    def execute_skill_effect(self, name: str) -> None:
        """Spawns spell projectiles or triggers visual/recovery buffs."""
        if name == SKILL_DASH:
            # Force a dodge roll in moving direction
            self.state = "roll"
            self.frame_index = 0.0
            self.action_timer = 0.3
            self.trigger_invincibility(350)

            # Spawn wind trail & cyan motion ghost afterimage
            self.particles.create_dash_trail(self.rect.topleft, self.direction, self.image)
            self.sound_manager.play_sound("magic")


        elif name == SKILL_HEALING:
            # Healing recovery
            heal_amt = 35 + int(self.magic * 0.5)
            self.hp = min(self.max_hp, self.hp + heal_amt)
            self.sound_manager.play_sound("heal")
            self.particles.create_heal_sparkles(self.hitbox.center)
            DamageNumber(self.rect.center, f"+{heal_amt}", (100, 240, 100), [self.game.ui_sprites], size=18)

        elif name == SKILL_FIREBALL:
            # Spawn projectile
            self.state = "attack"
            self.action_timer = 0.2
            self.sound_manager.play_sound("magic")
            # Launch fireball
            from rpg.combat import Projectile
            Projectile(
                pos=self.rect.center,
                direction=self.direction,
                speed=300.0,
                damage=15 + self.magic,
                is_magic=True,
                proj_type="fireball",
                groups=[self.game.visible_sprites, self.game.projectiles],
                attacker=self
            )

        elif name == SKILL_ICE_SPIKE:
            # Spawn ice projectile
            self.state = "attack"
            self.action_timer = 0.2
            self.sound_manager.play_sound("magic")
            # Launch spike
            from rpg.combat import Projectile
            Projectile(
                pos=self.rect.center,
                direction=self.direction,
                speed=340.0,
                damage=10 + int(self.magic * 0.8),
                is_magic=True,
                proj_type="ice_spike",
                groups=[self.game.visible_sprites, self.game.projectiles],
                attacker=self
            )

    def handle_movement_input(self, input_handler: Any) -> None:
        """Translates keyboard inputs into movement direction, running and blocking."""
        if self.state in ["attack", "roll", "dead"]:
            return

        # Continuous movement and key state checks (must run every frame!)
        input_handler.update_keyboard_states()

        # Check shield blocking
        if input_handler.is_blocking and self.equipment.slots.get(ITEM_SHIELD):
            if not self._was_blocking_last_frame:
                # First frame of block press: activate parry window
                self.parry_window_timer = 0.2  # 200ms parry window
            self._was_blocking_last_frame = True
            self.is_blocking = True
            self.state = "block"
            self.velocity.x = 0
            self.velocity.y = 0
            return
        else:
            self._was_blocking_last_frame = False
            self.is_blocking = False

        move_vec = input_handler.move_dir
        self.is_running = input_handler.is_running

        if move_vec.length_squared() > 0:
            self.state = "walk"
            # Update facing direction
            if abs(move_vec.x) > abs(move_vec.y):
                self.direction = DIR_RIGHT if move_vec.x > 0 else DIR_LEFT
            else:
                self.direction = DIR_DOWN if move_vec.y > 0 else DIR_UP

            # Speed parameters
            curr_speed = self.speed
            if self.is_running:
                # Check if player is currently engaged in combat
                in_combat = getattr(self.game, "enemies_in_combat", False) if self.game else False
                if not in_combat or self.stamina > 5:
                    curr_speed *= PLAYER_RUN_MULTIPLIER
                    if in_combat:
                        # Consume stamina slowly when running during active combat
                        self.stamina = max(0.0, self.stamina - 15.0 * self.game.dt)

            # Check Mire Tide speed multiplier (ignored if Waterstrider Elixir is active)
            if getattr(self, "waterstrider_timer", 0.0) <= 0:
                if hasattr(self, "game") and self.game and hasattr(self.game, "mire_manager"):
                    wm = getattr(self.game, "world_manager", None)
                    c_map = getattr(wm, "current_map_name", "") if wm else ""
                    curr_speed *= self.game.mire_manager.get_speed_multiplier(c_map, is_in_water=True)

            # Weather movement modifier (e.g. blizzard slows movement)
            if hasattr(self, "game") and self.game and hasattr(self.game, "weather"):
                curr_speed *= self.game.weather.get_combat_modifiers().get("speed_mult", 1.0)

            if self.slow_timer > 0:
                curr_speed *= self.slow_multiplier

            # Check current tile underfoot (Pillar #4 Epochs)
            current_tile = ""
            if hasattr(self, "game") and self.game and hasattr(self.game, "world_manager"):
                grid = getattr(self.game.world_manager, "current_map_grid", [])
                if grid and len(grid) > 0 and len(grid[0]) > 0:
                    tx = max(0, min(len(grid[0]) - 1, int(self.hitbox.centerx // TILE_SIZE)))
                    ty = max(0, min(len(grid) - 1, int(self.hitbox.centery // TILE_SIZE)))
                    current_tile = grid[ty][tx]

            # Glacial Ice Sliding Physics
            if current_tile == "ice":
                target_vel = move_vec * (curr_speed * 1.15)
                self.velocity = self.velocity * 0.90 + target_vel * 0.10
            else:
                self.velocity = move_vec * curr_speed
        else:
            # Check current tile underfoot when not pressing movement keys
            current_tile = ""
            if hasattr(self, "game") and self.game and hasattr(self.game, "world_manager"):
                grid = getattr(self.game.world_manager, "current_map_grid", [])
                if grid and len(grid) > 0 and len(grid[0]) > 0:
                    tx = max(0, min(len(grid[0]) - 1, int(self.hitbox.centerx // TILE_SIZE)))
                    ty = max(0, min(len(grid) - 1, int(self.hitbox.centery // TILE_SIZE)))
                    current_tile = grid[ty][tx]

            if current_tile == "ice" and self.velocity.length_squared() > 0.1:
                # Decelerate slowly on ice (friction glide)
                self.velocity *= 0.94
                if self.velocity.length_squared() < 0.1:
                    self.velocity.x = 0
                    self.velocity.y = 0
                    self.state = "idle"
            else:
                self.state = "idle"
                self.velocity.x = 0
                self.velocity.y = 0

    def is_ui_active(self) -> bool:
        """Helper checking if any UI panel, dialogue, or shop window is currently active."""
        if not self.game:
            return False
        from rpg.constants import STATE_DIALOGUE, STATE_SHOP, STATE_PAUSED, STATE_SETTINGS
        return bool(self.game.ui_manager.open_panels) or self.game.game_state in [STATE_DIALOGUE, STATE_SHOP, STATE_PAUSED, STATE_SETTINGS]

    def update(self, dt: float) -> None:
        """Ticks recovery pools, updates animation frames, and resolves collisions."""
        if self.state == "dead":
            self.velocity.x = 0
            self.velocity.y = 0
            self.knockback_duration = 0.0

        # Freeze all player movement and actions when UI window or dialogue is active (Harvest Moon-like freeze)
        if self.is_ui_active():
            self.velocity.x = 0
            self.velocity.y = 0
            self.is_running = False
            self.is_blocking = False
            if self.state not in ["attack", "roll", "dead"]:
                self.state = "idle"
        elif self.state != "dead":

            self.handle_movement_input(self.game.input_handler)
            self.handle_skill_casts(self.game.input_handler)

            # Melee Attack check
            if self.game.input_handler.consume_action("attack"):
                self.perform_attack()
            # Roll check
            elif self.game.input_handler.consume_action("roll"):
                self.perform_roll()

        # Emit continuous aerodynamic wind streams and motion ghosts while dashing
        if self.state == "roll":
            self.particles.create_wind_stream(self.rect.center, self.direction)
            if int(pygame.time.get_ticks() / 50) % 2 == 0:
                self.particles.create_ghost_afterimage(self.rect.topleft, self.image)

        # 1. Update timers
        if self.action_timer > 0:

            self.action_timer -= dt
            if self.action_timer <= 0:
                if self.state == "dead":
                    # Trigger Game Over state in core loop and record run in Mythos
                    if hasattr(self.game, "mythos_manager") and self.game.mythos_manager:
                        ws = getattr(self.game, "world_state", None)
                        day_c = getattr(ws, "day", 1) if ws else 1
                        self.game.mythos_manager.record_run(self.game, end_cause=f"Fallen in combat on Day {day_c}")
                    self.game.game_state = STATE_GAME_OVER
                else:
                    self.state = "idle"
                    self.velocity.x = 0
                    self.velocity.y = 0

        if self.roll_cooldown_timer > 0:
            self.roll_cooldown_timer -= dt

        if self.attack_cooldown_timer > 0:
            self.attack_cooldown_timer -= dt

        if self.potion_cooldown_timer > 0:
            self.potion_cooldown_timer -= dt

        if self.slow_timer > 0:
            self.slow_timer = max(0.0, self.slow_timer - dt)

        # Recall Channeling update
        if self.is_channeling_recall:
            if self.velocity.length_squared() > 0.1 or self.state in ["attack", "roll", "dead"]:
                self.is_channeling_recall = False
                self.recall_channel_timer = 0.0
                if hasattr(self, "game") and self.game and hasattr(self.game, "notification_manager"):
                    from rpg.notification import NotificationPriority
                    self.game.notification_manager.push_toast("Recall cancelled by movement/action.", NotificationPriority.LOW)
            else:
                self.recall_channel_timer -= dt
                if self.recall_channel_timer <= 0.0:
                    self.is_channeling_recall = False
                    if hasattr(self, "game") and self.game:
                        self.game.world_manager.load_map(MAP_VILLAGE, self, portal_spawn=False)
                        from rpg.notification import NotificationPriority
                        self.game.notification_manager.push_toast("✨ Recalled to Asterra Village!", NotificationPriority.HIGH, (0, 220, 255))
                        self.sound_manager.play_sound("levelup")

        if self.parry_window_timer > 0:
            self.parry_window_timer -= dt

        if self.perfect_dodge_window > 0:
            self.perfect_dodge_window -= dt

        if self.i_frames_timer > 0:

            self.i_frames_timer -= dt
            if self.i_frames_timer <= 0:
                self.is_invincible = False

        if self.combo_timer > 0:
            self.combo_timer -= dt
            if self.combo_timer <= 0:
                self.combo_count = 0

        # Magma Hazard Tile burn check (Pillar #4 Scorched Epoch)
        current_tile_hazard = ""
        if hasattr(self, "game") and self.game and hasattr(self.game, "world_manager"):
            grid = getattr(self.game.world_manager, "current_map_grid", [])
            if grid and len(grid) > 0 and len(grid[0]) > 0:
                tx = max(0, min(len(grid[0]) - 1, int(self.hitbox.centerx // TILE_SIZE)))
                ty = max(0, min(len(grid) - 1, int(self.hitbox.centery // TILE_SIZE)))
                current_tile_hazard = grid[ty][tx]

        if current_tile_hazard in ["magma", "magma_tile"]:
            from rpg.constants import ITEM_BOOTS
            boots = self.equipment.slots.get(ITEM_BOOTS) if hasattr(self, "equipment") else None
            boots_name = getattr(boots, "name", "").lower() if boots else ""
            has_heat_res = (
                "fire" in boots_name or "lava" in boots_name or "magma" in boots_name or
                getattr(self, "waterstrider_timer", 0.0) > 0 or
                getattr(self, "cleansing_draught_timer", 0.0) > 0
            )
            if not has_heat_res and self.state != "dead":
                self.magma_burn_timer = getattr(self, "magma_burn_timer", 0.0) + dt
                if self.magma_burn_timer >= 0.5:
                    self.magma_burn_timer = 0.0
                    burn_dmg = 2
                    self.hp = max(1, self.hp - burn_dmg)
                    self.out_of_combat_timer = 0.0
                    from rpg.combat import DamageNumber
                    if hasattr(self.game, "ui_sprites"):
                        DamageNumber(self.rect.center, f"-{burn_dmg}", (255, 100, 30), [self.game.ui_sprites], size=13)

        # Decrement active alchemical elixir timers
        if self.waterstrider_timer > 0:
            self.waterstrider_timer = max(0.0, self.waterstrider_timer - dt)
        if self.cleansing_draught_timer > 0:
            self.cleansing_draught_timer = max(0.0, self.cleansing_draught_timer - dt)
        if self.leyline_surge_timer > 0:
            self.leyline_surge_timer = max(0.0, self.leyline_surge_timer - dt)

        # Tick elemental status effects (DOT damage + expiry)
        expired_statuses = []
        for elem, remaining in self.elemental_statuses.items():
            self.elemental_statuses[elem] = remaining - dt
            if self.elemental_statuses[elem] <= 0:
                expired_statuses.append(elem)
        for elem in expired_statuses:
            del self.elemental_statuses[elem]

        # Apply DOT damage from fire/poison (every 0.5s tick)
        from rpg.constants import ELEMENT_FIRE, ELEMENT_POISON
        if ELEMENT_FIRE in self.elemental_statuses or ELEMENT_POISON in self.elemental_statuses:
            self.dot_tick_timer -= dt
            if self.dot_tick_timer <= 0:
                self.dot_tick_timer = 0.5
                if ELEMENT_FIRE in self.elemental_statuses and self.hp > 0:
                    fire_dot = 3
                    self.hp = max(1, self.hp - fire_dot)  # Fire DOT won't kill
                    from rpg.combat import DamageNumber
                    DamageNumber(self.rect.center, f"-{fire_dot}", (255, 100, 30), [self.game.ui_sprites], size=12)
                if ELEMENT_POISON in self.elemental_statuses and self.hp > 0:
                    if getattr(self, "cleansing_draught_timer", 0.0) <= 0:
                        poison_dot = 2
                        self.hp = max(1, self.hp - poison_dot)
                        from rpg.combat import DamageNumber
                        DamageNumber(self.rect.center, f"-{poison_dot}", (140, 255, 60), [self.game.ui_sprites], size=12)
                    else:
                        del self.elemental_statuses[ELEMENT_POISON]

        # Update skill timers
        self.skill_manager.update(dt)

        # 2. Continuous Pool recovery (when not rolling/running)
        if self.state != "roll" and not (self.is_running and self.velocity.length_squared() > 0):
            # Regenerate stamina
            self.stamina = min(self.max_stamina, self.stamina + self.stamina_regen_rate * dt)

        # Always regenerate mana slowly (+ safe zone Arcane Sanctuary bonus & Leyline Surge Tonic)
        extra_mana_regen = 0.0
        if hasattr(self, "game") and self.game and hasattr(self.game, "living_world") and hasattr(self.game.living_world, "settlement"):
            current_map = getattr(self.game.world_manager, "current_map_name", "") if hasattr(self.game, "world_manager") else ""
            extra_mana_regen = self.game.living_world.settlement.get_safe_zone_mana_regen(current_map)

        base_mana_rate = (self.mana_regen_rate + extra_mana_regen)
        if getattr(self, "leyline_surge_timer", 0.0) > 0:
            base_mana_rate *= 3.0
        self.mana = min(self.max_mana, self.mana + base_mana_rate * dt)

        # 2b. Out-of-Combat HP Regeneration Mechanics
        in_active_combat = False
        if hasattr(self, "game") and self.game and hasattr(self.game, "enemies"):
            for e in self.game.enemies:
                if e.hp > 0 and getattr(e, "state", "") in ["chase", "attack"]:
                    dist_sq = (e.pos - self.pos).length_squared()
                    if dist_sq < 280 * 280:  # Within active combat radius
                        in_active_combat = True
                        break

        if in_active_combat:
            self.out_of_combat_timer = 0.0
            # Tick style scoring during active combat
            if hasattr(self, 'game') and hasattr(self.game, 'style_scoring'):
                self.game.style_scoring.update(dt)
        else:
            self.out_of_combat_timer += dt
            # Reset style scoring when combat ends (after 3s of peace)
            if self.out_of_combat_timer >= 3.0 and hasattr(self, 'game') and hasattr(self.game, 'style_scoring'):
                if self.game.style_scoring.kills > 0 or self.game.style_scoring.combo_hits > 0:
                    self.game.style_scoring.reset()

        # Apply HP and Mana regen after 4.0 seconds of peace (Out of Combat)
        if self.out_of_combat_timer >= 4.0 and self.state != "dead":
            from rpg.balance import DIFFICULTY_PROFILES
            diff_key = str(getattr(self.game, "difficulty_profile", "normal")).lower()
            diff_prof = DIFFICULTY_PROFILES.get(diff_key, DIFFICULTY_PROFILES["normal"])
            regen_mult = getattr(diff_prof, "hp_regen_mult", 1.0)

            # Base Out-of-Combat HP Regen Rate: 2.0% of Max HP per second (min 1.5 HP/sec)
            base_regen_rate = max(1.5, self.max_hp * 0.02)
            if hasattr(self, "game") and self.game and hasattr(self.game, "pact_manager") and self.game.pact_manager:
                hp_bonus, mana_bonus = self.game.pact_manager.get_peace_regen_bonus()
                base_regen_rate += hp_bonus
                if mana_bonus > 0 and self.mana < self.max_mana:
                    self.mana = min(self.max_mana, self.mana + mana_bonus * dt)

            effective_regen_rate = base_regen_rate * regen_mult

            if self.hp < self.max_hp:
                self.hp_regen_accumulator += effective_regen_rate * dt
                if self.hp_regen_accumulator >= 1.0:
                    heal_amount = int(self.hp_regen_accumulator)
                    self.hp = min(self.max_hp, self.hp + heal_amount)
                    self.hp_regen_accumulator -= heal_amount

            # Continuous visual feedback: emit rising green sparkles every 0.4s during OOC regen
            self.regen_sparkle_timer += dt
            if self.regen_sparkle_timer >= 0.4:
                self.regen_sparkle_timer = 0.0
                if hasattr(self, "particles") and self.particles:
                    from rpg.particles import Particle
                    for _ in range(3):
                        self.particles.add_particle(Particle(
                            pos=pygame.math.Vector2(
                                self.hitbox.centerx + random.uniform(-14, 14),
                                self.hitbox.centery + random.uniform(-4, 12)
                            ),
                            velocity=pygame.math.Vector2(random.uniform(-10, 10), random.uniform(-45, -20)),
                            color=random.choice([(60, 235, 120), (100, 245, 160), (40, 210, 230)]),
                            size=random.uniform(2.5, 4.5),
                            lifetime=random.uniform(0.5, 0.8),
                            drag=0.94
                        ))
        else:
            self.regen_sparkle_timer = 0.0



        # 3. Apply Knockback impulse if present
        if self.knockback_duration > 0:
            self.knockback_duration -= dt
            self.velocity = self.knockback_vector
            if self.knockback_duration <= 0:
                self.knockback_vector = pygame.math.Vector2(0, 0)

        # 4. Process movement and collisions
        if self.velocity.length_squared() > 0 or self.knockback_duration > 0:
            solid_rects = CollisionSystem.get_nearby_solids(self.hitbox, self.game.world_manager.current_map_grid, TILE_SIZE)
            # Include chest hitboxes in solid collisions
            if hasattr(self.game, "chests"):
                solid_rects.extend([c.hitbox for c in self.game.chests if hasattr(c, "hitbox")])


            # Move & resolve horizontal
            if self.state == "roll" and self.knockback_duration <= 0:
                # Rolling speed boost
                roll_vec = pygame.math.Vector2(0, 0)
                if self.direction == DIR_LEFT: roll_vec.x = -1
                elif self.direction == DIR_RIGHT: roll_vec.x = 1
                elif self.direction == DIR_UP: roll_vec.y = -1
                elif self.direction == DIR_DOWN: roll_vec.y = 1
                self.velocity = roll_vec * PLAYER_ROLL_SPEED

            self.pos.x += self.velocity.x * 60.0 * dt
            self.hitbox.centerx = int(self.pos.x)
            CollisionSystem.resolve_movement(self, solid_rects, 'x')

            # Move & resolve vertical
            self.pos.y += self.velocity.y * 60.0 * dt
            self.hitbox.centery = int(self.pos.y)
            CollisionSystem.resolve_movement(self, solid_rects, 'y')

            # Re-sync standard drawing rect with hitbox center
            self.rect.center = self.hitbox.center

            # Spawn footstep particle puffs
            if self.state == "walk" and int(self.frame_index) % 2 == 0:
                self.particles.create_dust_puff(self.rect.midbottom)

        # 5. Tick frames and render procedural graphics
        self.animate(dt)

    def animate(self, dt: float) -> None:
        """Increments frame indexes and selects corresponding procedural Surfaces."""
        # Detect state shifts to reset animation frames
        current_anim_key = self.state
        if self.prev_state != current_anim_key or self.prev_direction != self.direction:
            self.frame_index = 0.0
            self.prev_state = current_anim_key
            self.prev_direction = self.direction

        frames = entity_assets["player"][current_anim_key][self.direction]

        # Dynamic animation play speed
        anim_speed = 8.0
        if self.state == "walk":
            anim_speed = 12.0 if self.is_running else 8.0
        elif self.state == "attack":
            anim_speed = 16.0
        elif self.state == "roll":
            anim_speed = 12.0

        self.frame_index += anim_speed * dt
        self.image = frames[int(self.frame_index) % len(frames)]

        # Apply procedural Soul Pact physical mutation overlay
        if hasattr(self, "game") and self.game and hasattr(self.game, "pact_manager") and self.game.pact_manager:
            active_pact = self.game.pact_manager.state.active_pact_id
            if active_pact:
                p_tier = self.game.pact_manager.state.pact_tier
                from rpg.animation import apply_pact_mutation_overlay
                self.image = apply_pact_mutation_overlay(
                    self.image, active_pact, self.direction, int(self.frame_index), pact_tier=p_tier
                )

        # Flash player red briefly if hurt and invincible
        if self.is_invincible and self.state != "roll":
            # Toggle alpha flicker
            if int(pygame.time.get_ticks() / 50) % 2 == 0:
                temp_image = self.image.copy()
                # Apply translucent red overlay
                temp_image.fill((255, 100, 100, 120), special_flags=pygame.BLEND_RGBA_MULT)
                self.image = temp_image
