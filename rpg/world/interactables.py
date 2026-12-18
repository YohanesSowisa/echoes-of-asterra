"""
Echoes of Asterra - World Interactables
Waypoints, pact altars, leylines, mire flora and spore nests.
"""
import pygame
import math
from typing import Dict, List, Any, Tuple
from rpg.settings import TILE_SIZE
from rpg.combat import DamageNumber

from rpg.sprite import BaseSprite
from rpg.fonts import get_font


_ANIMATED_SURFACE_INTERVAL_MS = 66

def _should_rebuild_surface(sprite: Any) -> bool:
    """Throttles animated procedural surface rebuilds to roughly 15 FPS."""
    now = pygame.time.get_ticks()
    if now - getattr(sprite, "_last_surface_build", -9999) >= _ANIMATED_SURFACE_INTERVAL_MS:
        sprite._last_surface_build = now
        return True
    return False

WAYPOINT_POSITIONS: Dict[str, Tuple[int, int]] = {
    "village": (8, 14),
    "forest": (20, 12),
    "lake": (15, 8),
    "cave": (5, 5),
    "mountain": (10, 6),
    "ruins": (12, 10),
}

class WaypointObelisk(BaseSprite):
    """
    Ancient crystal obelisk that serves as a fast travel anchor point.
    Activates on player interaction ('E' key) and glows with a pulsing aura.
    """
    def __init__(self, pos: Tuple[int, int], region_id: str, activated: bool,
                 groups: List[pygame.sprite.Group]) -> None:
        center = (float(pos[0] + TILE_SIZE / 2), float(pos[1] + TILE_SIZE / 2))
        super().__init__(center, groups, layer=1)
        self.region_id = region_id
        self.activated = activated
        self.grid_pos = pos
        self.game = None
        self.show_indicator = False
        self.interact_radius = 60.0

        # Build visual surface (32x48 standing sprite)
        self.image = pygame.Surface((32, 48), pygame.SRCALPHA)
        self.rect = self.image.get_rect(midbottom=(pos[0] + 16, pos[1] + 32))
        self.hitbox = pygame.Rect(pos[0] + 4, pos[1] + 16, 24, 16)
        self._build_surface()

    def check_interaction_range(self, player_pos: pygame.math.Vector2) -> bool:
        """Updates indicator visibility based on player proximity."""
        dist = (self.pos - player_pos).length()
        self.show_indicator = (dist <= self.interact_radius)
        return self.show_indicator

    def update(self, dt: float) -> None:
        """Animates floating crystal bobbing motion (throttled to ~15 FPS)."""
        if _should_rebuild_surface(self):
            self._build_surface()

    def _build_surface(self) -> None:
        """Renders a high-quality ornate crystal obelisk sprite procedurally."""
        self.image.fill((0, 0, 0, 0))
        ticks = pygame.time.get_ticks()

        # 1. Ground Arcane Rune Platform (at base)
        pulse = math.sin(ticks * 0.005) * 0.25 + 0.75
        if self.activated:
            aura_col = (60, 200, 255, int(120 * pulse))
            ring_col = (140, 230, 255, int(200 * pulse))
        else:
            aura_col = (100, 110, 130, int(50 * pulse))
            ring_col = (130, 140, 160, int(90 * pulse))

        aura_surf = pygame.Surface((32, 14), pygame.SRCALPHA)
        pygame.draw.ellipse(aura_surf, aura_col, (2, 2, 28, 10))
        pygame.draw.ellipse(aura_surf, ring_col, (4, 3, 24, 8), 1)
        self.image.blit(aura_surf, (0, 34))

        # 2. Multi-tiered Carved Stone Pedestal
        # Dark granite base
        pygame.draw.rect(self.image, (45, 48, 56), (4, 34, 24, 10), border_radius=2)
        pygame.draw.rect(self.image, (75, 80, 92), (4, 34, 24, 10), 1, border_radius=2)
        # Metallic mid-section
        pygame.draw.rect(self.image, (60, 65, 76), (8, 28, 16, 8), border_radius=1)
        pygame.draw.rect(self.image, (120, 130, 150), (8, 28, 16, 8), 1, border_radius=1)

        # 3. Floating Octagonal Crystal Spire
        bob_y = math.sin(ticks * 0.004) * 3.0
        cy = 14 + bob_y

        if self.activated:
            top_col = (180, 245, 255)
            left_col = (100, 210, 255)
            right_col = (40, 150, 220)
            core_col = (240, 255, 255)
        else:
            top_col = (160, 170, 185)
            left_col = (110, 120, 135)
            right_col = (70, 80, 95)
            core_col = (200, 210, 225)

        # Main crystal facets
        pts_left = [(16, cy - 12), (10, cy), (16, cy + 10)]
        pts_right = [(16, cy - 12), (22, cy), (16, cy + 10)]
        pygame.draw.polygon(self.image, left_col, pts_left)
        pygame.draw.polygon(self.image, right_col, pts_right)
        pygame.draw.line(self.image, top_col, (16, cy - 12), (16, cy + 10), 1)

        # Glowing Crystal Core
        core_pts = [(16, cy - 5), (19, cy), (16, cy + 5), (13, cy)]
        pygame.draw.polygon(self.image, core_col, core_pts)

        # Orbiting Energy Sparks (when active)
        if self.activated:
            angle = ticks * 0.006
            sx1 = 16 + math.cos(angle) * 12
            sy1 = cy + math.sin(angle) * 5
            sx2 = 16 + math.cos(angle + math.pi) * 12
            sy2 = cy + math.sin(angle + math.pi) * 5
            pygame.draw.circle(self.image, (200, 245, 255), (int(sx1), int(sy1)), 2)
            pygame.draw.circle(self.image, (120, 220, 255), (int(sx2), int(sy2)), 1)

    def interact(self, player: Any) -> None:
        """Player presses F near obelisk — activates the waypoint or opens fast travel."""
        if not self.activated:
            self.activated = True
            self._build_surface()
            if self.game:
                self.game.world_manager.activate_waypoint(self.region_id, self.game)
        else:
            destinations = [
                region_id for region_id in self.game.world_manager.activated_waypoints
                if region_id != self.game.world_manager.current_map_name and region_id in WAYPOINT_POSITIONS
            ]
            if destinations and hasattr(self.game, "open_fast_travel_menu"):
                self.game.open_fast_travel_menu(sorted(destinations))
            else:
                DamageNumber(player.rect.center, "No other waypoints activated yet!",
                             (120, 220, 255), [self.game.ui_sprites], size=16)

    def draw_indicator(self, surface: pygame.Surface, camera_offset: pygame.math.Vector2) -> None:
        """Renders floating interactive badge above obelisk when player is nearby."""
        if not self.show_indicator:
            return

        offset_pos = self.pos - camera_offset
        cx, cy = int(offset_pos.x), int(offset_pos.y) - 28

        font = get_font(16)
        txt = "[F] Activate Waypoint" if not self.activated else "[F] Fast Travel"
        text_surf = font.render(txt, True, (240, 255, 255))
        w, h = text_surf.get_width() + 12, text_surf.get_height() + 6

        badge_rect = pygame.Rect(0, 0, w, h)
        badge_rect.center = (cx, cy)

        badge_surf = pygame.Surface((w, h), pygame.SRCALPHA)
        bg_col = (15, 25, 35, 220) if self.activated else (25, 25, 30, 220)
        border_col = (100, 220, 255, 255) if self.activated else (255, 215, 0, 255)

        pygame.draw.rect(badge_surf, bg_col, (0, 0, w, h), border_radius=4)
        pygame.draw.rect(badge_surf, border_col, (0, 0, w, h), 1, border_radius=4)

        surface.blit(badge_surf, badge_rect.topleft)
        text_rect = text_surf.get_rect(center=badge_rect.center)
        surface.blit(text_surf, text_rect)

