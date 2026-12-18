"""
Echoes of Asterra - UI MenusMixin
Main menu, settings, tutorial, pause and end screens.
"""
import pygame

from typing import Any
from rpg.constants import (
    COLOR_BLACK, COLOR_WHITE, COLOR_GRAY, COLOR_DARK_GRAY, COLOR_LIGHT_GRAY, COLOR_RED, COLOR_GREEN, COLOR_UI_BG, COLOR_UI_BORDER, COLOR_UI_HIGHLIGHT, STATE_MENU, STATE_PLAYING, STATE_PAUSED, STATE_SETTINGS, STATE_TUTORIAL, GAME_VERSION
)
from rpg.settings import SCREEN_WIDTH, SCREEN_HEIGHT


class MenusMixin:
    """Main menu, settings, tutorial, pause and end screens."""

    def navigate_tutorial_grid(self, direction: str, cols: int = 6, rows: int = 2) -> int:
        """
        Navigates 2D tutorial tab grid with true row-wrapping and column-wrapping.
        - 'left' / 'a': wraps within the current row
        - 'right' / 'd': wraps within the current row
        - 'up' / 'w': wraps vertically between rows in the same column
        - 'down' / 's': wraps vertically between rows in the same column
        - 'tab' / 'next': 1D linear advance across all tabs
        - 'prev': 1D linear regress across all tabs
        """
        dir_clean = direction.lower()
        if dir_clean in ["tab", "next"]:
            self.tutorial_page_idx = (self.tutorial_page_idx + 1) % (cols * rows)
            return self.tutorial_page_idx
        elif dir_clean in ["prev"]:
            self.tutorial_page_idx = (self.tutorial_page_idx - 1) % (cols * rows)
            return self.tutorial_page_idx

        row, col = divmod(self.tutorial_page_idx, cols)
        if dir_clean in ["left", "a"]:
            col = (col - 1) % cols
        elif dir_clean in ["right", "d"]:
            col = (col + 1) % cols
        elif dir_clean in ["up", "w"]:
            row = (row - 1) % rows
        elif dir_clean in ["down", "s"]:
            row = (row + 1) % rows

        self.tutorial_page_idx = row * cols + col
        return self.tutorial_page_idx

    def draw_main_menu(self, surface: pygame.Surface) -> None:
        """Renders the game entry title splash screen."""
        # Note: Clear display is handled by game.py with village background + translucent overlay

        # Title text
        title = self.fonts["title"].render("Echoes of Asterra", True, COLOR_UI_HIGHLIGHT)
        subtitle = self.fonts["medium"].render("A Procedural Pixel-Art RPG Adventure", True, COLOR_GRAY)

        surface.blit(title, (SCREEN_WIDTH // 2 - title.get_width() // 2, 120))
        surface.blit(subtitle, (SCREEN_WIDTH // 2 - subtitle.get_width() // 2, 170))

        # Draw options buttons
        for idx, opt in enumerate(self.menu_options):
            x = SCREEN_WIDTH // 2 - 140
            y = 230 + idx * 52

            box = pygame.Rect(x, y, 280, 44)
            # Hover highlight
            is_hover = (idx == self.menu_select_idx)
            bg_c = COLOR_UI_BG[:3] if not is_hover else COLOR_UI_HIGHLIGHT
            border_c = COLOR_WHITE if is_hover else COLOR_UI_BORDER
            text_c = COLOR_BLACK if is_hover else COLOR_WHITE

            pygame.draw.rect(surface, bg_c, box, border_radius=5)
            pygame.draw.rect(surface, border_c, box, 1, border_radius=5)

            lbl = self.fonts["medium"].render(opt, True, text_c)
            surface.blit(lbl, (x + 140 - lbl.get_width() // 2, y + 22 - lbl.get_height() // 2))

        # Version watermark in bottom right corner
        ver_lbl = self.fonts["small"].render(GAME_VERSION, True, (120, 130, 150))
        surface.blit(ver_lbl, (SCREEN_WIDTH - ver_lbl.get_width() - 16, SCREEN_HEIGHT - ver_lbl.get_height() - 12))

    def draw_settings_menu(self, surface: pygame.Surface, game: Any) -> None:
        """Renders the settings screen to adjust volumes and game options."""
        surface.fill(COLOR_BLACK)

        # Title text
        title = self.fonts["title"].render("Settings", True, COLOR_UI_HIGHLIGHT)
        subtitle = self.fonts["medium"].render("Adjust game settings using keyboard or mouse clicks", True, COLOR_GRAY)

        surface.blit(title, (SCREEN_WIDTH // 2 - title.get_width() // 2, 75))
        surface.blit(subtitle, (SCREEN_WIDTH // 2 - subtitle.get_width() // 2, 130))

        start_y = 175
        box_h = 44
        gap = 12

        # Draw options buttons
        for idx, opt in enumerate(self.settings_options):
            x = SCREEN_WIDTH // 2 - 160
            y = start_y + idx * (box_h + gap)

            box = pygame.Rect(x, y, 320, box_h)
            is_hover = (idx == self.settings_select_idx)
            bg_c = COLOR_UI_BG[:3] if not is_hover else COLOR_UI_HIGHLIGHT
            border_c = COLOR_WHITE if is_hover else COLOR_UI_BORDER
            text_c = COLOR_BLACK if is_hover else COLOR_WHITE

            pygame.draw.rect(surface, bg_c, box, border_radius=6)
            pygame.draw.rect(surface, border_c, box, 1, border_radius=6)

            # Format text based on type
            if idx == 0:
                pct = int(game.sound_manager.music_volume * 100)
                text = f"Music Volume:  <  {pct}%  >"
            elif idx == 1:
                pct = int(game.sound_manager.sfx_volume * 100)
                text = f"SFX Volume:  <  {pct}%  >"
            elif idx == 2:
                mode_str = "FULLSCREEN" if getattr(game, "is_fullscreen", True) else "WINDOWED"
                text = f"Display:  <  {mode_str}  >"
            elif idx == 3:
                fps_val = getattr(game, "target_fps", 0)
                fps_str = "MAX (UNCAPPED)" if fps_val == 0 else f"{fps_val} FPS"
                text = f"Target FPS:  <  {fps_str}  >"
            elif idx == 4:
                spd_val = str(getattr(game, "dialogue_speed", "normal")).upper()
                text = f"Dialogue Speed:  <  {spd_val}  >"
            elif idx == 5:
                diff_val = str(getattr(game, "difficulty_profile", "normal")).upper()
                text = f"Difficulty:  <  {diff_val}  >"
            else:
                text = opt

            lbl = self.fonts["medium"].render(text, True, text_c)
            surface.blit(lbl, (x + 160 - lbl.get_width() // 2, y + box_h // 2 - lbl.get_height() // 2))

        # Render active Difficulty Preset guide card below all settings options
        diff_key = getattr(game, "difficulty_profile", "normal").lower()
        diff_guides = {
            "explorer": "Explorer: 75% Enemy HP/Atk · +20% XP · 2.0x HP Regen (Easy Story)",
            "normal": "Normal: 100% Enemy HP/Atk · 1.0x XP · 1.0x HP Regen (Standard RPG)",
            "veteran": "Veteran: 130% Enemy HP · 135% Atk · 0.5x HP Regen (Hard Combat)",
            "nightmare": "Nightmare: 170% Enemy HP · 175% Atk · 0.2x HP Regen (Brutal Challenge)"
        }
        guide_str = diff_guides.get(diff_key, "")
        if guide_str:
            guide_txt = self.fonts["small"].render(guide_str, True, (255, 215, 0))
            card_y = start_y + len(self.settings_options) * (box_h + gap) + 16
            g_rect = guide_txt.get_rect(center=(SCREEN_WIDTH // 2, card_y))

            bg_card = pygame.Rect(g_rect.x - 14, g_rect.y - 6, g_rect.width + 28, g_rect.height + 12)
            pygame.draw.rect(surface, (14, 20, 32), bg_card, border_radius=6)
            pygame.draw.rect(surface, (255, 215, 0), bg_card, width=1, border_radius=6)
            surface.blit(guide_txt, g_rect)

    def draw_tutorial(self, surface: pygame.Surface) -> None:
        """Draws a multi-page interactive tutorial overlay detailing keybindings and gameplay mechanics."""
        # Panel Coordinates (Center screen)
        tw, th = 800, 520
        tx = (SCREEN_WIDTH - tw) // 2
        ty = (SCREEN_HEIGHT - th) // 2

        box = pygame.Rect(tx, ty, tw, th)
        pygame.draw.rect(surface, COLOR_UI_BG, box, border_radius=8)
        pygame.draw.rect(surface, COLOR_UI_BORDER, box, 2, border_radius=8)

        # Header title
        hdr = self.fonts["large"].render("Echoes of Asterra - Game Guide & Systems", True, COLOR_UI_HIGHLIGHT)
        surface.blit(hdr, (tx + tw // 2 - hdr.get_width() // 2, ty + 16))

        # Close button in top-right
        close_rect = pygame.Rect(tx + tw - 36, ty + 12, 24, 24)
        is_close_hover = close_rect.collidepoint(pygame.mouse.get_pos())
        pygame.draw.rect(surface, (180, 50, 50) if is_close_hover else (80, 30, 30), close_rect, border_radius=4)
        pygame.draw.rect(surface, (255, 100, 100) if is_close_hover else (140, 60, 60), close_rect, 1, border_radius=4)
        x_txt = self.fonts["small"].render("X", True, COLOR_WHITE)
        surface.blit(x_txt, (close_rect.centerx - x_txt.get_width() // 2, close_rect.centery - x_txt.get_height() // 2))

        # --- Tab Navigation Bar ---
        tabs = [
            "Controls", "Combat", "Travel", "Upgrades",
            "Time & Tides", "Nemesis", "Companions", "Soul Pacts",
            "Intrigue", "Epochs", "Dungeon", "Tips"
        ]
        curr_page = self.tutorial_page_idx % len(tabs)

        tab_y = ty + 46
        tab_w = 120
        tab_h = 24
        tab_gap_x = 6
        tab_gap_y = 4
        tabs_per_row = 6
        total_row_w = tabs_per_row * tab_w + (tabs_per_row - 1) * tab_gap_x
        start_tab_x = tx + (tw - total_row_w) // 2

        mouse_pos = pygame.mouse.get_pos()

        for idx, tab_name in enumerate(tabs):
            row = idx // tabs_per_row
            col = idx % tabs_per_row
            tab_x = start_tab_x + col * (tab_w + tab_gap_x)
            tab_y_pos = tab_y + row * (tab_h + tab_gap_y)
            tab_rect = pygame.Rect(tab_x, tab_y_pos, tab_w, tab_h)
            is_active = (idx == curr_page)
            is_hover = tab_rect.collidepoint(mouse_pos)

            if is_active:
                bg_col = (0, 140, 180)
                border_col = (0, 220, 255)
                txt_col = COLOR_WHITE
            elif is_hover:
                bg_col = (40, 55, 75)
                border_col = (100, 180, 220)
                txt_col = (200, 230, 255)
            else:
                bg_col = (25, 32, 45)
                border_col = (50, 65, 85)
                txt_col = COLOR_GRAY

            pygame.draw.rect(surface, bg_col, tab_rect, border_radius=4)
            pygame.draw.rect(surface, border_col, tab_rect, 1, border_radius=4)

            t_surf = self.fonts["tiny"].render(tab_name, True, txt_col)
            surface.blit(t_surf, (tab_x + (tab_w - t_surf.get_width()) // 2, tab_y_pos + (tab_h - t_surf.get_height()) // 2))

        # Divider under tab bar
        content_top_y = tab_y + 2 * (tab_h + tab_gap_y) + 8
        pygame.draw.line(surface, (60, 70, 90), (tx + 24, content_top_y), (tx + tw - 24, content_top_y), 1)

        content_y = content_top_y + 8

        # --- PAGE CONTENTS ---
        if curr_page == 0:
            # PAGE 0: Controls & Keybindings
            left_controls = [
                ("Move / Walk", "W, A, S, D"),
                ("Sprint Movement", "Hold Left Shift"),
                ("Dodge Roll (I-Frames)", "Spacebar"),
                ("Melee Attack", "Left Click or J"),
                ("Shield Block / Parry", "Right Click or K"),
                ("Valorant Spells / Skills", "Q, E, C, X"),
                ("Quick Item Consumables", "Hotbar Keys 1, 2, 3, 4"),
                ("Skip Dialogue Text", "Spacebar, F, Enter"),
                ("Interaction", "Press [F] (NPCs, Chests, Portals)")
            ]
            right_controls = [
                ("Backpack (Sort: [R])", "Toggle [I]"),
                ("Character Attributes", "Toggle [V]"),
                ("Quest & Alert History", "Toggle [N]"),
                ("Crafting Forge", "Toggle [G]"),
                ("World Map & Log", "Toggle [R]"),
                ("Radar Minimap", "Toggle [M]"),
                ("HUD Mode (Full/Min/Hide)", "Press [H]"),
                ("Town Return Recall", "Channel [T] (3s)"),
                ("Pause / Settings / Save", "Press [ESC]")
            ]

            col_w = 350
            left_x = tx + 28
            right_x = tx + tw // 2 + 16

            c1_hdr = self.fonts["medium"].render("Combat & Movement Controls", True, (200, 220, 255))
            c2_hdr = self.fonts["medium"].render("Menus & System Shortcuts", True, (200, 220, 255))
            surface.blit(c1_hdr, (left_x, content_y))
            surface.blit(c2_hdr, (right_x, content_y))

            pygame.draw.line(surface, (50, 60, 80), (tx + tw // 2, content_y), (tx + tw // 2, ty + th - 55), 1)

            start_y = content_y + 24
            for idx, (action, bind) in enumerate(left_controls):
                curr_y = start_y + idx * 36
                act_lbl = self.fonts["small"].render(action, True, COLOR_WHITE)
                bind_lbl = self.fonts["small"].render(bind, True, COLOR_UI_HIGHLIGHT)
                surface.blit(act_lbl, (left_x, curr_y))
                surface.blit(bind_lbl, (left_x, curr_y + 14))
                if idx < len(left_controls) - 1:
                    pygame.draw.line(surface, (40, 45, 55), (left_x, curr_y + 32), (left_x + col_w, curr_y + 32), 1)

            for idx, (action, bind) in enumerate(right_controls):
                curr_y = start_y + idx * 36
                act_lbl = self.fonts["small"].render(action, True, COLOR_WHITE)
                bind_lbl = self.fonts["small"].render(bind, True, COLOR_UI_HIGHLIGHT)
                surface.blit(act_lbl, (right_x, curr_y))
                surface.blit(bind_lbl, (right_x + col_w - bind_lbl.get_width(), curr_y))
                if idx < len(right_controls) - 1:
                    pygame.draw.line(surface, (40, 45, 55), (right_x, curr_y + 28), (right_x + col_w, curr_y + 28), 1)

        elif curr_page == 1:
            # PAGE 1: Combat & Parry Mechanics
            sections = [
                ("1. Poise & Break Stagger System", [
                    "• Enemies have a yellow Poise bar under their HP. Poise regenerates over time.",
                    "• Heavy weapons (Hammers/Axes) deal high poise damage; daggers deal fast light poise damage.",
                    "• Breaking poise triggers [STAGGERED!] — freezing enemy movement (1.5s mob / 2.0s elite / 3.0s boss).",
                    "• All attacks against staggered enemies deal 1.75x bonus damage!"
                ]),
                ("2. Timed Shield Parry & Animation Canceling", [
                    "• Raising your shield (Right-Click) within 0.2s of an incoming strike triggers a PERFECT PARRY.",
                    "• Perfect Parry negates 100% damage, triggers [PARRY!], and instantly breaks the attacker's poise.",
                    "• Press Spacebar during attack recovery to cancel animation into an invincible Dodge Roll (I-Frames)."
                ]),
                ("3. Elemental Reactions", [
                    "• Combine elements for extra damage: Fire + Oil = Ignite DOT | Ice + Wet = Freeze Stun | Lightning + Wet = Overload AOE."
                ])
            ]
            cy_pos = content_y
            for sec_title, lines in sections:
                hdr_s = self.fonts["medium"].render(sec_title, True, (255, 215, 0))
                surface.blit(hdr_s, (tx + 28, cy_pos))
                cy_pos += 22
                for line in lines:
                    line_s = self.fonts["small"].render(line, True, (220, 230, 245))
                    surface.blit(line_s, (tx + 36, cy_pos))
                    cy_pos += 18
                cy_pos += 8

        elif curr_page == 2:
            # PAGE 2: Fast Travel & Bounty System
            sections = [
                ("1. Ancient Waypoint Crystals & Fast Travel", [
                    "• Ornate Waypoint Obelisks are located in major regions (Village, Forest, Lake, Cave, Mountain, Ruins).",
                    "• Approach an obelisk and press [F] to permanently activate its waypoint.",
                    "• Fast Travel via Minimap: Click any activated Cyan Diamond on the Minimap radar (M key).",
                    "• Fast Travel via World Map: Open Exploration Log (R key), select an activated region, and click [★ Fast Travel].",
                    "• Town Return Recall: Press [T] anywhere to channel a 3.0s teleport back to Asterra Village (cancels on move/damage).",
                    "• (Fast travel is disabled during active combat and inside subterranean Crypt depths)."
                ]),
                ("2. Village Notice Board Bounties", [
                    "• Visit the Town Notice Board in Asterra Haven Village to accept kill & gather contracts.",
                    "• Bounties reward Gold and XP scaled to your character level.",
                    "• Track up to 3 bounties simultaneously. Upon completion, return to the Town Board and click [TURN IN]."
                ])
            ]
            cy_pos = content_y
            for sec_title, lines in sections:
                hdr_s = self.fonts["medium"].render(sec_title, True, (0, 220, 255))
                surface.blit(hdr_s, (tx + 28, cy_pos))
                cy_pos += 22
                for line in lines:
                    line_s = self.fonts["small"].render(line, True, (220, 230, 245))
                    surface.blit(line_s, (tx + 36, cy_pos))
                    cy_pos += 20
                cy_pos += 12

        elif curr_page == 3:
            # PAGE 3: Upgrades, Loot & Runes
            sections = [
                ("1. Interactive Settlement Construction", [
                    "• Speak with Blacksmith Dennis or visit the Town Board to upgrade village facilities (Level 1 to 3).",
                    "• Upgrading Blacksmith, Apothecary, and Market unlocks advanced crafting recipes and shop discounts.",
                    "• High-tier items (Iron Aegis, Asterra Sword, Blue Potion) require specific facility levels to forge."
                ]),
                ("2. ARPG Loot Affixes, Auto-Loot & Gear Comparison", [
                    "• Auto-Loot Vacuum: Dropped loot within 28px of your hero is automatically absorbed into your bag without stopping.",
                    "• Gear Comparison: Hovering over equipment shows side-by-side net stat differences (+gain / -drop) vs equipped items.",
                    "• Equipment drops with Rarity tiers (Common, Uncommon, Rare, Epic, Legendary) and stat Affixes.",
                    "• Gear with open sockets can be socketed with Runes (Rune of Fire, Rune of Vitality, Rune of Shielding)."
                ])
            ]
            cy_pos = content_y
            for sec_title, lines in sections:
                hdr_s = self.fonts["medium"].render(sec_title, True, (255, 180, 60))
                surface.blit(hdr_s, (tx + 28, cy_pos))
                cy_pos += 22
                for line in lines:
                    line_s = self.fonts["small"].render(line, True, (220, 230, 245))
                    surface.blit(line_s, (tx + 36, cy_pos))
                    cy_pos += 20
                cy_pos += 12

        elif curr_page == 4:
            # PAGE 4: Time, Weather & Tides
            sections = [
                ("1. Day-Night Cycle & Weather", [
                    "The in-game clock runs 0:00-24:00 (1 full day = 300 real seconds).",
                    "Dawn 5:00-6:30, Day 6:30-18:00, Dusk 18:00-19:30, Night 19:30-5:00.",
                    "Weather rotates: Clear, Rain, Snow, Fog, Autumn Leaves, Temporal Rift.",
                    "Night reduces visibility; your hero carries a radial light aura."
                ]),
                ("2. Sunken Mire Tide Cycle", [
                    "00:00 - 06:00  High Tide (Flooded, toxic water, -25% speed)",
                    "06:00 - 09:00  Falling Tide (Waters recede gradually)",
                    "09:00 - 15:00  Low Tide (Passages dry & fully accessible)",
                    "15:00 - 18:00  Rising Tide (Waters begin to swell)",
                    "18:00 - 24:00  High Tide (Flooded again)",
                    "Waterstrider Elixir negates speed penalty. Overcharging the",
                    "Mire Leyline Node locks permanent Low Tide in the region."
                ])
            ]
            cy_pos = content_y
            for sec_title, lines in sections:
                hdr_s = self.fonts["medium"].render(sec_title, True, (120, 200, 255))
                surface.blit(hdr_s, (tx + 28, cy_pos))
                cy_pos += 22
                for line in lines:
                    line_s = self.fonts["small"].render(line, True, (220, 230, 245))
                    surface.blit(line_s, (tx + 36, cy_pos))
                    cy_pos += 18
                cy_pos += 8

        elif curr_page == 5:
            # PAGE 5: Nemesis & Vendetta Siege
            sections = [
                ("1. Nemesis System", [
                    "When you die, the enemy that killed you becomes a Nemesis Captain.",
                    "Captains gain unique traits, strengths, and weaknesses each promotion.",
                    "Defeated Captains may return stronger with grudge-fueled abilities.",
                    "Captains prowl autonomously, relocating between regions over time."
                ]),
                ("2. Vendetta Siege Defense", [
                    "After 2+ promotions, a Captain may launch a Vendetta Siege on the Village.",
                    "Warning: HUD alert flashes 1 day before the siege begins.",
                    "Defend Asterra Haven by eliminating all siege waves within the time limit.",
                    "Victory = Captain eliminated permanently + prestige title earned.",
                    "Defeat = Captain promoted further + village infrastructure damage."
                ])
            ]
            cy_pos = content_y
            for sec_title, lines in sections:
                hdr_s = self.fonts["medium"].render(sec_title, True, (255, 80, 80))
                surface.blit(hdr_s, (tx + 28, cy_pos))
                cy_pos += 22
                for line in lines:
                    line_s = self.fonts["small"].render(line, True, (220, 230, 245))
                    surface.blit(line_s, (tx + 36, cy_pos))
                    cy_pos += 18
                cy_pos += 8

        elif curr_page == 6:
            # PAGE 6: Companions
            sections = [
                ("1. Recruitment & Tactical Modes", [
                    "3 recruitable companions: Ranger Faye (DPS), Scholar Mira (Heal),",
                    "  and Guardian Kai (Tank). Speak to them in the Village to recruit.",
                    "Set Tactical Mode: [Attack] = aggressive DPS, [Defend] = tanking,",
                    "  [Heal] = support healing. Switch modes anytime via companion menu."
                ]),
                ("2. Autonomous Expeditions", [
                    "Send idle companions on multi-day resource expeditions to any zone.",
                    "Expeditions yield Gold, Items, and Companion XP on completion.",
                    "Higher danger zones = better loot but companion may take damage.",
                    "Companions heal naturally when idle and not on an expedition."
                ])
            ]
            cy_pos = content_y
            for sec_title, lines in sections:
                hdr_s = self.fonts["medium"].render(sec_title, True, (100, 255, 180))
                surface.blit(hdr_s, (tx + 28, cy_pos))
                cy_pos += 22
                for line in lines:
                    line_s = self.fonts["small"].render(line, True, (220, 230, 245))
                    surface.blit(line_s, (tx + 36, cy_pos))
                    cy_pos += 18
                cy_pos += 8

        elif curr_page == 7:
            # PAGE 7: Ancestral Soul Pacts
            sections = [
                ("1. Pact Altars & Effects", [
                    "Void Nexus (Crypt/Dungeon): +40-65% attack reach, +20% crit, 1.2x mana.",
                    "Titan Lith (Cave): +30 DEF, poise immunity, -10% speed, 1.5x stamina.",
                    "Solar Flame (Ruins): +25% spell damage, HP regen, -15% max HP.",
                    "Only one pact active at a time. Binding a new pact replaces the old."
                ]),
                ("2. Pact Tiers, Consequence Modal & Purification", [
                    "Altar Consequence Modal: Interacting displays full benefits & penalties before binding.",
                    "Pacts gain tiers (1 > 2 > 3) through combat kills while bound.",
                    "Higher tiers strengthen both benefits AND drawbacks proportionally.",
                    "Purification Ritual: Visit the Sanctuary Altar in the Village plaza.",
                    "Cleansing costs gold and removes the active pact permanently."
                ])
            ]
            cy_pos = content_y
            for sec_title, lines in sections:
                hdr_s = self.fonts["medium"].render(sec_title, True, (200, 100, 255))
                surface.blit(hdr_s, (tx + 28, cy_pos))
                cy_pos += 22
                for line in lines:
                    line_s = self.fonts["small"].render(line, True, (220, 230, 245))
                    surface.blit(line_s, (tx + 36, cy_pos))
                    cy_pos += 18
                cy_pos += 8

        elif curr_page == 8:
            # PAGE 8: Conspiracy & Outposts
            sections = [
                ("1. Doomsday Conspiracy", [
                    "A hidden Syndicate raises Influence (0-100%) over 30 in-game days.",
                    "If Influence hits 100% or Day 30 passes, a Doomsday Coup triggers.",
                    "Lower Influence: neutralize suspects, prevent sabotage, exorcise NPCs.",
                    "Monitor the COUP countdown badge on your HUD at all times."
                ]),
                ("2. Frontier Outposts & Caravans", [
                    "Build outposts (200g) at strategic map locations for daily toll income.",
                    "Upgrade outposts Lvl 1>2>3 for higher tolls (10g > 25g > 50g/day).",
                    "One-Click Dividends: Use [💎 Claim All] at Guild Warehouse to collect tolls in 1 click.",
                    "Dispatch trade caravans between outposts to deliver cargo and boost prosperity."
                ])
            ]
            cy_pos = content_y
            for sec_title, lines in sections:
                hdr_s = self.fonts["medium"].render(sec_title, True, (255, 160, 40))
                surface.blit(hdr_s, (tx + 28, cy_pos))
                cy_pos += 22
                for line in lines:
                    line_s = self.fonts["small"].render(line, True, (220, 230, 245))
                    surface.blit(line_s, (tx + 36, cy_pos))
                    cy_pos += 18
                cy_pos += 8

        elif curr_page == 9:
            # PAGE 9: Cataclysm Epochs & Monopoly
            sections = [
                ("1. Cataclysm Epochs", [
                    "The world cycles through 4 eras: Verdant (normal), Scorched (lava/ash),",
                    "  Glacial (ice/snow), and Withered (dead terrain).",
                    "Scorched: lava tiles deal contact damage. Glacial: ice tiles cause sliding.",
                    "Epochs shift every ~30 in-game days. Weather and terrain mutate globally."
                ]),
                ("2. Continental Monopoly", [
                    "Purchase commodity Concession Deeds (500g) to control trade routes.",
                    "Stockpile resources (30+ iron ore) to trigger Hoarding (2.5x prices).",
                    "Deposit gold in the Vault for daily interest. Manage faction embargoes.",
                    "Risk: hoarding triggers faction hostility and supply chain disruptions."
                ])
            ]
            cy_pos = content_y
            for sec_title, lines in sections:
                hdr_s = self.fonts["medium"].render(sec_title, True, (160, 220, 255))
                surface.blit(hdr_s, (tx + 28, cy_pos))
                cy_pos += 22
                for line in lines:
                    line_s = self.fonts["small"].render(line, True, (220, 230, 245))
                    surface.blit(line_s, (tx + 36, cy_pos))
                    cy_pos += 18
                cy_pos += 8

        elif curr_page == 10:
            # PAGE 10: Dungeon Architect & Chrono-Echoes
            sections = [
                ("1. Dungeon Architect", [
                    "In the Crypt, find and claim the Dungeon Core to unlock sovereignty.",
                    "Place traps (spike, fire, frost) at chokepoints to defend against raids.",
                    "Capture weakened monsters and station them as dungeon guardians.",
                    "Invasions trigger periodically -- defend your core or lose floors!"
                ]),
                ("2. Chrono-Echoes & Time Rewind", [
                    "Obtain the Chrono-Weaver Hourglass relic to manipulate time.",
                    "Activate to rewind the world state by 3 in-game days.",
                    "Warning: rewind spawns a Chrono-Doppelganger (shadow of your past self).",
                    "Temporal Fractures appear at rewind sites, distorting local weather.",
                    "Defeat the Aeon Sentinel boss to mend the temporal fabric permanently."
                ])
            ]
            cy_pos = content_y
            for sec_title, lines in sections:
                hdr_s = self.fonts["medium"].render(sec_title, True, (255, 200, 100))
                surface.blit(hdr_s, (tx + 28, cy_pos))
                cy_pos += 22
                for line in lines:
                    line_s = self.fonts["small"].render(line, True, (220, 230, 245))
                    surface.blit(line_s, (tx + 36, cy_pos))
                    cy_pos += 18
                cy_pos += 8

        elif curr_page == 11:
            # PAGE 11: Tips & Strategies
            sections = [
                ("1. Recommended Progression Order", [
                    "Start: Combat basics > explore Village NPCs > unlock Fast Travel.",
                    "Level 3-5: Recruit your first Companion and start expeditions.",
                    "Level 5-8: Bind your first Soul Pact and explore the Crypt dungeon.",
                    "Level 8+: Engage Nemesis captains, build outposts, manage economy."
                ]),
                ("2. Essential Tips", [
                    "Safe Zones: Watch top HUD for [🛡️ Safe [ESC]] to know where saving is permitted vs [⚔️ Hostile Zone].",
                    "Off-Screen Danger: Watch pulsing red skull chevrons on screen edges pointing toward active off-screen Bosses.",
                    "Alert History: Review missed world announcements anytime via [🔔 Alert History] in Quest Journal [N].",
                    "HUD Declutter: Press [H] to toggle between full HUD, minimal floating bars, and hidden cinematic view.",
                    "Perfect Parry (block within 0.2s) is the strongest defensive tool.",
                    "Keep Waterstrider Elixirs stocked before entering the Sunken Mire."
                ])
            ]
            cy_pos = content_y
            for sec_title, lines in sections:
                hdr_s = self.fonts["medium"].render(sec_title, True, (180, 255, 180))
                surface.blit(hdr_s, (tx + 28, cy_pos))
                cy_pos += 22
                for line in lines:
                    line_s = self.fonts["small"].render(line, True, (220, 230, 245))
                    surface.blit(line_s, (tx + 36, cy_pos))
                    cy_pos += 18
                cy_pos += 8

        # --- Footer Navigation Bar ---
        pygame.draw.line(surface, (60, 70, 90), (tx + 24, ty + th - 44), (tx + tw - 24, ty + th - 44), 1)

        # Prev / Next buttons
        btn_w, btn_h = 100, 26
        prev_rect = pygame.Rect(tx + 28, ty + th - 38, btn_w, btn_h)
        next_rect = pygame.Rect(tx + tw - 28 - btn_w, ty + th - 38, btn_w, btn_h)

        is_prev_hover = prev_rect.collidepoint(mouse_pos)
        is_next_hover = next_rect.collidepoint(mouse_pos)

        pygame.draw.rect(surface, (50, 70, 95) if is_prev_hover else (30, 40, 55), prev_rect, border_radius=4)
        pygame.draw.rect(surface, (0, 180, 216), prev_rect, 1, border_radius=4)
        p_txt = self.fonts["small"].render("< Prev", True, COLOR_WHITE)
        surface.blit(p_txt, (prev_rect.centerx - p_txt.get_width() // 2, prev_rect.centery - p_txt.get_height() // 2))

        pygame.draw.rect(surface, (50, 70, 95) if is_next_hover else (30, 40, 55), next_rect, border_radius=4)
        pygame.draw.rect(surface, (0, 180, 216), next_rect, 1, border_radius=4)
        n_txt = self.fonts["small"].render("Next >", True, COLOR_WHITE)
        surface.blit(n_txt, (next_rect.centerx - n_txt.get_width() // 2, next_rect.centery - n_txt.get_height() // 2))

        hint_str = f"Page {curr_page + 1} of {len(tabs)}  |  Press [WASD / Arrows] to switch  |  [ESC/Enter] to Exit"
        footer = self.fonts["small"].render(hint_str, True, COLOR_GRAY)
        surface.blit(footer, (tx + tw // 2 - footer.get_width() // 2, ty + th - 32))

    def draw_pause_menu(self, surface: pygame.Surface, game: Any = None) -> None:
        """Translucent pause dialogue panel supporting slot selector, management, and renaming."""
        # Tint back layer
        dim = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        dim.fill((5, 5, 10, 150))
        surface.blit(dim, (0, 0))

        state = self.pause_menu_state

        # 1. Main Pause Menu State
        if state == "main":
            px = SCREEN_WIDTH // 2 - 160
            py = SCREEN_HEIGHT // 2 - 215
            pw, ph = 320, 430

            box = pygame.Rect(px, py, pw, ph)
            pygame.draw.rect(surface, COLOR_UI_BG, box, border_radius=8)
            pygame.draw.rect(surface, COLOR_UI_BORDER, box, 2, border_radius=8)

            p_txt = self.fonts["large"].render("GAME PAUSED", True, COLOR_UI_HIGHLIGHT)
            surface.blit(p_txt, (px + 160 - p_txt.get_width() // 2, py + 18))

            # Subtle version badge in top right of pause dialog
            v_txt = self.fonts["tiny"].render(GAME_VERSION, True, (100, 110, 130))
            surface.blit(v_txt, (px + pw - v_txt.get_width() - 12, py + 12))

            can_save = True
            if game and hasattr(game, "is_save_allowed"):
                can_save, _ = game.is_save_allowed()

            for idx, opt in enumerate(self.pause_options):
                bx = px + 30
                by = py + 62 + idx * 56

                option_box = pygame.Rect(bx, by, 260, 42)
                is_hover = (idx == self.pause_select_idx)

                is_disabled_save = (opt == "Save Game" and not can_save)

                if is_disabled_save:
                    bg_c = (35, 38, 48) if not is_hover else (45, 48, 58)
                    text_c = COLOR_DARK_GRAY
                    opt_display = "Save Game [UNSAFE]"
                else:
                    bg_c = COLOR_UI_HIGHLIGHT if is_hover else COLOR_DARK_GRAY
                    text_c = COLOR_BLACK if is_hover else COLOR_WHITE
                    opt_display = opt

                pygame.draw.rect(surface, bg_c, option_box, border_radius=4)
                pygame.draw.rect(surface, COLOR_UI_BORDER if not is_disabled_save else (45, 50, 60), option_box, 1, border_radius=4)

                lbl = self.fonts["medium"].render(opt_display, True, text_c)
                surface.blit(lbl, (bx + 130 - lbl.get_width() // 2, by + 21 - lbl.get_height() // 2))

        # 2. Save / Load Slots Selector State
        elif state in ["save_slots", "load_slots"]:
            px = SCREEN_WIDTH // 2 - 250
            py = SCREEN_HEIGHT // 2 - 220
            pw, ph = 500, 410

            box = pygame.Rect(px, py, pw, ph)
            pygame.draw.rect(surface, COLOR_UI_BG, box, border_radius=8)
            pygame.draw.rect(surface, COLOR_UI_BORDER, box, 2, border_radius=8)

            title_text = "SAVE PROFILE SLOT" if state == "save_slots" else "LOAD PROFILE SLOT"
            p_txt = self.fonts["large"].render(title_text, True, COLOR_UI_HIGHLIGHT)
            surface.blit(p_txt, (px + 250 - p_txt.get_width() // 2, py + 20))

            # Slots (1-3)
            for idx in range(3):
                bx = px + 30
                by = py + 68 + idx * 82

                option_box = pygame.Rect(bx, by, 440, 72)
                is_hover = (idx == self.pause_select_idx)

                bg_c = COLOR_UI_BG[:3] if not is_hover else (30, 35, 45)
                border_c = COLOR_UI_HIGHLIGHT if is_hover else COLOR_UI_BORDER

                pygame.draw.rect(surface, bg_c, option_box, border_radius=6)
                pygame.draw.rect(surface, border_c, option_box, 1 if not is_hover else 2, border_radius=6)

                meta = self.slots_meta.get(idx + 1, {"exists": False})
                if meta["exists"]:
                    # Slot name
                    name_lbl = self.fonts["large"].render(meta["slot_name"], True, COLOR_UI_HIGHLIGHT if is_hover else COLOR_WHITE)
                    surface.blit(name_lbl, (bx + 16, by + 10))

                    # Stats info
                    stats_lbl = self.fonts["small"].render(f"Lvl {meta['level']}  •  {meta['gold']}g", True, COLOR_LIGHT_GRAY)
                    surface.blit(stats_lbl, (bx + 16, by + 46))

                    # Map location
                    map_lbl = self.fonts["medium"].render(meta["map"], True, COLOR_WHITE)
                    surface.blit(map_lbl, (bx + 424 - map_lbl.get_width(), by + 12))

                    # Timestamp
                    date_lbl = self.fonts["small"].render(meta["date"], True, COLOR_GRAY)
                    surface.blit(date_lbl, (bx + 424 - date_lbl.get_width(), by + 46))
                else:
                    empty_lbl = self.fonts["medium"].render(f"Slot {idx + 1} - [EMPTY PROFILE]", True, COLOR_GRAY)
                    surface.blit(empty_lbl, (bx + 220 - empty_lbl.get_width() // 2, by + 36 - empty_lbl.get_height() // 2))

            # Back button (idx == 3)
            bx = px + 30
            by = py + 326
            back_box = pygame.Rect(bx, by, 440, 40)
            is_hover = (self.pause_select_idx == 3)
            bg_c = COLOR_UI_HIGHLIGHT if is_hover else COLOR_DARK_GRAY
            text_c = COLOR_BLACK if is_hover else COLOR_WHITE

            pygame.draw.rect(surface, bg_c, back_box, border_radius=4)
            pygame.draw.rect(surface, COLOR_UI_BORDER, back_box, 1, border_radius=4)

            lbl = self.fonts["medium"].render("Cancel", True, text_c)
            surface.blit(lbl, (bx + 220 - lbl.get_width() // 2, by + 20 - lbl.get_height() // 2))

        # 3. Actions Panel for selected slot
        elif state == "slot_actions":
            px = SCREEN_WIDTH // 2 - 200
            py = SCREEN_HEIGHT // 2 - 200
            pw, ph = 400, 400

            box = pygame.Rect(px, py, pw, ph)
            pygame.draw.rect(surface, COLOR_UI_BG, box, border_radius=8)
            pygame.draw.rect(surface, COLOR_UI_BORDER, box, 2, border_radius=8)

            p_txt = self.fonts["large"].render(f"SLOT {self.selected_slot_idx + 1} ACTIONS", True, COLOR_UI_HIGHLIGHT)
            surface.blit(p_txt, (px + 200 - p_txt.get_width() // 2, py + 20))

            # Draw small slot status info box
            sbx = px + 30
            sby = py + 60
            sbox = pygame.Rect(sbx, sby, 340, 56)
            pygame.draw.rect(surface, (20, 20, 25), sbox, border_radius=4)
            pygame.draw.rect(surface, COLOR_UI_BORDER, sbox, 1, border_radius=4)

            meta = self.slots_meta.get(self.selected_slot_idx + 1, {"exists": False})
            if meta["exists"]:
                lbl1 = self.fonts["medium"].render(meta["slot_name"], True, COLOR_WHITE)
                lbl2 = self.fonts["small"].render(f"Lvl {meta['level']}  •  {meta['gold']}g  •  {meta['map']}", True, COLOR_LIGHT_GRAY)
                surface.blit(lbl1, (sbx + 12, sby + 8))
                surface.blit(lbl2, (sbx + 12, sby + 32))
            else:
                lbl1 = self.fonts["medium"].render("[Empty Profile Slot]", True, COLOR_GRAY)
                surface.blit(lbl1, (sbx + 12, sby + 18))

            # Determine dynamic actions
            opts = self.pause_slot_actions


            # Draw action buttons
            for idx, opt in enumerate(opts):
                bx = px + 30
                by = py + 130 + idx * 42

                option_box = pygame.Rect(bx, by, 340, 34)
                is_hover = (idx == self.pause_select_idx)

                # Check for disabled options
                is_disabled = (not meta["exists"] and opt in ["Export Backup", "Rename Profile", "Delete Save", "Load Profile"])

                if is_disabled:
                    bg_c = (25, 25, 25)
                    text_c = COLOR_DARK_GRAY
                else:
                    bg_c = COLOR_UI_HIGHLIGHT if is_hover else COLOR_DARK_GRAY
                    text_c = COLOR_BLACK if is_hover else COLOR_WHITE

                pygame.draw.rect(surface, bg_c, option_box, border_radius=4)
                pygame.draw.rect(surface, COLOR_UI_BORDER if not is_disabled else (35, 35, 35), option_box, 1, border_radius=4)

                lbl = self.fonts["medium"].render(opt, True, text_c)
                surface.blit(lbl, (bx + 170 - lbl.get_width() // 2, by + 17 - lbl.get_height() // 2))



        # 4. Text Input field for Renaming
        elif state == "rename_input":
            px = SCREEN_WIDTH // 2 - 200
            py = SCREEN_HEIGHT // 2 - 110
            pw, ph = 400, 220

            box = pygame.Rect(px, py, pw, ph)
            pygame.draw.rect(surface, COLOR_UI_BG, box, border_radius=8)
            pygame.draw.rect(surface, COLOR_UI_BORDER, box, 2, border_radius=8)

            p_txt = self.fonts["large"].render("RENAME PROFILE", True, COLOR_UI_HIGHLIGHT)
            surface.blit(p_txt, (px + 200 - p_txt.get_width() // 2, py + 24))

            # Prompt label
            lbl_prompt = self.fonts["medium"].render("Enter profile name:", True, COLOR_WHITE)
            surface.blit(lbl_prompt, (px + 30, py + 68))

            # Text input field box
            ibx = px + 30
            iby = py + 98
            ibox = pygame.Rect(ibx, iby, 340, 44)
            pygame.draw.rect(surface, (10, 10, 15), ibox, border_radius=4)
            pygame.draw.rect(surface, COLOR_UI_HIGHLIGHT, ibox, 1, border_radius=4)

            # Draw text with flashing cursor
            cursor = "|" if int(pygame.time.get_ticks() / 400) % 2 == 0 else ""
            display_txt = self.rename_input_text + cursor
            lbl_txt = self.fonts["large"].render(display_txt, True, COLOR_WHITE)
            surface.blit(lbl_txt, (ibx + 12, iby + 22 - lbl_txt.get_height() // 2))

            # Help instruction hint
            lbl_hint = self.fonts["small"].render("Press [ENTER] to Save  •  [ESC] to Cancel", True, COLOR_GRAY)
            surface.blit(lbl_hint, (px + 200 - lbl_hint.get_width() // 2, py + 168))

    def draw_game_over(self, surface: pygame.Surface) -> None:
        """Dark red atmospheric game over screen with Respawn vs Reload options."""
        surface.fill((24, 4, 6))

        lbl = self.fonts["title"].render("YOU PERISHED", True, COLOR_RED)

        opt_respawn = self.fonts["medium"].render("[R] Respawn (-25% XP, -30% Gold, Drop Inventory)", True, (255, 215, 0))
        opt_reload = self.fonts["medium"].render("[SPACE] Reload Last Save", True, (220, 220, 220))
        opt_menu = self.fonts["small"].render("[ESC] Return to Main Menu", True, (150, 150, 150))

        cx = SCREEN_WIDTH // 2
        cy = SCREEN_HEIGHT // 2

        surface.blit(lbl, (cx - lbl.get_width() // 2, cy - 80))
        surface.blit(opt_respawn, (cx - opt_respawn.get_width() // 2, cy - 10))
        surface.blit(opt_reload, (cx - opt_reload.get_width() // 2, cy + 30))
        surface.blit(opt_menu, (cx - opt_menu.get_width() // 2, cy + 70))

        mythos_txt = self.fonts["small"].render("✨ Mythos Inheritance: Unlocked traits will be passed to your next hero!", True, (255, 215, 0))
        surface.blit(mythos_txt, (cx - mythos_txt.get_width() // 2, cy + 110))

    def draw_victory(self, surface: pygame.Surface) -> None:
        """Triumphant victory splash screen."""
        surface.fill((5, 30, 15))

        lbl = self.fonts["title"].render("VICTORY ACHIEVED!", True, COLOR_GREEN)
        desc = self.fonts["large"].render("Asterra's Core is Purified", True, COLOR_UI_HIGHLIGHT)
        sub = self.fonts["medium"].render("Press [ESC] to return to Main Menu", True, COLOR_WHITE)
        mythos_txt = self.fonts["medium"].render("✨ Mythos Inheritance: Legacy Unlocked (+15% Stats on New Game+)", True, (255, 215, 0))

        surface.blit(lbl, (SCREEN_WIDTH // 2 - lbl.get_width() // 2, SCREEN_HEIGHT // 2 - 80))
        surface.blit(desc, (SCREEN_WIDTH // 2 - desc.get_width() // 2, SCREEN_HEIGHT // 2 - 20))
        surface.blit(sub, (SCREEN_WIDTH // 2 - sub.get_width() // 2, SCREEN_HEIGHT // 2 + 50))
        surface.blit(mythos_txt, (SCREEN_WIDTH // 2 - mythos_txt.get_width() // 2, SCREEN_HEIGHT // 2 + 95))

    def execute_menu_choice(self, idx: int, game: Any) -> None:
        """Executes choice highlighted on Main Menu."""
        game.sound_manager.play_sound("click")
        if idx == 0:  # New Adventure
            game.start_new_game()
            game.game_state = STATE_PLAYING
            game._from_main_menu = False
        elif idx == 1:  # Load Adventure
            self.pause_menu_state = "load_slots"
            self.pause_action_source = "load"
            self.pause_select_idx = 0
            self.refresh_slots_metadata()
            game._from_main_menu = True
            game.game_state = STATE_PAUSED
        elif idx == 2:  # Tutorial
            game.game_state = STATE_TUTORIAL
        elif idx == 3:  # Settings
            game.game_state = STATE_SETTINGS
            self.settings_select_idx = 0
        elif idx == 4:  # Quit
            pygame.quit()
            import sys
            sys.exit()

    def execute_pause_choice(self, idx: int, game: Any) -> None:
        """Executes choice highlighted on Pause Menu supporting slots and management."""
        game.sound_manager.play_sound("click")

        # 1. Main Pause options
        if self.pause_menu_state == "main":
            if idx == 0:
                # Resume
                game.game_state = STATE_PLAYING
                if hasattr(game, "resume_map_music"):
                    game.resume_map_music()
            elif idx == 1:
                # Save options safety check
                can_save, reason = game.is_save_allowed()
                if not can_save:
                    game.sound_manager.play_sound("error")
                    self.show_banner(reason, color=(255, 75, 75), duration=3.5)
                    return

                self.pause_action_source = "save"
                self.pause_menu_state = "save_slots"
                self.pause_select_idx = 0
                self.refresh_slots_metadata()

            elif idx == 2:
                # Load options
                self.pause_action_source = "load"
                self.pause_menu_state = "load_slots"
                self.pause_select_idx = 0
                self.refresh_slots_metadata()
            elif idx == 3:
                # Tutorial
                game._from_pause_menu = True
                game.game_state = STATE_TUTORIAL
            elif idx == 4:
                # Settings
                game._from_pause_menu = True
                self.settings_select_idx = 0
                game.game_state = STATE_SETTINGS
            elif idx == 5:
                # Main Menu
                game.sound_manager.stop_music()
                game.game_state = STATE_MENU

        # 2. Save slot list options
        elif self.pause_menu_state == "save_slots":
            if idx in [0, 1, 2]:
                self.selected_slot_idx = idx
                self.pause_menu_state = "slot_actions"
                self.pause_select_idx = 0
            elif idx == 3:
                # Cancel / Back
                self.pause_menu_state = "main"
                self.pause_select_idx = 1

        # 3. Load slot list options
        elif self.pause_menu_state == "load_slots":
            if idx in [0, 1, 2]:
                self.selected_slot_idx = idx
                self.pause_menu_state = "slot_actions"
                self.pause_select_idx = 0
            elif idx == 3:
                # Cancel / Back
                if getattr(game, "_from_main_menu", False):
                    game.game_state = STATE_MENU
                else:
                    self.pause_menu_state = "main"
                    self.pause_select_idx = 2

        # 4. Slot Action options
        elif self.pause_menu_state == "slot_actions":
            meta = self.slots_meta.get(self.selected_slot_idx + 1, {"exists": False})
            opts = self.pause_slot_actions

            # Out of bounds safety check
            if idx >= len(opts):
                return

            action = opts[idx]

            if action in ["Create Save", "Overwrite Save"]:
                can_save, reason = game.is_save_allowed()
                if not can_save:
                    game.sound_manager.play_sound("error")
                    self.show_banner(reason, color=(255, 75, 75), duration=3.5)
                    return

                from rpg.save import SaveSystem
                # Save the game
                SaveSystem.save_game(game.player, game.quest_manager, game.world_manager, slot=self.selected_slot_idx + 1)
                self.refresh_slots_metadata()
                self.pause_menu_state = "main"
                self.pause_select_idx = 1
                game.game_state = STATE_PLAYING

            elif action == "Load Profile":
                from rpg.save import SaveSystem
                # Load the game
                if SaveSystem.load_game(game.player, game.quest_manager, game.world_manager, slot=self.selected_slot_idx + 1):
                    game.game_state = STATE_PLAYING
                    game._from_main_menu = False  # Reset flag so ESC key doesn't exit to title screen!
                self.pause_menu_state = "main"
                self.pause_select_idx = 2
            elif action == "Rename Profile":
                if meta["exists"]:
                    self.pause_menu_state = "rename_input"
                    self.rename_input_text = meta["slot_name"]
            elif action == "Delete Save":
                if meta["exists"]:
                    from rpg.save import SaveSystem
                    SaveSystem.delete_slot(self.selected_slot_idx + 1)
                    self.refresh_slots_metadata()
                    # Go back to slots list
                    self.pause_menu_state = self.pause_action_source + "_slots"
                    self.pause_select_idx = self.selected_slot_idx
            elif action == "Back":
                self.pause_menu_state = self.pause_action_source + "_slots"
                self.pause_select_idx = self.selected_slot_idx
