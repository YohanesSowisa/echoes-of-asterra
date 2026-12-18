"""
Echoes of Asterra - World Props
Chests and static settlement decoration sprites.
"""
import pygame
from typing import List, Any, Tuple
from rpg.settings import TILE_SIZE

from rpg.sprite import BaseSprite


class ChestSprite(BaseSprite):
    """
    Interactable chest representation containing item loot stacks.
    Supports Y-sorting depth and solid physical ground collisions.
    """
    def __init__(self, pos: Tuple[int, int], loot: List[Tuple[str, int]], is_open: bool, groups: List[pygame.sprite.Group], contested_by: str = None) -> None:
        super().__init__((float(pos[0] + TILE_SIZE / 2), float(pos[1] + TILE_SIZE / 2)), groups, layer=1)
        self.grid_pos = pos
        self.loot = loot
        self.is_open = is_open
        self.contested_by = contested_by


        # Load procedural frame textures
        from rpg.animation import tile_assets
        self.tile_assets = tile_assets
        self._update_image()

        self.rect = self.image.get_rect(topleft=(pos[0], pos[1]))
        # Hitbox represents physical ground base (bottom 20px of 32x32 chest)
        self.hitbox = pygame.Rect(pos[0], pos[1] + 12, TILE_SIZE, 20)


    def _update_image(self) -> None:
        """Sets texture sheet frame based on open state."""
        key = "chest_open" if self.is_open else "chest_closed"
        self.image = self.tile_assets.get(key, pygame.Surface((TILE_SIZE, TILE_SIZE)))

    def open_chest(self, player: Any) -> bool:
        """
        Unlocks the chest and adds its contents to the player's inventory.
        Returns True if successful, False if already open or inventory is full.
        """
        if self.is_open:
            return False

        # Try adding loot to player
        from rpg.items import create_item
        from rpg.combat import DamageNumber

        # Verify inventory space for all items first
        fits = True
        for item_name, qty in self.loot:
            # Simplistic verify check: can we stack or is there empty slot?
            space_exists = False
            for slot in player.inventory.slots:
                if slot is None:
                    space_exists = True
                    break
                if slot.name == item_name and slot.quantity + qty <= slot.max_stack:
                    space_exists = True
                    break
            if not space_exists:
                fits = False
                break

        if not fits:
            DamageNumber(player.rect.center, "Inventory Full!", (220, 60, 60), [player.game.ui_sprites], size=16)
            return False

        # Apply loot
        for item_name, qty in self.loot:
            item_obj = create_item(item_name, qty)
            if item_obj:
                player.inventory.add_item(item_obj)
                DamageNumber(player.rect.center, f"+ {item_name} x{qty}", (60, 200, 80), [player.game.ui_sprites], size=16)

        if self.contested_by:
            DamageNumber(player.rect.center, f"{self.contested_by} was here first...", (220, 180, 80), [player.game.ui_sprites], size=16)

        # Flag as open
        self.is_open = True
        self._update_image()

        # Play chest unlock sound
        player.sound_manager.play_sound("heal")
        # Trigger quest inventory counts update
        player.game.quest_manager.handle_inventory_change(player.inventory)
        return True

class SettlementDecorationProp(BaseSprite):
    """Visual decorative prop rendered in Village according to active Settlement Specialization."""
    def __init__(self, pos: Tuple[int, int], prop_type: str, name: str, groups: List[pygame.sprite.Group]) -> None:
        center = (float(pos[0] + TILE_SIZE / 2), float(pos[1] + TILE_SIZE / 2))
        super().__init__(center, groups, layer=1)
        self.prop_type = prop_type
        self.name = name
        self.image = pygame.Surface((32, 32), pygame.SRCALPHA)
        self.rect = self.image.get_rect(topleft=pos)
        self.hitbox = pygame.Rect(pos[0] + 4, pos[1] + 8, 24, 20)
        self._render_prop()

    def _render_prop(self) -> None:
        self.image.fill((0, 0, 0, 0))
        if "banner" in self.prop_type:
            # Regal knight fortress banner
            pygame.draw.rect(self.image, (120, 100, 80), (14, 2, 4, 28))
            pygame.draw.polygon(self.image, (180, 30, 30), [(6, 4), (26, 4), (26, 20), (16, 26), (6, 20)])
            pygame.draw.circle(self.image, (240, 200, 50), (16, 12), 4)
        elif "weapon_rack" in self.prop_type or "guard" in self.prop_type:
            # Wooden rack with steel spears/swords
            pygame.draw.rect(self.image, (90, 60, 35), (4, 16, 24, 12))
            pygame.draw.line(self.image, (200, 200, 215), (8, 4), (8, 24), 2)
            pygame.draw.line(self.image, (200, 200, 215), (16, 2), (16, 24), 2)
            pygame.draw.line(self.image, (200, 200, 215), (24, 4), (24, 24), 2)
        elif "trade_stand" in self.prop_type or "canopy" in self.prop_type:
            # Silk trade tent / stand
            pygame.draw.rect(self.image, (100, 70, 40), (4, 14, 24, 14))
            pygame.draw.rect(self.image, (210, 160, 40), (2, 2, 28, 12), border_radius=3)
            pygame.draw.rect(self.image, (180, 40, 40), (6, 2, 6, 12))
            pygame.draw.rect(self.image, (180, 40, 40), (20, 2, 6, 12))
        elif "crates" in self.prop_type:
            # Stacked wooden merchant crates
            pygame.draw.rect(self.image, (130, 95, 55), (4, 12, 14, 14))
            pygame.draw.rect(self.image, (110, 80, 45), (14, 8, 14, 18))
        elif "fountain" in self.prop_type or "mana" in self.prop_type:
            # Glowing arcane mana fountain
            pygame.draw.circle(self.image, (70, 75, 90), (16, 18), 12)
            pygame.draw.circle(self.image, (60, 180, 255), (16, 18), 8)
            pygame.draw.circle(self.image, (190, 240, 255), (16, 17), 4)
        elif "flora" in self.prop_type or "obelisk" in self.prop_type:
            # Glowing bioluminescent flora / crystal
            pygame.draw.circle(self.image, (20, 80, 40), (16, 20), 10)
            pygame.draw.circle(self.image, (140, 70, 230), (16, 14), 6)
            pygame.draw.circle(self.image, (220, 180, 255), (16, 13), 2)
        else:
            pygame.draw.circle(self.image, (180, 180, 180), (16, 16), 8)