class PactAltarSprite(BaseSprite):
    """
    Interactable primordial altar that allows the hero to bind to or cleanse a Soul Pact.
    - 'void': The Void Nexus Altar (dungeon)
    - 'titan': The Titan Lith Altar (cave)
    - 'sanctuary': Sanctuary Purification Altar (village)
    """
    def __init__(self, pos: Tuple[int, int], pact_id: str, groups: List[pygame.sprite.Group]) -> None:
        center = (float(pos[0] + TILE_SIZE / 2), float(pos[1] + TILE_SIZE / 2))
        super().__init__(center, groups, layer=1)
        self.pact_id = pact_id
        self.grid_pos = pos
        self.game = None
        self.show_indicator = False
        self.interact_radius = 56.0

        # Build surface (32x48 standing sprite)
        self.image = pygame.Surface((32, 48), pygame.SRCALPHA)
        self.rect = self.image.get_rect(midbottom=(pos[0] + 16, pos[1] + 32))
        self.hitbox = pygame.Rect(pos[0] + 4, pos[1] + 14, 24, 18)
        self._build_surface()

    def check_interaction_range(self, player_pos: pygame.math.Vector2) -> bool:
        dist = (self.pos - player_pos).length()
        self.show_indicator = (dist <= self.interact_radius)
        return self.show_indicator

    def update(self, dt: float) -> None:
        if _should_rebuild_surface(self):
            self._build_surface()

    def interact(self, player: Any) -> None:
        if not hasattr(player, "game") or not hasattr(player.game, "pact_manager"):
            return

        pm = player.game.pact_manager
        ws = getattr(player.game, "world_state", None)
        cur_day = getattr(ws, "day", 1) if ws else 1

        if self.pact_id == "sanctuary":
            success, msg = pm.cleanse_pact(player, current_day=cur_day)
            col = (100, 240, 120) if success else (240, 80, 80)
            from rpg.combat import DamageNumber
            DamageNumber(player.rect.center, msg, col, [player.game.ui_sprites], size=16)
        else:
            from rpg.pacts import PACT_DEFINITIONS
            pact_def = PACT_DEFINITIONS.get(self.pact_id)
            dm = getattr(player.game, "dialogue_manager", None)
            if not pact_def or not dm:
                success, msg = pm.bind_pact(self.pact_id, player, current_day=cur_day)
                col = (100, 240, 120) if success else (240, 80, 80)
                from rpg.combat import DamageNumber
                DamageNumber(player.rect.center, msg, col, [player.game.ui_sprites], size=16)
                return

            node_id = f"altar_confirm_{self.pact_id}"

            def confirm_bind(p_id=self.pact_id, p=player, day=cur_day):
                succ, m = pm.bind_pact(p_id, p, current_day=day)
                c = (100, 240, 120) if succ else (240, 80, 80)
                from rpg.combat import DamageNumber
                DamageNumber(p.rect.center, m, c, [p.game.ui_sprites], size=16)

            dialogue_text = (
                f"⚡ {pact_def.name.upper()} ALTAR\n\n"
                f"BENEFITS & CURSES:\n{pact_def.description}\n\n"
                f"LORE:\n{pact_def.lore}\n\n"
                f"Do you accept the primordial binding?"
            )

            from rpg.dialogue import DialogueNode, DialogueChoice
            from rpg.constants import STATE_DIALOGUE
            node = DialogueNode(
                node_id,
                f"Ancient Altar ({pact_def.name})",
                dialogue_text,
                [
                    DialogueChoice(f"Accept Pact: {pact_def.name}", None, confirm_bind),
                    DialogueChoice("Back away safely", None)
                ]
            )
            dm.add_node(node)
            dm.start_dialogue(node_id)
            player.game.game_state = STATE_DIALOGUE

    def draw_indicator(self, surface: pygame.Surface, camera_offset: pygame.math.Vector2) -> None:
        """Renders floating interactive prompt above the altar."""
        if not self.show_indicator:
            return

        offset_pos = self.pos - camera_offset
        cx, cy = int(offset_pos.x), int(offset_pos.y) - 28

        font = get_font(16)
        if self.pact_id == "sanctuary":
            txt = "[F] Purification Ritual"
        elif self.pact_id == "void":
            txt = "[F] Void Nexus Altar"
        elif self.pact_id == "solar":
            txt = "[F] Sunfire Altar"
        else:
            txt = "[F] Titan Lith Altar"

        text_surf = font.render(txt, True, (245, 245, 255))
        w, h = text_surf.get_width() + 12, text_surf.get_height() + 6

        badge_rect = pygame.Rect(0, 0, w, h)
        badge_rect.center = (cx, cy)

        badge_surf = pygame.Surface((w, h), pygame.SRCALPHA)
        if self.pact_id == "void":
            bg_col = (20, 15, 30, 220)
            border_col = (180, 50, 240, 255)
        elif self.pact_id == "titan":
            bg_col = (30, 25, 20, 220)
            border_col = (255, 180, 40, 255)
        elif self.pact_id == "solar":
            bg_col = (40, 30, 15, 220)
            border_col = (255, 220, 50, 255)
        else:
            bg_col = (20, 30, 45, 220)
            border_col = (100, 220, 255, 255)

        pygame.draw.rect(badge_surf, bg_col, (0, 0, w, h), border_radius=4)
        pygame.draw.rect(badge_surf, border_col, (0, 0, w, h), 1, border_radius=4)

        surface.blit(badge_surf, badge_rect.topleft)
        text_rect = text_surf.get_rect(center=badge_rect.center)
        surface.blit(text_surf, text_rect)

    def _build_surface(self) -> None:
        self.image.fill((0, 0, 0, 0))
        ticks = pygame.time.get_ticks()
        pulse = math.sin(ticks * 0.005) * 0.25 + 0.75

        if self.pact_id == "void":
            # Dark Obsidian base
            pygame.draw.rect(self.image, (30, 15, 45), (4, 32, 24, 12), border_radius=2)
            pygame.draw.rect(self.image, (90, 40, 140), (4, 32, 24, 12), 1, border_radius=2)
            # Floating void eye crystal
            bob_y = math.sin(ticks * 0.004) * 3.0
            cy = 16 + bob_y
            pygame.draw.circle(self.image, (140, 30, 220, int(160 * pulse)), (16, int(cy)), 9)
            pygame.draw.circle(self.image, (220, 100, 255), (16, int(cy)), 5)
            pygame.draw.circle(self.image, (255, 220, 255), (16, int(cy)), 2)

        elif self.pact_id == "titan":
            # Granite chiseled monolith
            pygame.draw.polygon(self.image, (90, 95, 105), [(4, 44), (28, 44), (24, 16), (8, 16)])
            pygame.draw.polygon(self.image, (60, 65, 75), [(4, 44), (28, 44), (24, 16), (8, 16)], 1)
            # Glowing amber runestone core
            bob_y = math.sin(ticks * 0.003) * 2.0
            cy = 24 + bob_y
            pygame.draw.polygon(self.image, (255, 180, 40), [(16, int(cy) - 6), (21, int(cy)), (16, int(cy) + 6), (11, int(cy))])
            pygame.draw.circle(self.image, (255, 230, 150), (16, int(cy)), 2)

        elif self.pact_id == "solar":
            # Golden Sunstone Pillar
            pygame.draw.rect(self.image, (200, 160, 60), (4, 30, 24, 14), border_radius=2)
            pygame.draw.rect(self.image, (255, 215, 100), (4, 30, 24, 14), 1, border_radius=2)
            # Blazing solar core orb
            bob_y = math.sin(ticks * 0.004) * 2.5
            cy = 14 + bob_y
            pygame.draw.circle(self.image, (255, 215, 50, int(180 * pulse)), (16, int(cy)), 9)
            pygame.draw.circle(self.image, (255, 245, 180), (16, int(cy)), 5)
            pygame.draw.circle(self.image, (255, 255, 255), (16, int(cy)), 2)

        else:  # sanctuary
            # White marble shrine
            pygame.draw.rect(self.image, (220, 225, 235), (4, 30, 24, 14), border_radius=2)
            pygame.draw.rect(self.image, (160, 175, 195), (4, 30, 24, 14), 1, border_radius=2)
            # Golden starlight glyph
            bob_y = math.sin(ticks * 0.004) * 2.5
            cy = 15 + bob_y
            pygame.draw.circle(self.image, (255, 215, 60, int(150 * pulse)), (16, int(cy)), 8)
            pygame.draw.circle(self.image, (255, 250, 210), (16, int(cy)), 4)

