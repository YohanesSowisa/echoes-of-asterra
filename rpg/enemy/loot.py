"""
Echoes of Asterra - Enemy Loot
Ground loot sprites dropped by defeated enemies.
"""
"""
Echoes of Asterra - Enemy Classes
Defines the base enemy class, specific enemy archetypes, and dropped loot items.
"""
import math
import random
import pygame
from typing import Tuple, List
from rpg.sprite import BaseSprite
from rpg.constants import COLOR_RED
from rpg.items import Item
from rpg.combat import DamageNumber


class DroppedItem(BaseSprite):
    """
    An item floating on the ground. Magnetizes towards the player
    when they get close and adds itself to the inventory on contact.
    """
    def __init__(self, pos: Tuple[float, float], item: Item, groups: List[pygame.sprite.Group], despawn_time: float = 300.0) -> None:
        super().__init__(pos, groups, layer=0)
        self.item = item
        self.game = None  # Bound on spawning
        self.despawn_timer = despawn_time
        self.persistent_entry = None  # Dict entry in WorldManager.persistent_dropped_items (death loot)
        self.persistent_owner = None  # WorldManager owning the registry

        # Procedural icon representation
        self.base_image = pygame.transform.scale(item.icon, (24, 24))
        self.image = self.base_image.copy()
        self.rect = self.image.get_rect(center=pos)
        self.hitbox = self.rect.copy()

        self.bounce_timer = random.uniform(0.0, 6.28)
        self.pickup_radius = 90.0
        self.magnet_speed = 220.0

    def _release_persistent_entry(self) -> None:
        """Removes this drop from the world's persistent registry once it is gone."""
        if self.persistent_entry is not None and self.persistent_owner is not None:
            registry = getattr(self.persistent_owner, "persistent_dropped_items", {})
            for entries in registry.values():
                if self.persistent_entry in entries:
                    entries.remove(self.persistent_entry)
                    break
        self.persistent_entry = None
        self.persistent_owner = None

    def update(self, dt: float) -> None:
        """Applies hover bounce, despawn timer, and pulls towards player if nearby."""
        if self.despawn_timer > 0:
            self.despawn_timer -= dt
            if self.persistent_entry is not None:
                self.persistent_entry["despawn_timer"] = max(0.0, self.despawn_timer)
            if self.despawn_timer <= 0:
                self._release_persistent_entry()
                self.kill()
                return

        if not self.game:
            return

        # Float bounce
        self.bounce_timer += 4 * dt
        y_offset = math.sin(self.bounce_timer) * 3

        # Despawn warning blink when < 30 seconds remain
        if self.despawn_timer < 30.0:
            if int(self.despawn_timer * 8) % 2 == 0:
                self.image.set_alpha(80)
            else:
                self.image.set_alpha(255)
        else:
            self.image.set_alpha(255)

        # Magnetize to player check
        player = self.game.player
        to_player = player.pos - self.pos
        dist = to_player.length()


        if dist < self.pickup_radius:
            # Pull towards player (guard against a zero-length vector)
            if dist > 0.001:
                dir_vec = to_player.normalize()
                self.pos += dir_vec * self.magnet_speed * dt
            else:
                dir_vec = pygame.math.Vector2(1, 0)
            self.rect.center = (int(self.pos.x), int(self.pos.y) + int(y_offset))
            self.hitbox.center = self.rect.center

            # Collide to pick up (or within instant suction proximity 28px)
            if self.hitbox.colliderect(player.hitbox) or dist < 28.0:
                if player.inventory.add_item(self.item):
                    # Play sound
                    player.sound_manager.play_sound("heal")
                    # Float notify
                    DamageNumber(player.rect.center, f"+ {self.item.name} x{self.item.quantity}", (60, 200, 80), [self.game.ui_sprites], size=16)
                    # Trigger inventory quest check
                    self.game.quest_manager.handle_inventory_change(player.inventory)
                    self._release_persistent_entry()
                    self.kill()
                else:
                    # Inventory full
                    DamageNumber(player.rect.center, "Inventory Full!", COLOR_RED, [self.game.ui_sprites], size=16)
                    # Push back a bit
                    self.pos -= dir_vec * 20
        else:
            # Keep resting position
            self.rect.center = (int(self.pos.x), int(self.pos.y) + int(y_offset))
