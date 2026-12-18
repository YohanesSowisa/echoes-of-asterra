"""
Echoes of Asterra - User Interface Manager
Coordinates UI state, HUD, menus, and delegates rendering to focused mixins.
"""
import os
import pygame

from typing import Dict, List, Tuple, Set, Optional, Any
from rpg.constants import (
    STATE_MENU, STATE_PLAYING, STATE_PAUSED, STATE_GAME_OVER, STATE_VICTORY, STATE_DIALOGUE, STATE_SHOP, STATE_SETTINGS, STATE_TUTORIAL
)
from rpg.settings import SCREEN_WIDTH, SCREEN_HEIGHT


from rpg.ui.hud import HUDMixin
from rpg.ui.menus import MenusMixin
from rpg.ui.panels import PanelsMixin
from rpg.ui.interaction import InteractionMixin

class UIManager(HUDMixin, MenusMixin, PanelsMixin, InteractionMixin):
    """Main user interface coordinator for HUD, menus, panels and interactions."""

    def __init__(self) -> None:
        BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        font_path = os.path.join(BASE_DIR, "assets", "fonts", "game_font.ttf")



        pygame.font.init()

        if os.path.exists(font_path):
            try:
                def load_custom_font(size: int, bold: bool = False) -> pygame.font.Font:
                    f = pygame.font.Font(font_path, size)
                    if bold:
                        f.set_bold(True)
                    return f
                self.fonts = {
                    "tiny": load_custom_font(9, bold=True),
                    "small": load_custom_font(12),
                    "medium": load_custom_font(15, bold=True),
                    "large": load_custom_font(24, bold=True),
                    "title": load_custom_font(36, bold=True)
                }

            except Exception as e:
                print(f"Font: Failed to load TTF from {font_path}. Falling back. Details: {e}")
                self._load_fallback_fonts()
        else:
            self._load_fallback_fonts()

        # Panel visibility set
        self.open_panels: Set[str] = set()

        # Shop configurations
        self.shop_goods = ["Red Potion", "Blue Potion", "Baked Bread", "Oak Wood", "Iron Ore", "Steel Blade", "Wooden Shield"]
        self.shop_prices = {
            "Red Potion": (15, 5),      # (Buy, Sell)
            "Blue Potion": (20, 7),
            "Baked Bread": (10, 3),
            "Oak Wood": (12, 5),
            "Iron Ore": (25, 10),
            "Steel Blade": (100, 30),
            "Wooden Shield": (40, 12),
            "Forest Apple": (0, 3),
            "Asterra Heart": (0, 150)
        }
        self.shop_mode = "buy" # "buy" or "sell"
        self.shop_select_idx = 0

        # Menu selections
        self.menu_select_idx = 0
        self.menu_options = ["New Adventure", "Load Adventure", "Tutorial", "Settings", "Quit Game"]

        self.pause_select_idx = 0
        self.pause_options = ["Resume", "Save Game", "Load Game", "Tutorial", "Settings", "Main Menu"]
        self.pause_menu_state = "main"
        self.pause_action_source = "save"
        self.selected_slot_idx = 0
        self.rename_input_text = ""
        self.slots_meta = {}

        self.settings_select_idx = 0
        self.settings_options = ["Music Volume", "SFX Volume", "Display Mode", "Target FPS", "Dialogue Speed", "Difficulty Preset", "Back to Menu"]

        # Tutorial multi-page selection index
        self.tutorial_page_idx = 0

        # Quest Journal sub-tab ('quests' or 'logs')
        self.quest_tab = "quests"

        # Modular HUD mode ('full', 'minimal', 'hidden')
        self.hud_mode = "full"
        self.archery_gauge_speed = 1.8

        # Progression / Exploration log selection index
        self.progression_select_idx = 0

        # Tooltip item hovering cache
        self.hovered_item: Optional[Any] = None
        self.hovered_rect: Optional[pygame.Rect] = None

        # Drag slot positions cache
        self.slot_rects: Dict[str, List[Any]] = {
            "inventory": [],
            "equipment": [],
            "shop": [],
            "quest_panel": []
        }

        # Banner notification system
        self.banner_title: str = ""
        self.banner_subtitle: str = ""
        self.banner_color: Tuple[int, int, int] = (240, 140, 30)
        self.banner_timer: float = 0.0
        self.banner_duration: float = 4.0

        # Centralized Managers
        from rpg.celebration import CelebrationManager
        from rpg.notification import NotificationManager
        self.celebration = CelebrationManager()
        self.notifications = NotificationManager()
        self.notification_manager = self.notifications

        # Progressive Information Disclosure Timers
        self.playtime_seconds: float = 0.0
        self.onboarding_stage: int = 0 # 0: Talk only, 1: Combat prompts, 2: Inventory tutorial, 3: Toasts active, 4: Forecasts active

        # Double click tracker & WASD inventory selection cursor
        self.last_click_time = 0
        self.last_click_slot = -1
        self.selected_inventory_slot: int = 0

    def _load_fallback_fonts(self) -> None:
        """Loads Arial system fonts as a fallback."""
        self.fonts = {
            "tiny": pygame.font.SysFont("Arial", 10, bold=True),
            "small": pygame.font.SysFont("Arial", 14),
            "medium": pygame.font.SysFont("Arial", 18, bold=True),
            "large": pygame.font.SysFont("Arial", 28, bold=True),
            "title": pygame.font.SysFont("Arial", 48, bold=True)
        }

    def _render_wrapped_text(
        self,
        surface: pygame.Surface,
        text: str,
        font: pygame.font.Font,
        color: Tuple[int, int, int],
        x: int,
        y: int,
        max_width: int,
        line_spacing: int = 18
    ) -> int:
        """Renders multi-line wrapped text with clean newline support without ballooning blank line height."""
        paragraphs = text.split("\n")
        curr_y = y

        for para in paragraphs:
            para_str = para.strip()
            if not para_str:
                curr_y += 6
                continue

            words = para_str.split(" ")
            current_line = []
            for word in words:
                test_line = " ".join(current_line + [word])
                if font.size(test_line)[0] <= max_width:
                    current_line.append(word)
                else:
                    if current_line:
                        line_txt = " ".join(current_line)
                        surf = font.render(line_txt, True, color)
                        surface.blit(surf, (x, curr_y))
                        curr_y += line_spacing
                    current_line = [word]
            if current_line:
                line_txt = " ".join(current_line)
                surf = font.render(line_txt, True, color)
                surface.blit(surf, (x, curr_y))
                curr_y += line_spacing

        return curr_y

    def draw(self, surface: pygame.Surface, game: Any) -> None:
        """
        Coordinates screen drawings based on the active game state.
        """
        state = game.game_state

        if state == STATE_MENU:
            self.draw_main_menu(surface)
        elif state == STATE_SETTINGS:
            self.draw_settings_menu(surface, game)
        elif state == STATE_TUTORIAL:
            self.draw_tutorial(surface)
        elif state == STATE_PAUSED:
            # Draw game behind and draw pause panel on top
            self.draw_gameplay_layers(surface, game)
            self.draw_pause_menu(surface, game)

        elif state == STATE_GAME_OVER:
            self.draw_game_over(surface)
        elif state == STATE_VICTORY:
            self.draw_victory(surface)
        elif state == STATE_PLAYING or state == STATE_DIALOGUE or state == STATE_SHOP:
            self.draw_gameplay_layers(surface, game)

    def draw_gameplay_layers(self, surface: pygame.Surface, game: Any) -> None:
        """Renders standard HUD, minimap, dialogue boxes, shops, and active panels."""
        dt = getattr(game, "dt", 0.016)
        self.playtime_seconds += dt

        # Progressive Information Disclosure Stages:
        # 0: <30s (Talk prompt only), 1: 30-120s (Combat prompts), 2: 120-300s (Inventory tutorial), 3: 300-420s (Toasts active), 4: >420s (Forecasts active)
        if self.playtime_seconds > 420.0: self.onboarding_stage = 4
        elif self.playtime_seconds > 300.0: self.onboarding_stage = 3
        elif self.playtime_seconds > 120.0: self.onboarding_stage = 2
        elif self.playtime_seconds > 30.0: self.onboarding_stage = 1
        else: self.onboarding_stage = 0

        # Update managers
        self.celebration.update(dt)
        self.notifications.update(dt)

        # 1. Base HUD
        self.draw_hud(surface, game.player, game)

        # 2. Minimap (if toggled)
        if game.minimap_enabled:
            game.minimap.draw(surface, game)

        # 2b. Active Quest Tracker Widget
        self.draw_quest_tracker_widget(surface, game)

        # 3. Active UI Panels
        self.slot_rects["inventory"].clear()
        self.slot_rects["equipment"].clear()
        self.hovered_item = None

        if "inventory" in self.open_panels:
            self.draw_inventory_panel(surface, game.player)
        if "character" in self.open_panels:
            self.draw_character_panel(surface, game.player)
        if "quests" in self.open_panels:
            self.draw_quests_panel(surface, game.quest_manager, game)
        if "crafting" in self.open_panels:
            self.draw_crafting_panel(surface, game.player)
        if "progression" in self.open_panels:
            self.draw_exploration_log_panel(surface, game)
        if "warehouse" in self.open_panels:
            self.draw_warehouse_panel(surface, game)
        if "fast_travel" in self.open_panels:
            self.draw_fast_travel_panel(surface, game)

        # 4. Dialogue Box
        if game.game_state == STATE_DIALOGUE:
            self.draw_dialogue_box(surface, game.dialogue_manager)

        # 5. Shop Interface
        elif game.game_state == STATE_SHOP:
            self.draw_shop_interface(surface, game.player)

        # 6. Render Low-HP Red Screen Vignette (<25% HP)
        if hasattr(game, "effects_manager") and hasattr(game, "player"):
            hp_r = game.player.hp / max(1.0, float(game.player.max_hp))
            game.effects_manager.draw_low_hp_vignette(surface, hp_r)

        # 7. Render Floor Interaction Prompts
        self.draw_floor_interaction_prompts(surface, game)

        # 7b. Render Seasonal Festival Minigame Overlay (if active)
        self.draw_festival_minigame_overlay(surface, game)

        # 8. Render Stacked Notification Feed
        self.notifications.draw(surface, self.fonts, SCREEN_WIDTH)


        # 9. Render Screen-Centered Top Banner & Celebration Overlay
        self.celebration.draw(surface, self.fonts, SCREEN_WIDTH, SCREEN_HEIGHT)
        self.draw_banner_notification(surface, dt)

        # 10. Render dragged item outline on top of everything
        if game.player.inventory.dragged_item:
            m_pos = pygame.mouse.get_pos()
            icon = pygame.transform.scale(game.player.inventory.dragged_item.icon, (36, 36))
            surface.blit(icon, (m_pos[0] - 18, m_pos[1] - 18))

        # 11. Render Tooltip popup on hover with Side-by-Side comparison
        if self.hovered_item:
            tooltip_pos = pygame.mouse.get_pos()
            if "inventory" in self.open_panels:
                ix, iy, iw = 40, 120, 340
                sel_slot = getattr(self, "selected_inventory_slot", 0)
                row = sel_slot // 6
                grid_start_y = iy + 52
                slot_row_y = grid_start_y + row * 52
                tooltip_pos = (ix + iw + 16, slot_row_y - 8)

            self.draw_tooltip(surface, self.hovered_item, tooltip_pos, player=game.player)