class LeylineSprite(BaseSprite):
    """
    Interactable Ancient Leyline Conduit sprite.
    Renders pulsing arcane monolith emitting crystalline rays when activated.
    """
    def __init__(self, pos: Tuple[int, int], node_id: str, groups: List[pygame.sprite.Group]) -> None:
        super().__init__((float(pos[0] + 16), float(pos[1] + 32)), groups, layer=1)
        self.node_id = node_id
        self.grid_pos = pos
        self.interact_radius = 56.0
        self.show_indicator = False
        self.game = None
        self.image = pygame.Surface((32, 48), pygame.SRCALPHA)
        self.rect = self.image.get_rect(midbottom=(pos[0] + 16, pos[1] + 32))
        self.hitbox = pygame.Rect(pos[0] + 4, pos[1] + 16, 24, 16)
        self._build_surface()

    def check_interaction_range(self, player_pos: pygame.math.Vector2) -> bool:
        dist = (self.pos - player_pos).length()
        self.show_indicator = (dist <= self.interact_radius)
        return self.show_indicator

    def update(self, dt: float) -> None:
        if _should_rebuild_surface(self):
            self._build_surface()

    def _build_surface(self) -> None:
        self.image.fill((0, 0, 0, 0))
        ticks = pygame.time.get_ticks()
        is_active = False
        if self.game and hasattr(self.game, "leyline_manager"):
            node = self.game.leyline_manager.nodes.get(self.node_id)
            if node:
                is_active = node.is_activated

        pulse = math.sin(ticks * 0.006) * 0.3 + 0.7
        base_col = (0, 240, 255, int(150 * pulse)) if is_active else (120, 80, 180, int(60 * pulse))
        pygame.draw.ellipse(self.image, base_col, (2, 34, 28, 12))

        # Pedestal
        pygame.draw.rect(self.image, (30, 35, 45), (6, 32, 20, 12), border_radius=2)
        pygame.draw.rect(self.image, (0, 200, 220) if is_active else (80, 60, 110), (6, 32, 20, 12), 1, border_radius=2)

        # Monolith Spire
        bob_y = math.sin(ticks * 0.005) * 3.0
        cy = 16 + bob_y
        c_col = (120, 255, 255) if is_active else (160, 130, 210)
        c_edge = (0, 220, 255) if is_active else (90, 60, 130)
        pts = [(16, cy - 14), (8, cy), (16, cy + 12), (24, cy)]
        pygame.draw.polygon(self.image, c_col, pts)
        pygame.draw.polygon(self.image, c_edge, pts, 1)

        # Core rune spark
        if is_active:
            core_pts = [(16, cy - 6), (12, cy), (16, cy + 6), (20, cy)]
            pygame.draw.polygon(self.image, (255, 255, 255), core_pts)

        # Overcharge celestial aura & golden particle ring
        if is_active and node and getattr(node, "is_overcharged", False):
            gold_pulse = math.sin(ticks * 0.008) * 0.35 + 0.65
            pygame.draw.circle(self.image, (255, 220, 50, int(130 * gold_pulse)), (16, int(cy)), 18, 2)
            pygame.draw.circle(self.image, (255, 255, 200), (16, int(cy)), 4)

    def interact(self, player: Any) -> None:
        if not self.game or not hasattr(self.game, "leyline_manager"):
            return
        lm = self.game.leyline_manager
        node = lm.nodes.get(self.node_id)
        if not node:
            return

        from rpg.combat import DamageNumber
        if not node.is_activated:
            # Channel node
            succ, msg = lm.channel_node(self.node_id, player)
            col = (0, 255, 240) if succ else (255, 100, 100)
            DamageNumber(self.rect.center, msg, col, [self.game.ui_sprites], size=16)
        else:
            # Check if player has catalyst to overcharge node
            inv = getattr(player, "inventory", None)
            has_catalyst = inv and (inv.has_item("Starlight Crystal", 1) or inv.has_item("starlight_crystal", 1) or inv.has_item("Sunken Relic", 1) or inv.has_item("sunken_relic", 1))

            if not getattr(node, "is_overcharged", False) and has_catalyst:
                succ, msg = lm.overcharge_node(self.node_id, player)
                if succ:
                    DamageNumber(self.rect.center, msg, (255, 220, 50), [self.game.ui_sprites], size=16)
                    if hasattr(self.game, "particles"):
                        self.game.particles.create_magic_sparkles(self.rect.center, (255, 220, 50))
                    return

            # Fast travel to next available active destination
            destinations = lm.get_fast_travel_destinations(self.game.world_manager.current_map)
            if not destinations:
                msg = f"Conduit Active ({node.name})."
                if getattr(node, "is_overcharged", False):
                    msg += f" [Overcharged {node.overcharge_hours_left:.1f}h]"
                DamageNumber(self.rect.center, msg, (200, 200, 220), [self.game.ui_sprites], size=16)
            else:
                target = destinations[0]
                succ, msg = lm.fast_travel(player, target.node_id, self.game.world_manager)
                DamageNumber(player.rect.center, msg, (0, 240, 255), [self.game.ui_sprites], size=16)

