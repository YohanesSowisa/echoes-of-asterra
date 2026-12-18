"""
Echoes of Asterra - Combat System
Manages hit registration, damage calculations, knockback vectors, and floating text popups.
"""
import random
import pygame
from typing import Tuple, Any, List
from rpg.sprite import BaseSprite
from rpg.constants import COLOR_WHITE, COLOR_YELLOW, COLOR_RED, COLOR_CYAN

_DAMAGE_FONT_CACHE: dict = {}

def get_damage_font(size: int) -> pygame.font.Font:
    """Returns cached pygame.font.Font instance to prevent disk I/O and object allocations per hit."""
    if size not in _DAMAGE_FONT_CACHE:
        try:
            _DAMAGE_FONT_CACHE[size] = pygame.font.Font("assets/fonts/game_font.ttf", size)
        except Exception as e:
            import logging
            logging.getLogger("Combat").warning("TTF font missing/failed, using SysFont fallback: %s", e)
            _DAMAGE_FONT_CACHE[size] = pygame.font.SysFont("Arial", size, bold=True)
    return _DAMAGE_FONT_CACHE[size]

class DamageNumber(BaseSprite):
    """
    Floating damage number text. Rises slightly and fades out.
    """
    def __init__(self, pos: Tuple[float, float], text: str, color: Tuple[int, int, int], groups: List[pygame.sprite.Group], size: int = 20) -> None:
        super().__init__(pos, groups, layer=3)  # High layer to draw above characters
        self.text = text
        self.color = color
        self.font = get_damage_font(size)
        self.alpha = 255
        self.lifetime = 0.6  # seconds
        self.timer = self.lifetime
        self.velocity = pygame.math.Vector2(random.uniform(-30, 30), -80)  # Float up and slightly random horizontal
        self.clean_image = pygame.Surface((10, 10), pygame.SRCALPHA)
        self._alpha_bucket = -1
        
        self.render_image()

    def render_image(self) -> None:
        """Renders the text with transparent background."""
        text_surf = self.font.render(self.text, True, self.color)
        # Add shadow
        shadow_surf = self.font.render(self.text, True, (0, 0, 0))
        
        self.clean_image = pygame.Surface((text_surf.get_width() + 4, text_surf.get_height() + 4), pygame.SRCALPHA)
        self.clean_image.blit(shadow_surf, (2, 2))
        self.clean_image.blit(text_surf, (1, 1))
        
        self.image = self.clean_image.copy()
        self.rect = self.image.get_rect(center=self.pos)

    def update(self, dt: float) -> None:
        """Updates position, fades alpha, and kills sprite when lifetime ends."""
        self.timer -= dt
        if self.timer <= 0:
            self.kill()
            return
            
        # Float upwards
        self.pos += self.velocity * dt
        self.rect.center = (int(self.pos.x), int(self.pos.y))
        
        # Fade out (re-render only when the quantized alpha bucket changes)
        self.alpha = max(0, min(255, int((self.timer / self.lifetime) * 255)))
        bucket = self.alpha // 16
        if bucket != self._alpha_bucket:
            self._alpha_bucket = bucket
            temp_image = self.clean_image.copy()
            temp_image.fill((255, 255, 255, self.alpha), special_flags=pygame.BLEND_RGBA_MULT)
            self.image = temp_image