class MireHerbSprite(BaseSprite):
    """
    Forageable marsh botanical node (Bog Blossom, Glow Lotus, Luminescent Spore) in the Sunken Mire.
    """
    def __init__(self, pos: Tuple[int, int], herb_name: str, groups: List[pygame.sprite.Group]) -> None:
        super().__init__((float(pos[0] + 16), float(pos[1] + 16)), groups, layer=1)
        self.herb_name = herb_name
        self.grid_pos = pos
        self.interact_radius = 48.0
        self.show_indicator = False
        self.is_harvested = False
        self.game = None
        self.image = pygame.Surface((32, 32), pygame.SRCALPHA)
        self.rect = self.image.get_rect(center=(pos[0] + 16, pos[1] + 16))
        self.hitbox = pygame.Rect(pos[0] + 4, pos[1] + 4, 24, 24)
        self._build_surface()

    def check_interaction_range(self, player_pos: pygame.math.Vector2) -> bool:
        if self.is_harvested:
            self.show_indicator = False
            return False
        dist = (self.pos - player_pos).length()
        self.show_indicator = (dist <= self.interact_radius)
        return self.show_indicator

    def update(self, dt: float) -> None:
        if _should_rebuild_surface(self):
            self._build_surface()

    def _build_surface(self) -> None:
        self.image.fill((0, 0, 0, 0))
        if self.is_harvested:
            # Render small harvested stem
            pygame.draw.circle(self.image, (45, 60, 40), (16, 20), 3)
            return

        ticks = pygame.time.get_ticks()
        pulse = math.sin(ticks * 0.005 + float(self.grid_pos[0])) * 0.2 + 0.8

        if "Lotus" in self.herb_name:
            # Glowing aquatic cyan lotus
            pygame.draw.circle(self.image, (0, 220, 255, int(120 * pulse)), (16, 16), 12)
            pygame.draw.circle(self.image, (40, 180, 240), (16, 16), 7)
            pygame.draw.circle(self.image, (220, 255, 255), (16, 16), 3)
        elif "Spore" in self.herb_name:
            # Bioluminescent golden-amber fungal spore
            pygame.draw.circle(self.image, (255, 180, 30, int(120 * pulse)), (16, 16), 10)
            pygame.draw.circle(self.image, (220, 140, 20), (16, 16), 6)
            pygame.draw.circle(self.image, (255, 240, 180), (16, 16), 3)
        else:
            # Deep orchid blossom
            pygame.draw.circle(self.image, (180, 50, 220, int(100 * pulse)), (16, 16), 10)
            pygame.draw.circle(self.image, (140, 30, 180), (16, 16), 6)
            pygame.draw.circle(self.image, (255, 200, 255), (16, 16), 3)

    def interact(self, player: Any) -> None:
        if self.is_harvested:
            return
        inv = getattr(player, "inventory", None)
        if not inv:
            return

        from rpg.items import create_item
        harvest_item = create_item(self.herb_name, 1)
        if harvest_item and inv.add_item(harvest_item):
            self.is_harvested = True
            from rpg.combat import DamageNumber
            if "Lotus" in self.herb_name:
                col = (0, 255, 220)
            elif "Spore" in self.herb_name:
                col = (255, 200, 50)
            else:
                col = (220, 100, 255)
            if self.game and hasattr(self.game, "ui_sprites"):
                DamageNumber(self.rect.center, f"+1 {self.herb_name}", col, [self.game.ui_sprites], size=16)
            if self.game and hasattr(self.game, "particles"):
                self.game.particles.create_magic_sparkles(self.rect.center, col)
            if self.game and hasattr(self.game, "sound_manager"):
                self.game.sound_manager.play_sound("click")