class CombatSystem:
    """
    Coordinates combat collisions and damage resolutions.
    """
    @staticmethod
    def calculate_damage(attacker: Any, defender: Any, is_magic: bool = False, armor_pierce: float = 0.0, damage_multiplier: float = 1.0, weather_mods: dict = None) -> Tuple[int, bool]:
        """
        Calculates damage based on attacker's ATK/Magic and defender's Defense.
        Applies armor piercing, damage multipliers, and weather-based elemental scaling.
        Returns: (damage_amount, is_critical)
        """
        is_crit = False
        
        if is_magic:
            # Magic damage ignores 60% of physical defense
            base_dmg = attacker.magic * 2
            defense_reduc = defender.defense * 0.4
        else:
            base_dmg = attacker.atk
            defense_reduc = defender.defense * max(0.0, 1.0 - armor_pierce)
            
        base_dmg = int(base_dmg * damage_multiplier)

        # Apply weather-based elemental damage modifiers
        weapon_element = getattr(attacker, '_current_attack_element', None)
        if not weapon_element:
            # Check equipped weapon element
            if hasattr(attacker, 'equipment'):
                eq_weapon = attacker.equipment.slots.get('weapon')
                if eq_weapon:
                    weapon_element = getattr(eq_weapon, 'element', 'none')

        if weapon_element and weapon_element != 'none' and weather_mods:
            elem_key = f"{weapon_element}_mult"
            elem_mult = weather_mods.get(elem_key, 1.0)
            base_dmg = int(base_dmg * elem_mult)

        # Critical Hit check
        crit_chance = getattr(attacker, "crit_chance", 5)
        if random.randint(1, 100) <= crit_chance:
            is_crit = True
            base_dmg = int(base_dmg * 1.5)
            
        # Compute final damage (minimum 1)
        final_dmg = max(1, int(base_dmg - defense_reduc))
        
        # Add slight variance (+/- 15%)
        variance = random.uniform(0.85, 1.15)
        final_dmg = max(1, int(final_dmg * variance))
        
        return final_dmg, is_crit

    @staticmethod
    def execute_hit(
        attacker: Any,
        defender: Any,
        ui_group: List[pygame.sprite.Group],
        is_magic: bool = False,
        speed_modifier: float = 1.0,
        armor_pierce: float = 0.0,
        damage_multiplier: float = 1.0,
        stun_duration: float = 0.0
    ) -> bool:
        """
        Executes a hit from attacker to defender.
        Applies damage, knockback, armor piercing, stuns, triggers screen shake, flash effects, particles, and floating text.
        Returns True if hit was successfully registered, False if defender was invincible.
        """
        # If defender is in i-frames, hit fails
        if getattr(defender, "is_invincible", False):
            return False

        # --- TIMED PARRY CHECK (Player only) ---
        if getattr(defender, "parry_window_timer", 0.0) > 0 and getattr(defender, "is_blocking", False):
            # Perfect parry: 100% damage negated, stagger attacker
            DamageNumber(defender.rect.center, "PARRY!", COLOR_CYAN, ui_group, size=20)
            defender.trigger_invincibility(400)
            defender.sound_manager.play_sound("click")
            # Stagger the attacker
            if hasattr(attacker, "take_poise_damage"):
                attacker.take_poise_damage(attacker.max_poise)  # Instantly break poise
            elif hasattr(attacker, "apply_slow_effect"):
                attacker.apply_slow_effect(1.0)
            # Camera impact feedback
            if hasattr(defender, "game"):
                defender.game.camera.trigger_shake(6.0, 120)
                defender.game.trigger_hit_stop(0.12)
            if hasattr(defender, "particles"):
                defender.particles.create_block_sparks(defender.rect.center)
            # Wire style scoring: parry event
            if hasattr(defender, 'game') and hasattr(defender.game, 'style_scoring'):
                defender.game.style_scoring.on_parry()
            return True

        # Calculate damage with weather modifiers
        weather_mods = None
        if hasattr(attacker, 'game') and hasattr(attacker.game, 'weather'):
            weather_mods = attacker.game.weather.get_combat_modifiers()

        dmg, is_crit = CombatSystem.calculate_damage(attacker, defender, is_magic, armor_pierce, damage_multiplier, weather_mods)

        # --- ENEMY GUARD STATE: Damage reduction for DEFENSIVE_PARRY enemies ---
        if getattr(defender, 'guard_state', False) and not getattr(defender, 'is_blocking', False):
            dmg = max(1, int(dmg * 0.40))  # Guard reduces damage by 60%
            DamageNumber(defender.rect.center, "BLOCKED!", (200, 200, 255), ui_group, size=16)
            if hasattr(defender, 'game') and hasattr(defender.game, 'particles'):
                defender.game.particles.create_block_sparks(defender.rect.center)
            if hasattr(attacker, 'game'):
                attacker.game.camera.trigger_shake(2.0, 80)
        
        # Apply Shield Skill absorption (if active)
        if hasattr(defender, "has_shield_active") and defender.has_shield_active:
            defender.has_shield_active = False  # Pop shield
            # Spawn block floating text
            DamageNumber(defender.rect.center, "SHIELD BLOCK", COLOR_CYAN, ui_group, size=16)
            defender.trigger_invincibility(300) # Short I-frames
            # Play shield hit sound
            defender.sound_manager.play_sound("click")
            return True

        # Apply blocking damage reduction (if defender is active player blocking)
        if getattr(defender, "is_blocking", False):
            # Block reduces damage by 75%
            dmg = max(1, int(dmg * 0.25))
            # Spawn block floating text
            DamageNumber(defender.rect.center, "BLOCKED", COLOR_CYAN, ui_group, size=16)
            # Add sparks particles
            defender.particles.create_block_sparks(defender.rect.center)
            # Trigger short I-frames
            defender.trigger_invincibility(200)
            # Wire style scoring: block counts as parry
            if hasattr(defender, 'game') and hasattr(defender.game, 'style_scoring'):
                defender.game.style_scoring.on_parry()
            # Apply light knockback
            knockback_strength = 3.0
            sound_name = "click"
        else:
            # Standard unblocked hit
            sound_name = "hit"
            knockback_strength = 6.0 * speed_modifier

        # Apply stagger damage bonus (1.75x when target is staggered)
        if getattr(defender, "is_staggered", False):
            dmg = int(dmg * 1.75)

        # Apply Hero Slayer trait multiplier if attacker is a Nemesis targeting player
        if hasattr(attacker, "traits") and "Hero Slayer" in getattr(attacker, "traits", []) and hasattr(defender, "out_of_combat_timer"):
            dmg = int(dmg * 1.30)

        # Deduct Health
        was_alive = getattr(defender, "hp", 1) > 0
        defender.take_damage(dmg)

        # Wire Nemesis event if player was slain by enemy
        if was_alive and (getattr(defender, "hp", 1) <= 0 or getattr(defender, "state", "") == "dead"):
            if hasattr(defender, "out_of_combat_timer") and hasattr(defender, "game") and hasattr(defender.game, "event_bus"):
                current_map = getattr(defender.game.world_manager, "current_map_name", "forest") if hasattr(defender.game, "world_manager") else "forest"
                defender.game.event_bus.emit(
                    "player_killed_by_enemy",
                    enemy=attacker,
                    enemy_name=getattr(attacker, "name", "Enemy"),
                    enemy_key=getattr(attacker, "enemy_key", "bandit"),
                    map_name=current_map
                )
                defender.game.event_bus.emit("player_died", player=defender, map_name=current_map)

        # Wire style scoring: player hit taken
        if hasattr(defender, 'game') and hasattr(defender.game, 'style_scoring'):
            # Only track if defender is the player (has out_of_combat_timer)
            if hasattr(defender, 'out_of_combat_timer'):
                defender.game.style_scoring.on_hit_taken(dmg)

        # Apply Poise Damage (weapon-class based)
        if hasattr(defender, "take_poise_damage") and hasattr(attacker, "equipment"):
            from rpg.constants import ITEM_WEAPON
            eq_weapon = attacker.equipment.slots.get(ITEM_WEAPON)
            weapon_class = getattr(eq_weapon, "weapon_class", "sword") if eq_weapon else "sword"
            poise_dmg_map = {"hammer": 30.0, "axe": 20.0, "sword": 12.0, "spear": 10.0, "dagger": 6.0}
            poise_dmg = poise_dmg_map.get(weapon_class, 12.0)
            if is_crit:
                poise_dmg *= 1.5
            defender.take_poise_damage(poise_dmg)
        
        # Apply Directional Knockback Pushback Vector
        if hasattr(attacker, "pos") and hasattr(defender, "pos"):
            knk_dir = defender.pos - attacker.pos
            if knk_dir.length_squared() > 0:
                knk_dir = knk_dir.normalize()
                defender.knockback_vector = knk_dir * knockback_strength * 3.5
                defender.knockback_duration = 0.25

        # Trigger Dynamic Camera Screen-Shake on Critical Hits or Finishers
        if (is_crit or damage_multiplier > 1.2) and hasattr(attacker, "game") and hasattr(attacker.game, "camera"):
            attacker.game.camera.trigger_shake(4.5, 120)
        
        # Play combat sound
        attacker.sound_manager.play_sound(sound_name)
        
        # Spawn Damage text popup
        dmg_str = str(dmg)
        txt_color = COLOR_YELLOW if is_crit else (COLOR_RED if attacker == player_attacker(attacker) else COLOR_WHITE)
        DamageNumber(defender.rect.center, dmg_str, txt_color, ui_group, size=24 if is_crit else 20)

        # Trigger knockback vector
        if knockback_strength > 0:
            diff_vec = pygame.math.Vector2(defender.rect.center) - pygame.math.Vector2(attacker.rect.center)
            if diff_vec.length_squared() > 0:
                defender.knockback_vector = diff_vec.normalize() * knockback_strength
                defender.knockback_duration = 0.15 # seconds
                
        # Trigger hit-stop effect — enhanced for finisher hits (damage_multiplier > 1.2)
        if hasattr(attacker, "game"):
            if damage_multiplier > 1.2:
                attacker.game.trigger_hit_stop(0.18)  # Enhanced finisher hit-stop
            else:
                attacker.game.trigger_hit_stop(0.08)  # Normal hit-stop
            
        if is_crit and hasattr(attacker, "game"):
            attacker.game.camera.trigger_shake(8.0, 150) # Big screen shake
        elif hasattr(attacker, "game"):
            attacker.game.camera.trigger_shake(3.0, 100) # Minor shake

        # Spawn blood / strike particles
        if hasattr(defender, "particles"):
            defender.particles.create_hit_blood(defender.rect.center, -defender.knockback_vector if hasattr(defender, "knockback_vector") else None)
        elif hasattr(attacker, "game") and hasattr(attacker.game, "particles"):
            attacker.game.particles.create_hit_blood(defender.rect.center, None)

        # Trigger defender hurt state/I-frames
        defender.trigger_invincibility(500) # 0.5 seconds default
        if hasattr(defender, "state") and getattr(defender, "hp", 1) > 0:
            defender.state = "hurt"

        # Apply weapon elemental status effect to defender (bridges weapon elements into status system)
        if hasattr(defender, 'apply_elemental_status') and hasattr(attacker, 'equipment'):
            from rpg.constants import ITEM_WEAPON, ELEMENT_NONE
            eq_weapon = attacker.equipment.slots.get(ITEM_WEAPON)
            if eq_weapon:
                weapon_elem = getattr(eq_weapon, 'element', ELEMENT_NONE)
                if weapon_elem and weapon_elem != ELEMENT_NONE:
                    base_duration = 3.0
                    # Apply weather ice duration bonus
                    if weapon_elem == 'ice' and weather_mods:
                        base_duration += weather_mods.get('ice_duration_bonus', 0.0)
                    defender.apply_elemental_status(weapon_elem, base_duration, attacker)

                    # Weather-boost floating text notification
                    if weather_mods:
                        elem_key = f"{weapon_elem}_mult"
                        elem_mult = weather_mods.get(elem_key, 1.0)
                        if elem_mult > 1.0:
                            weather_labels = {'rain': '🌧 RAIN', 'snow': '❄ SNOW', 'fog': '🌫 FOG'}
                            w_name = ''
                            if hasattr(attacker, 'game') and hasattr(attacker.game, 'weather'):
                                w_name = weather_labels.get(attacker.game.weather.state, '')
                            if w_name:
                                boost_pct = int((elem_mult - 1.0) * 100)
                                DamageNumber(
                                    (defender.rect.centerx, defender.rect.top - 10),
                                    f"{w_name} +{boost_pct}%",
                                    (100, 220, 255), ui_group, size=14
                                )

        return True