class SporeNestSprite(BaseSprite):
    """
    Parasitic fungal spore nest in the Sunken Mire that fuels Leyline Rot.
    Can be cleansed with [F] to eradicate and reduce global Rot by 25%.
    """
    def __init__(self, pos: Tuple[int, int], nest_id: str, is_cleansed: bool, groups: List[pygame.sprite.Group]) -> None:
        super().__init__((float(pos[0] + 16), float(pos[1] + 16)), groups, layer=1)
        self.nest_id = nest_id
        self.grid_pos = pos
        self.is_cleansed = is_cleansed
        self.interact_radius = 48.0
        self.show_indicator = False
        self.game = None
        self.image = pygame.Surface((32, 32), pygame.SRCALPHA)
        self._render_nest()

    def _render_nest(self) -> None:
        self.image.fill((0, 0, 0, 0))
        if self.is_cleansed:
            # Cleansed ash pile
            pygame.draw.ellipse(self.image, (60, 65, 70), (4, 18, 24, 10))
            pygame.draw.ellipse(self.image, (40, 45, 50), (8, 20, 16, 6))
        else:
            # Active pulsating spore nest
            pygame.draw.ellipse(self.image, (50, 80, 40), (2, 14, 28, 14))
            pygame.draw.circle(self.image, (80, 180, 60), (16, 16), 10)
            pygame.draw.circle(self.image, (140, 240, 90), (13, 13), 5)
            pygame.draw.circle(self.image, (200, 255, 120), (19, 15), 4)
            # Glowing pustules
            pygame.draw.circle(self.image, (255, 230, 80), (16, 12), 2)

    def check_interaction_range(self, player_pos: pygame.math.Vector2) -> bool:
        """Updates interaction prompt visibility based on player proximity."""
        if self.is_cleansed:
            self.show_indicator = False
            return False
        dist = (self.pos - player_pos).length()
        self.show_indicator = (dist <= self.interact_radius)
        return self.show_indicator

    def draw_indicator(self, surface: pygame.Surface, camera_offset: pygame.math.Vector2) -> None:
        """Renders floating cleanse prompt above the nest when the player is nearby."""
        if not self.show_indicator or self.is_cleansed:
            return

        offset_pos = self.pos - camera_offset
        cx, cy = int(offset_pos.x), int(offset_pos.y) - 26

        font = get_font(16)
        txt = "[F] Cleanse Spore Nest"
        text_surf = font.render(txt, True, (220, 255, 220))
        w, h = text_surf.get_width() + 12, text_surf.get_height() + 6

        badge_rect = pygame.Rect(0, 0, w, h)
        badge_rect.center = (cx, cy)

        badge_surf = pygame.Surface((w, h), pygame.SRCALPHA)
        pygame.draw.rect(badge_surf, (18, 30, 20, 220), (0, 0, w, h), border_radius=4)
        pygame.draw.rect(badge_surf, (100, 240, 120), (0, 0, w, h), 1, border_radius=4)

        surface.blit(badge_surf, badge_rect.topleft)
        surface.blit(text_surf, text_surf.get_rect(center=badge_rect.center))

    def interact(self, player: Any) -> None:
        if self.is_cleansed:
            return
        mm = getattr(self.game, "mire_manager", None)
        if mm:
            cleansed = mm.cleanse_spore_nest(self.nest_id)
            if cleansed:
                self.is_cleansed = True
                self._render_nest()
                from rpg.combat import DamageNumber
                DamageNumber(self.rect.center, "🌿 SPORE NEST CLEANSED! (-25% ROT)", (100, 255, 120), [self.game.ui_sprites], size=18)
                if hasattr(self.game, "particles"):
                    self.game.particles.create_magic_sparkles(self.rect.center, (80, 240, 100))
                if hasattr(self.game, "sound_manager"):
                    self.game.sound_manager.play_sound("magic")
                # Award loot and XP
                if hasattr(player, "inventory") and player.inventory:
                    from rpg.items import create_item
                    spores = create_item("Luminescent Spore", 2)
                    if spores:
                        player.inventory.add_item(spores)
                if hasattr(player, "gain_xp"):
                    player.gain_xp(30)