def player_attacker(attacker: Any) -> Any:
    """Helper to detect if attacker is the Player class to determine text colors."""
    if hasattr(attacker, "__class__") and attacker.__class__.__name__ == "Player":
        return attacker
    return None

class Projectile(BaseSprite):
    """
    Ranged magic or physical projectiles that travel in a straight line,
    triggering damage and visual impact particles upon impact with walls or entities.
    """
    def __init__(self, pos: Tuple[float, float], direction: str, speed: float, damage: int, is_magic: bool, proj_type: str, groups: List[pygame.sprite.Group], attacker: Any) -> None:
        super().__init__(pos, groups, layer=2)
        self.direction = direction
        self.speed = speed
        self.damage = damage
        self.is_magic = is_magic
        self.proj_type = proj_type
        self.attacker = attacker
        self.game = attacker.game
        
        # Select and rotate frame assets based on direction
        from rpg.animation import projectile_assets
        self.frames = projectile_assets.get(proj_type, [])
        self.frame_index = 0.0
        
        # Calculate velocity
        self.velocity = pygame.math.Vector2(0, 0)
        if direction == "up": self.velocity.y = -1
        elif direction == "down": self.velocity.y = 1
        elif direction == "left": self.velocity.x = -1
        elif direction == "right": self.velocity.x = 1
        
        if self.velocity.length_squared() > 0:
            self.velocity = self.velocity.normalize() * speed
        else:
            self.velocity = pygame.math.Vector2(speed, 0) # Fallback right
            
        # Build initial image and rotated cache
        self.image = self.frames[0] if self.frames else pygame.Surface((16, 16))
        self._rotate_image()
        
        # Combat hitbox
        self.hitbox = self.image.get_rect(center=pos)
        self.rect = self.hitbox.copy()

    def _rotate_image(self) -> None:
        """Rotates the frame image to face the moving direction."""
        base_img = self.frames[int(self.frame_index) % len(self.frames)] if self.frames else self.image
        
        # Direction degrees offset
        deg = 0
        if self.direction == "up": deg = 90
        elif self.direction == "left": deg = 180
        elif self.direction == "down": deg = 270
        
        if deg != 0:
            self.image = pygame.transform.rotate(base_img, deg)
        else:
            self.image = base_img

    def update(self, dt: float) -> None:
        """Moves projectile, updates trail particles, and resolves collisions."""
        # 1. Update position
        self.pos += self.velocity * dt
        self.hitbox.center = (int(self.pos.x), int(self.pos.y))
        self.rect.center = self.hitbox.center
        
        # 2. Spawn trail particles
        if self.proj_type == "fireball":
            self.game.particles.create_sparkle(self.hitbox.center, (240, 80, 20))
        elif self.proj_type == "ice_spike":
            self.game.particles.create_sparkle(self.hitbox.center, (60, 210, 240))
        else:
            self.game.particles.create_sparkle(self.hitbox.center, (150, 60, 220))

        # 3. Check tile collision
        from rpg.collision import CollisionSystem
        solid_rects = CollisionSystem.get_nearby_solids(self.hitbox, self.game.world_manager.current_map_grid, 48)
        if CollisionSystem.check_tile_collision(self.hitbox, solid_rects):
            # Destroy and play collision particle puff
            self.game.particles.create_block_sparks(self.hitbox.center)
            self.kill()
            return
            
        # 4. Check entity collision
        # Detect if attacker is player
        is_player_attacker = (self.attacker == self.game.player)
        
        if is_player_attacker:
            # Check hits on enemies
            for enemy in list(self.game.enemies):
                if enemy.hp > 0 and self.hitbox.colliderect(enemy.hitbox):
                    # Execute hit
                    if CombatSystem.execute_hit(self.attacker, enemy, [self.game.ui_sprites], is_magic=self.is_magic):
                        # Apply slow effect if ice spike
                        if self.proj_type == "ice_spike" and hasattr(enemy, "apply_slow_effect"):
                            enemy.apply_slow_effect(2.5)  # 2.5s slow
                        self.kill()
                        return
        else:
            # Check hits on player
            player = self.game.player
            if player.hp > 0 and self.hitbox.colliderect(player.hitbox):
                if CombatSystem.execute_hit(self.attacker, player, [self.game.ui_sprites], is_magic=self.is_magic):
                    self.kill()
                    return

        # 5. Rotate animation
        if self.frames:
            self.frame_index += 10 * dt
            self._rotate_image()

