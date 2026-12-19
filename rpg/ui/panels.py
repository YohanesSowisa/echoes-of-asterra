"""
Echoes of Asterra - UI PanelsMixin
Inventory, character, quests, crafting, shop, exploration and warehouse panels.
"""
import pygame

from typing import Tuple, Any
from rpg.constants import (
    COLOR_BLACK, COLOR_WHITE, COLOR_GRAY, COLOR_DARK_GRAY, COLOR_LIGHT_GRAY, COLOR_RED, COLOR_GREEN, COLOR_YELLOW, COLOR_GOLD, COLOR_UI_BG, COLOR_UI_BORDER, COLOR_UI_HIGHLIGHT, RARITY_COLORS
)
from rpg.settings import SCREEN_WIDTH, SCREEN_HEIGHT
from rpg.items import create_item
from rpg.crafting import CRAFTING_RECIPES, CraftingSystem


class PanelsMixin:
    """Inventory, character, quests, crafting, shop, exploration and warehouse panels."""

    def draw_inventory_panel(self, surface: pygame.Surface, player: Any) -> None:
        """Renders grid backpack item slots."""
        # Panel Coordinates (Left side screen)
        ix, iy = 40, 120
        iw, ih = 340, 380

        box = pygame.Rect(ix, iy, iw, ih)
        pygame.draw.rect(surface, COLOR_UI_BG, box, border_radius=6)
        pygame.draw.rect(surface, COLOR_UI_BORDER, box, 2, border_radius=6)

        # Header title
        hdr = self.fonts["medium"].render("Backpack Inventory", True, COLOR_UI_HIGHLIGHT)
        surface.blit(hdr, (ix + 16, iy + 16))

        # Close button instructions
        cls = self.fonts["small"].render("[I] Close", True, COLOR_GRAY)
        surface.blit(cls, (ix + iw - cls.get_width() - 16, iy + 18))

        # Draw Sort Button
        sort_rect = pygame.Rect(ix + 16, iy + ih - 44, 100, 26)
        pygame.draw.rect(surface, COLOR_DARK_GRAY, sort_rect, border_radius=3)
        pygame.draw.rect(surface, COLOR_UI_BORDER, sort_rect, 1, border_radius=3)
        sort_lbl = self.fonts["small"].render("Sort Slots", True, COLOR_WHITE)
        surface.blit(sort_lbl, (sort_rect.centerx - sort_lbl.get_width() // 2, sort_rect.centery - sort_lbl.get_height() // 2))

        # Draw hint text next to sort button (2 crisp, readable lines)
        h1 = self.fonts["small"].render("[WASD] Select  •  [Enter] Use  •  [R] Sort", True, (140, 220, 255))
        h2 = self.fonts["small"].render("[1-4] Bind Quick-Slot Key", True, COLOR_UI_HIGHLIGHT)
        surface.blit(h1, (ix + 124, iy + ih - 44))
        surface.blit(h2, (ix + 124, iy + ih - 26))

        # Grid specifications
        cols, rows = 6, 4
        slot_sz = 44
        spacing = 8
        grid_start_x = ix + 16
        grid_start_y = iy + 52

        # Draw grid cells
        m_pos = pygame.mouse.get_pos()

        for r in range(rows):
            for c in range(cols):
                idx = r * cols + c
                if idx >= player.inventory.size:
                    break

                sx = grid_start_x + c * (slot_sz + spacing)
                sy = grid_start_y + r * (slot_sz + spacing)

                slot_rect = pygame.Rect(sx, sy, slot_sz, slot_sz)

                # Mouse hover syncs WASD selection cursor
                is_hover = slot_rect.collidepoint(m_pos)
                if is_hover:
                    self.selected_inventory_slot = idx

                is_selected = (idx == self.selected_inventory_slot)
                bg_color = (65, 75, 95) if is_selected else ((50, 52, 62) if is_hover else (35, 37, 45))

                pygame.draw.rect(surface, bg_color, slot_rect, border_radius=4)

                # Draw item if slot populated
                item = player.inventory.slots[idx]
                if item and idx != player.inventory.dragged_slot_idx:
                    # Item procedural icon
                    icon_img = pygame.transform.scale(item.icon, (32, 32))
                    surface.blit(icon_img, (sx + 6, sy + 6))

                    # Highlight slot border by item rarity color
                    rarity_c = RARITY_COLORS.get(item.rarity, COLOR_UI_BORDER)
                    pygame.draw.rect(surface, rarity_c, slot_rect, 2 if not is_selected else 1, border_radius=4)

                    # Draw stack quantity if > 1
                    if item.quantity > 1:
                        qty_txt = self.fonts["small"].render(str(item.quantity), True, COLOR_WHITE)
                        surface.blit(qty_txt, (sx + slot_sz - qty_txt.get_width() - 4, sy + slot_sz - qty_txt.get_height() - 2))

                    # Render quick-slot key badge (e.g. "[1]") if bound to this item
                    if hasattr(player.inventory, "quick_slots"):
                        for s_num, s_name in player.inventory.quick_slots.items():
                            if s_name == item.name:
                                badge = self.fonts["tiny"].render(f"[{s_num}]", True, (255, 215, 0))
                                surface.blit(badge, (sx + 3, sy + 2))
                                break

                    # Cache hovered/selected item for tooltip popup
                    if is_hover or is_selected:
                        self.hovered_item = item
                else:
                    pygame.draw.rect(surface, COLOR_UI_BORDER, slot_rect, 1, border_radius=4)

                # Render active cyan selection cursor box if selected via WASD/Mouse
                if is_selected:
                    pygame.draw.rect(surface, (0, 220, 255), slot_rect, 3, border_radius=4)

                # Store bounds for click registration
                self.slot_rects["inventory"].append((slot_rect, idx))

    def draw_character_panel(self, surface: pygame.Surface, player: Any) -> None:
        """Renders equipment gear sockets, stats listings, and tabbed faction/NPC standings/town dashboard."""
        # Panel Coordinates (Centered)
        cw, ch = 680, 460
        cx = (SCREEN_WIDTH - cw) // 2
        cy = (SCREEN_HEIGHT - ch) // 2

        box = pygame.Rect(cx, cy, cw, ch)
        pygame.draw.rect(surface, COLOR_UI_BG, box, border_radius=6)
        pygame.draw.rect(surface, COLOR_UI_BORDER, box, 2, border_radius=6)

        # Header Title
        game_ref = getattr(player, "game", None)
        active_title = getattr(getattr(game_ref, "reputation_manager", None), "active_title", "The Wanderer") if game_ref else "The Wanderer"
        hdr = self.fonts["medium"].render(f"Hero Attributes  •  Title: {active_title}", True, COLOR_UI_HIGHLIGHT)
        surface.blit(hdr, (cx + 16, cy + 16))

        earned_titles = sorted(getattr(player, "titles", set()))
        if earned_titles:
            titles_line = "Earned: " + " · ".join(earned_titles)
            max_w = cw - 32
            if self.fonts["tiny"].size(titles_line)[0] > max_w:
                while titles_line and self.fonts["tiny"].size(titles_line + "...")[0] > max_w:
                    titles_line = titles_line[:-1]
                titles_line = titles_line.rstrip(" ·") + "..."
            titles_txt = self.fonts["tiny"].render(titles_line, True, COLOR_GOLD)
            surface.blit(titles_txt, (cx + 16, cy + 38))

        # Close label & Nav hint
        cls = self.fonts["small"].render("[1-6/Tab] Tabs | [V] Close", True, COLOR_GRAY)
        surface.blit(cls, (cx + cw - cls.get_width() - 16, cy + 18))

        # Draw Equipment Slots
        eq_slots = list(player.equipment.slots.keys())
        slot_sz = 40
        grid_x = cx + 16
        grid_y = cy + 52

        m_pos = pygame.mouse.get_pos()

        for idx, slot_type in enumerate(eq_slots):
            sy = grid_y + idx * 44
            slot_rect = pygame.Rect(grid_x, sy, slot_sz, slot_sz)

            # Hover check
            is_hover = slot_rect.collidepoint(m_pos)
            bg_color = (60, 62, 72) if is_hover else (35, 37, 45)
            pygame.draw.rect(surface, bg_color, slot_rect, border_radius=4)
            pygame.draw.rect(surface, COLOR_UI_BORDER, slot_rect, 1, border_radius=4)

            # Label
            abbr = slot_type[:3].upper()
            lbl = self.fonts["small"].render(abbr, True, COLOR_GRAY)
            surface.blit(lbl, (grid_x + slot_sz + 6, sy + 12))

            # Spun equipped item if active
            equipped_item = player.equipment.slots[slot_type]
            if equipped_item:
                icon_img = pygame.transform.scale(equipped_item.icon, (28, 28))
                surface.blit(icon_img, (grid_x + 6, sy + 6))

                # Color borders by rarity
                rarity_c = RARITY_COLORS.get(equipped_item.rarity, COLOR_UI_BORDER)
                pygame.draw.rect(surface, rarity_c, slot_rect, 2, border_radius=4)

                # Tooltip query hover
                if is_hover:
                    self.hovered_item = equipped_item

            # Cache coordinate rect for click unequip checks
            self.slot_rects["equipment"].append((slot_rect, slot_type))

        # Draw character attributes listings (Middle section of panel)
        stat_x = cx + 140
        stat_y = cy + 52

        stats = [
            ("Base Melee ATK", player.atk),
            ("Physical DEF", player.defense),
            ("Spell Power", player.magic),
            ("Speed Rating", f"{player.speed:.1f}"),
            ("Critical Strike", f"{player.crit_chance}%"),
            ("Maximum HP", player.max_hp),
            ("Maximum Mana", player.max_mana)
        ]

        for idx, (label, val) in enumerate(stats):
            y_pos = stat_y + idx * 36
            lbl = self.fonts["small"].render(label, True, COLOR_GRAY)
            val_lbl = self.fonts["medium"].render(str(val), True, COLOR_WHITE)
            surface.blit(lbl, (stat_x, y_pos))
            surface.blit(val_lbl, (stat_x, y_pos + 12))

        # Draw active Soul Pact Badge
        if game_ref and hasattr(game_ref, "pact_manager") and game_ref.pact_manager:
            pact = game_ref.pact_manager.get_active_pact()
            if pact:
                pm = game_ref.pact_manager
                p_tier = pm.state.pact_tier
                t_name = pm.get_pact_tier_name()
                pact_badge_y = stat_y + 256
                pact_box = pygame.Rect(stat_x - 4, pact_badge_y, 144, 76)
                if pact.pact_id == "void":
                    pact_col = (140, 50, 220)
                elif pact.pact_id == "solar":
                    pact_col = (255, 215, 50)
                else:
                    pact_col = (240, 160, 30)
                pygame.draw.rect(surface, (25, 20, 35), pact_box, border_radius=4)
                pygame.draw.rect(surface, pact_col, pact_box, 1, border_radius=4)
                p_lbl = self.fonts["tiny"].render(f"PACT: TIER {p_tier} ({t_name.upper()})", True, pact_col)
                p_name = self.fonts["small"].render(pact.name, True, COLOR_WHITE)
                reach_val = pm.get_attack_range_multiplier()
                def_val = pm.get_defense_bonus()
                p_desc = self.fonts["tiny"].render(f"Reach: {reach_val:.2f}x | Def: +{def_val}", True, (200, 200, 210))
                surface.blit(p_lbl, (stat_x, pact_badge_y + 4))
                surface.blit(p_name, (stat_x, pact_badge_y + 18))
                surface.blit(p_desc, (stat_x, pact_badge_y + 36))

                # Pact XP Bar
                if p_tier < 3:
                    xp_prog = min(1.0, pm.state.pact_xp / pm.state.xp_needed_for_next_tier)
                    pygame.draw.rect(surface, (40, 35, 50), (stat_x, pact_badge_y + 54, 136, 6), border_radius=2)
                    pygame.draw.rect(surface, pact_col, (stat_x, pact_badge_y + 54, int(136 * xp_prog), 6), border_radius=2)
                    xp_lbl = self.fonts["tiny"].render(f"XP: {pm.state.pact_xp}/{pm.state.xp_needed_for_next_tier}", True, (170, 175, 185))
                    surface.blit(xp_lbl, (stat_x, pact_badge_y + 62))
                else:
                    max_lbl = self.fonts["tiny"].render("★ PRIMORDIAL MASTER ★", True, (255, 215, 0))
                    surface.blit(max_lbl, (stat_x, pact_badge_y + 56))

        # Tab Switcher Header (Right Section)
        active_tab = getattr(self, "active_char_tab", "factions")

        # 6 Tab Buttons (Factions, Social, Town, Achievements, Bestiary, Nemesis)
        tab_x = cx + 290
        tab_y = cy + 52

        tab1_rect = pygame.Rect(tab_x, tab_y, 58, 24)
        tab2_rect = pygame.Rect(tab_x + 62, tab_y, 48, 24)
        tab3_rect = pygame.Rect(tab_x + 114, tab_y, 44, 24)
        tab4_rect = pygame.Rect(tab_x + 162, tab_y, 56, 24)
        tab5_rect = pygame.Rect(tab_x + 222, tab_y, 56, 24)
        tab6_rect = pygame.Rect(tab_x + 282, tab_y, 62, 24)

        for t_idx, (t_rect, t_id, t_lbl_str) in enumerate([
            (tab1_rect, "factions", "Factions"),
            (tab2_rect, "social", "Social"),
            (tab3_rect, "town", "Town"),
            (tab4_rect, "achievements", "Achiev"),
            (tab5_rect, "bestiary", "Bestiary"),
            (tab6_rect, "nemesis", "Nemesis")
        ]):
            t_bg = COLOR_UI_HIGHLIGHT if active_tab == t_id else (40, 42, 50)
            t_fg = COLOR_BLACK if active_tab == t_id else COLOR_WHITE
            pygame.draw.rect(surface, t_bg, t_rect, border_radius=4)
            pygame.draw.rect(surface, COLOR_UI_BORDER, t_rect, 1, border_radius=4)
            lbl = self.fonts["small"].render(t_lbl_str, True, t_fg)
            surface.blit(lbl, (t_rect.centerx - lbl.get_width() // 2, t_rect.centery - lbl.get_height() // 2))

        content_y = tab_y + 34

        # TAB 1: FACTIONS & PERKS
        if active_tab == "factions":
            if hasattr(player, "game") and hasattr(player.game, "factions"):
                fm = player.game.factions
                perk_descriptions = {
                    "knights": "Perk: Road Safety + Patrol Escorts",
                    "mages": "Perk: Mana Regeneration + Arcane Items",
                    "hunters": "Perk: Beast Drops x2 + Alpine Pass",
                    "merchants": "Perk: Trade Discount (up to -20%)",
                    "bandits": "Perk: Black Market Gear",
                    "cultists": "Perk: Dark Alchemy Ingredients"
                }
                for idx, (f_id, fac_data) in enumerate(fm.factions.items()):
                    y_pos = content_y + idx * 58
                    fn_lbl = self.fonts["small"].render(fac_data.name, True, COLOR_WHITE)
                    surface.blit(fn_lbl, (tab_x, y_pos))

                    bar_w, bar_h = 260, 8
                    bx, by = tab_x, y_pos + 16
                    pygame.draw.rect(surface, (30, 32, 40), (bx, by, bar_w, bar_h), border_radius=2)
                    pygame.draw.rect(surface, COLOR_UI_BORDER, (bx, by, bar_w, bar_h), 1, border_radius=2)

                    norm_ratio = (fac_data.reputation + 100) / 200.0
                    bar_color = (60, 200, 80) if fac_data.reputation >= 0 else (220, 60, 60)
                    pygame.draw.rect(surface, bar_color, (bx, by, int(bar_w * norm_ratio), bar_h), border_radius=2)

                    perk_txt = perk_descriptions.get(f_id, "")
                    st_lbl = self.fonts["small"].render(f"{fac_data.standing.title()} ({fac_data.reputation:+d}) - {perk_txt}", True, COLOR_GRAY)
                    surface.blit(st_lbl, (tab_x, by + 10))

        # TAB 2: NPC SOCIAL DIRECTORY
        elif active_tab == "social":
            if hasattr(player, "game") and hasattr(player.game, "npc_memory"):
                nm = player.game.npc_memory
                npc_list = ["Eldrin", "Dennis", "Silas", "Faye", "Mira", "Kai", "Garth"]
                for idx, npc_id in enumerate(npc_list):
                    ny_pos = content_y + idx * 48
                    mem = nm.get_memory(npc_id)
                    rel_val = mem.relationship
                    level_str = mem.friendship_level.replace("_", " ").title()

                    n_lbl = self.fonts["small"].render(f"{npc_id}: {level_str} ({rel_val:+d})", True, COLOR_WHITE)
                    surface.blit(n_lbl, (tab_x, ny_pos))

                    bar_w, bar_h = 260, 8
                    bx, by = tab_x, ny_pos + 18
                    pygame.draw.rect(surface, (30, 32, 40), (bx, by, bar_w, bar_h), border_radius=2)
                    pygame.draw.rect(surface, COLOR_UI_BORDER, (bx, by, bar_w, bar_h), 1, border_radius=2)

                    norm_ratio = max(0.0, min(1.0, (rel_val + 100) / 200.0))
                    bar_color = (100, 200, 255) if rel_val >= 0 else (250, 100, 100)
                    pygame.draw.rect(surface, bar_color, (bx, by, int(bar_w * norm_ratio), bar_h), border_radius=2)
                    pygame.draw.rect(surface, COLOR_UI_BORDER, (bx, by, bar_w, bar_h), 1, border_radius=2)

        # TAB 3: TOWN INFRASTRUCTURE DASHBOARD
        elif active_tab == "town":
            if hasattr(player, "game") and hasattr(player.game, "living_world"):
                st = player.game.living_world.settlement

                # Prosperity Header Card
                prosp_lbl = self.fonts["medium"].render(f"Village Prosperity: {st.prosperity:.1f} / 100", True, COLOR_UI_HIGHLIGHT)
                tier_lbl = self.fonts["small"].render(f"Settlement Growth: Tier {st.growth_tier}", True, COLOR_WHITE)
                surface.blit(prosp_lbl, (tab_x, content_y))
                surface.blit(tier_lbl, (tab_x, content_y + 20))

                # Prosperity Bar
                bar_w, bar_h = 260, 10
                bx, by = tab_x, content_y + 38
                pygame.draw.rect(surface, (30, 32, 40), (bx, by, bar_w, bar_h), border_radius=2)
                pygame.draw.rect(surface, COLOR_UI_BORDER, (bx, by, bar_w, bar_h), 1, border_radius=2)
                p_ratio = min(1.0, max(0.0, st.prosperity / 100.0))
                pygame.draw.rect(surface, (240, 200, 40), (bx, by, int(bar_w * p_ratio), bar_h), border_radius=2)

                # Funded Investments List
                inv_hdr = self.fonts["small"].render("Infrastructure & Investments:", True, COLOR_LIGHT_GRAY)
                surface.blit(inv_hdr, (tab_x, content_y + 56))

                all_investments = [
                    ("silas_market", "Silas Royal Market (-20% Shop Tax)"),
                    ("watchtower", "Village Watchtower (Raid Shield)"),
                    ("master_forge", "Dennis Master Forge (Tier 2 Gear)"),
                    ("bridge_rebuilt", "Northern Stone Bridge (Lake Access)"),
                    ("watchtower_built", "Road Watchtower (Cavern Access)")
                ]

                for idx, (inv_id, inv_name) in enumerate(all_investments):
                    iy = content_y + 76 + idx * 24
                    is_done = st.is_investment_completed(inv_id) or st.upgrades.get(inv_id, False)
                    status_str = "[ACTIVE]" if is_done else "[NOT BUILT]"
                    status_c = (60, 200, 80) if is_done else COLOR_GRAY

                    lbl = self.fonts["small"].render(f"{status_str} {inv_name}", True, status_c)
                    surface.blit(lbl, (tab_x, iy))

        # TAB 4: ACHIEVEMENTS & MILESTONES
        elif active_tab == "achievements":
            if hasattr(player, "game") and hasattr(player.game, "achievement_manager"):
                am = player.game.achievement_manager
                ach_list = list(am.achievements.values())
                unlocked_cnt = sum(1 for a in ach_list if a.unlocked)

                header_str = f"Achievements: {unlocked_cnt}/{len(ach_list)} Unlocked"
                h_lbl = self.fonts["small"].render(header_str, True, COLOR_UI_HIGHLIGHT)
                surface.blit(h_lbl, (tab_x, content_y))

                for idx, ach in enumerate(ach_list):
                    ay = content_y + 24 + idx * 42
                    status_c = (255, 215, 0) if ach.unlocked else COLOR_GRAY
                    status_tag = f"[{ach.category}]"
                    title_str = f"{ach.icon_symbol} {ach.title} {status_tag}"

                    t_lbl = self.fonts["small"].render(title_str, True, status_c)
                    d_lbl = self.fonts["tiny"].render(ach.description, True, (170, 175, 185) if ach.unlocked else (100, 105, 115))

                    surface.blit(t_lbl, (tab_x, ay))
                    surface.blit(d_lbl, (tab_x + 16, ay + 18))

        # TAB 5: BESTIARY ENEMY COMPENDIUM
        elif active_tab == "bestiary":
            if hasattr(player, "game") and hasattr(player.game, "bestiary_manager"):
                bm = player.game.bestiary_manager
                b_list = list(bm.entries.values())
                unlocked_cnt = sum(1 for e in b_list if e.unlocked)

                header_str = f"Bestiary: {unlocked_cnt}/{len(b_list)} Discovered"
                h_lbl = self.fonts["small"].render(header_str, True, COLOR_UI_HIGHLIGHT)
                surface.blit(h_lbl, (tab_x, content_y))

                for idx, entry in enumerate(b_list):
                    ey = content_y + 22 + idx * 38
                    status_c = COLOR_WHITE if entry.unlocked else COLOR_GRAY
                    name_str = f"📖 {entry.name}" if entry.unlocked else "❓ Unknown Creature"
                    meta_str = f"Kills: {entry.kills} • Element: {entry.element} • Weakness: {entry.weakness}" if entry.unlocked else "Defeat this enemy to unlock lore & weaknesses"

                    e_lbl = self.fonts["small"].render(name_str, True, status_c)
                    d_lbl = self.fonts["tiny"].render(meta_str, True, COLOR_LIGHT_GRAY if entry.unlocked else (100, 105, 115))

                    surface.blit(e_lbl, (tab_x, ey))
                    surface.blit(d_lbl, (tab_x + 12, ey + 16))

        # TAB 6: NEMESIS CAPTAINS ROSTER
        elif active_tab == "nemesis":
            game_inst = getattr(player, "game", None)
            nemesis_mgr = getattr(game_inst, "nemesis_manager", None) if game_inst else None

            if nemesis_mgr:
                all_caps = list(nemesis_mgr.captains.values())
                active_caps = [c for c in all_caps if c.active and not c.is_defeated]

                header_str = f"Nemesis Captains: {len(active_caps)} Active Menace{'s' if len(active_caps) != 1 else ''}"
                h_lbl = self.fonts["small"].render(header_str, True, COLOR_UI_HIGHLIGHT)
                surface.blit(h_lbl, (tab_x, content_y))

                if not all_caps:
                    empty_lbl = self.fonts["small"].render("No Nemesis captains have emerged yet.", True, COLOR_GRAY)
                    desc_lbl = self.fonts["tiny"].render("Enemies that defeat you or escape combat become Nemesis Captains.", True, (150, 155, 165))
                    surface.blit(empty_lbl, (tab_x, content_y + 30))
                    surface.blit(desc_lbl, (tab_x, content_y + 50))
                else:
                    for idx, cap in enumerate(all_caps[:5]):
                        cy_item = content_y + 24 + idx * 64

                        # Status tag & color
                        if cap.active and not cap.is_defeated:
                            stat_color = (255, 215, 0)
                            status_tag = f"[LV.{cap.level} ACTIVE]"
                        else:
                            stat_color = (120, 125, 135)
                            status_tag = "[SLAIN]"

                        title_sub = f' "{cap.victory_titles[-1]}"' if cap.victory_titles else ""
                        name_str = f"⚔️ {cap.name}{title_sub}"

                        n_lbl = self.fonts["small"].render(name_str, True, stat_color)
                        st_lbl = self.fonts["tiny"].render(status_tag, True, (255, 100, 100) if cap.active else (100, 200, 100))

                        surface.blit(n_lbl, (tab_x, cy_item))
                        surface.blit(st_lbl, (tab_x + 280, cy_item))

                        # Details line 1: Stats & Kills
                        terr_name = cap.claimed_territory.title()
                        det_str = f"Territory: {terr_name}  •  Kills on Hero: {cap.kills_on_player}  •  ATK: {cap.atk}  DEF: {cap.defense}"
                        d_lbl = self.fonts["tiny"].render(det_str, True, (180, 185, 195))
                        surface.blit(d_lbl, (tab_x + 12, cy_item + 18))

                        # Details line 2: Traits
                        traits_str = f"Traits: {', '.join(cap.traits) if cap.traits else 'None'}"
                        t_lbl = self.fonts["tiny"].render(traits_str, True, (210, 160, 255))
                        surface.blit(t_lbl, (tab_x + 12, cy_item + 34))

    def draw_quests_panel(self, surface: pygame.Surface, quest_manager: Any, game: Any = None) -> None:
        """Renders active side/main quests tasks checklist and notification alert history."""
        qx, qy = 40, 100
        qw, qh = 480, 440

        box = pygame.Rect(qx, qy, qw, qh)
        pygame.draw.rect(surface, COLOR_UI_BG, box, border_radius=6)
        pygame.draw.rect(surface, COLOR_UI_BORDER, box, 2, border_radius=6)

        # Tab Navigation Header
        m_pos = pygame.mouse.get_pos()
        tab_q = pygame.Rect(qx + 16, qy + 14, 110, 26)
        tab_l = pygame.Rect(qx + 132, qy + 14, 130, 26)

        is_q_active = (self.quest_tab == "quests")
        is_l_active = (self.quest_tab == "logs")

        pygame.draw.rect(surface, (0, 140, 180) if is_q_active else ((50, 65, 85) if tab_q.collidepoint(m_pos) else (30, 38, 50)), tab_q, border_radius=4)
        pygame.draw.rect(surface, (0, 220, 255) if is_q_active else (60, 75, 95), tab_q, 1, border_radius=4)
        q_lbl = self.fonts["small"].render("📜 Active Quests", True, COLOR_WHITE if is_q_active else COLOR_GRAY)
        surface.blit(q_lbl, (tab_q.centerx - q_lbl.get_width() // 2, tab_q.centery - q_lbl.get_height() // 2))

        pygame.draw.rect(surface, (0, 140, 180) if is_l_active else ((50, 65, 85) if tab_l.collidepoint(m_pos) else (30, 38, 50)), tab_l, border_radius=4)
        pygame.draw.rect(surface, (0, 220, 255) if is_l_active else (60, 75, 95), tab_l, 1, border_radius=4)
        l_lbl = self.fonts["small"].render("🔔 Alert History", True, COLOR_WHITE if is_l_active else COLOR_GRAY)
        surface.blit(l_lbl, (tab_l.centerx - l_lbl.get_width() // 2, tab_l.centery - l_lbl.get_height() // 2))

        cls = self.fonts["small"].render("[N] Close", True, COLOR_GRAY)
        surface.blit(cls, (qx + qw - cls.get_width() - 16, qy + 18))

        if self.quest_tab == "logs":
            # --- NOTIFICATION HISTORY LOG ---
            history = []
            if game and hasattr(game, "notification_manager") and hasattr(game.notification_manager, "notification_history"):
                history = game.notification_manager.notification_history

            if not history:
                empty_lbl = self.fonts["small"].render("No recent alerts in history log.", True, COLOR_GRAY)
                surface.blit(empty_lbl, (qx + 24, qy + 60))
                return

            curr_y = qy + 52
            for entry in history[:10]:
                p_name = entry.get("priority", "LOW")
                msg = entry.get("message", "")
                c_val = entry.get("color", (220, 220, 230))

                row_rect = pygame.Rect(qx + 12, curr_y - 2, qw - 24, 28)
                pygame.draw.rect(surface, (28, 33, 44), row_rect, border_radius=3)
                pygame.draw.rect(surface, (45, 52, 68), row_rect, 1, border_radius=3)

                p_badge = self.fonts["tiny"].render(f"[{p_name}]", True, c_val)
                surface.blit(p_badge, (qx + 18, curr_y + 4))

                avail_w = qw - 130
                if self.fonts["small"].size(msg)[0] > avail_w:
                    while msg and self.fonts["small"].size(msg + "...")[0] > avail_w:
                        msg = msg[:-1]
                    msg += "..."

                msg_lbl = self.fonts["small"].render(msg, True, (240, 240, 245))
                surface.blit(msg_lbl, (qx + 95, curr_y + 3))
                curr_y += 34
            return

        # --- QUESTS VIEW ---
        active_quests = quest_manager.get_active_quests()
        if not active_quests:
            empty_lbl = self.fonts["small"].render("No active quests.", True, COLOR_GRAY)
            surface.blit(empty_lbl, (qx + 24, qy + 60))
            return

        self.slot_rects["quest_panel"].clear()
        curr_y = qy + 52

        for quest in active_quests:
            is_tracked = (quest_manager.tracked_quest_id == quest.id)
            title_prefix = "★ " if is_tracked else ""
            title_color = (255, 220, 100) if is_tracked else COLOR_WHITE

            row_rect = pygame.Rect(qx + 12, curr_y - 2, qw - 24, 22)
            if row_rect.collidepoint(m_pos):
                pygame.draw.rect(surface, (50, 65, 85), row_rect, border_radius=3)

            # Quest Title
            title_str = f"{title_prefix}{quest.title}"
            avail_t_w = qw - 100
            if self.fonts["medium"].size(title_str)[0] > avail_t_w:
                while title_str and self.fonts["medium"].size(title_str + "...")[0] > avail_t_w:
                    title_str = title_str[:-1]
                title_str += "..."

            title_lbl = self.fonts["medium"].render(title_str, True, title_color)
            surface.blit(title_lbl, (qx + 16, curr_y))

            if is_tracked:
                pin_lbl = self.fonts["small"].render("[PINNED]", True, COLOR_GREEN)
                surface.blit(pin_lbl, (qx + qw - pin_lbl.get_width() - 20, curr_y + 2))

            self.slot_rects["quest_panel"].append((row_rect, quest.id))
            curr_y += 24

            # Objectives checkboxes
            for obj in quest.objectives:
                chk = "[v]" if obj.is_complete() else "[ ]"
                obj_text = f"{chk} {obj.text} ({obj.current_count}/{obj.required_count})"

                avail_obj_w = qw - 44
                if self.fonts["small"].size(obj_text)[0] > avail_obj_w:
                    while obj_text and self.fonts["small"].size(obj_text + "...")[0] > avail_obj_w:
                        obj_text = obj_text[:-1]
                    obj_text += "..."

                color = COLOR_GREEN if obj.is_complete() else COLOR_LIGHT_GRAY
                obj_lbl = self.fonts["small"].render(obj_text, True, color)
                surface.blit(obj_lbl, (qx + 28, curr_y))
                curr_y += 20

            curr_y += 10  # spacer between quests

    def draw_crafting_panel(self, surface: pygame.Surface, player: Any) -> None:
        """Lists recipes and consumes materials to craft items."""
        cx, cy = 40, 100
        cw, ch = 460, 440

        box = pygame.Rect(cx, cy, cw, ch)
        pygame.draw.rect(surface, COLOR_UI_BG, box, border_radius=6)
        pygame.draw.rect(surface, COLOR_UI_BORDER, box, 2, border_radius=6)

        hdr = self.fonts["medium"].render("Forge Anvil Crafting", True, COLOR_UI_HIGHLIGHT)
        surface.blit(hdr, (cx + 16, cy + 16))

        cls = self.fonts["small"].render("[G] Close", True, COLOR_GRAY)
        surface.blit(cls, (cx + cw - cls.get_width() - 16, cy + 18))

        recipes = CraftingSystem.get_recipes_list()

        grid_start_y = cy + 50
        m_pos = pygame.mouse.get_pos()

        # Vertical lists of craftable items
        for idx, recipe_name in enumerate(recipes):
            y_pos = grid_start_y + idx * 36
            recipe_rect = pygame.Rect(cx + 16, y_pos, cw - 32, 32)

            # Hover check
            is_hover = recipe_rect.collidepoint(m_pos)
            bg_c = COLOR_DARK_GRAY if not is_hover else COLOR_UI_HIGHLIGHT
            text_c = COLOR_BLACK if is_hover else COLOR_WHITE

            pygame.draw.rect(surface, bg_c, recipe_rect, border_radius=3)
            pygame.draw.rect(surface, COLOR_UI_BORDER, recipe_rect, 1, border_radius=3)

            # Create a mock item to display tooltip hover card details
            mock_item = create_item(recipe_name, 1)
            if is_hover and mock_item:
                self.hovered_item = mock_item

            # Draw name
            name_lbl = self.fonts["small"].render(recipe_name, True, text_c)
            surface.blit(name_lbl, (cx + 24, y_pos + 7))

            # Draw required items inline (e.g. Iron: 5/3)
            recipe_data = CRAFTING_RECIPES[recipe_name]
            ingredients = recipe_data[0]
            min_facility_lvl = recipe_data[2] if len(recipe_data) > 2 else 1

            ing_strs = []
            can_craft = True

            settlement = getattr(player.game.living_world, "settlement", None) if hasattr(player, "game") and hasattr(player.game, "living_world") else None
            facility_lvl = settlement.get_facility_level("blacksmith") if settlement else 1
            if facility_lvl < min_facility_lvl:
                can_craft = False
                ing_strs.append(f"Forge Lvl {min_facility_lvl}")

            for ing_name, req_qty in ingredients.items():
                curr_qty = player.inventory.get_item_count(ing_name)
                if curr_qty < req_qty:
                    can_craft = False
                ing_strs.append(f"{ing_name[:4]}:{curr_qty}/{req_qty}")

            ing_lbl_txt = ", ".join(ing_strs)
            ing_color = COLOR_GREEN if can_craft else (COLOR_RED if not is_hover else (180, 50, 50))

            ing_lbl = self.fonts["small"].render(ing_lbl_txt, True, ing_color)
            surface.blit(ing_lbl, (cx + cw - ing_lbl.get_width() - 24, y_pos + 7))

    def _get_item_econ_category(self, item_name: str) -> str:
        """Maps shop item names to Living Economy resource stock categories."""
        if "Potion" in item_name or "Herb" in item_name:
            return "herbs"
        elif "Bread" in item_name or "Apple" in item_name or "Food" in item_name:
            return "food"
        elif "Ore" in item_name or "Stone" in item_name or "Ingot" in item_name:
            return "ore"
        return "goods"

    def draw_shop_interface(self, surface: pygame.Surface, player: Any) -> None:
        """Buy and Sell panels interface with Merchant Silas."""
        # Large centered dual window (740x500)
        sw, sh = 740, 500
        sx = (SCREEN_WIDTH - sw) // 2
        sy = (SCREEN_HEIGHT - sh) // 2

        box = pygame.Rect(sx, sy, sw, sh)
        pygame.draw.rect(surface, COLOR_UI_BG, box, border_radius=8)
        pygame.draw.rect(surface, COLOR_UI_BORDER, box, 2, border_radius=8)

        # Header Title
        hdr = self.fonts["large"].render(f"Merchant Silas' Shop (Gold: {player.gold}g)", True, COLOR_UI_HIGHLIGHT)
        surface.blit(hdr, (sx + 24, sy + 18))

        # Close label
        cls = self.fonts["small"].render("[ESC] Exit Shop", True, COLOR_GRAY)
        surface.blit(cls, (sx + sw - cls.get_width() - 24, sy + 24))

        # LEFT PANEL: SILAS SELLS
        left_box = pygame.Rect(sx + 20, sy + 60, 340, 420)
        pygame.draw.rect(surface, COLOR_DARK_GRAY, left_box, border_radius=6)
        pygame.draw.rect(surface, COLOR_UI_BORDER, left_box, 1, border_radius=6)

        lbl_s = self.fonts["medium"].render("Silas' Wares (Buy)", True, COLOR_WHITE)
        surface.blit(lbl_s, (sx + 32, sy + 72))

        # Render Active Market Tax/Discount Modifier Badge from Living World Decisions
        if hasattr(player, "game") and hasattr(player.game, "living_world"):
            c_map = getattr(player.game.world_manager, "current_map_name", "village")
            p_scalar = player.game.living_world.get_combined_price_multiplier("goods", c_map)
            perc = int((p_scalar - 1.0) * 100)
            if perc != 0:
                badge_str = f"Tax: +{perc}%" if perc > 0 else f"Discount: {perc}%"
                badge_c = (255, 100, 100) if perc > 0 else (100, 240, 140)
                badge_lbl = self.fonts["small"].render(f"[{badge_str}]", True, badge_c)
                surface.blit(badge_lbl, (sx + 200, sy + 74))

        m_pos = pygame.mouse.get_pos()
        self.slot_rects["shop"].clear()

        # Calculate row height dynamically to fit all shop items cleanly
        n_items = max(1, len(self.shop_goods))
        avail_h = 360
        row_step = min(44, avail_h // n_items)
        row_h = min(36, row_step - 4)

        for idx, item_name in enumerate(self.shop_goods):
            by = sy + 104 + idx * row_step
            row_rect = pygame.Rect(sx + 32, by, 316, row_h)

            # Check Living Economy stock levels for scarcity
            econ_cat = self._get_item_econ_category(item_name)
            stock_ratio = 1.0
            price_scalar = 1.0

            if hasattr(player, "game") and hasattr(player.game, "living_world"):
                current_map = getattr(player.game.world_manager, "current_map_name", "village")
                price_scalar = player.game.living_world.get_combined_price_multiplier(econ_cat, current_map)
                stocks = getattr(player.game.living_world.economy, "stocks", {})
                if econ_cat in stocks:
                    res = stocks[econ_cat]
                    stock_ratio = res.current_stock / max(1.0, res.max_capacity)

            is_out_of_stock = (stock_ratio < 0.30)

            # Hover & background rendering
            is_hover = row_rect.collidepoint(m_pos) and not is_out_of_stock
            if is_out_of_stock:
                bg_c = (35, 37, 42)
            else:
                bg_c = (80, 85, 95) if is_hover else (45, 48, 55)

            pygame.draw.rect(surface, bg_c, row_rect, border_radius=4)
            pygame.draw.rect(surface, (60, 62, 70) if is_out_of_stock else COLOR_UI_BORDER, row_rect, 1, border_radius=4)

            # Icon
            mock_item = create_item(item_name)
            if mock_item:
                icon_img = pygame.transform.scale(mock_item.icon, (24, 24))
                if is_out_of_stock:
                    icon_img.set_alpha(100)
                surface.blit(icon_img, (sx + 38, by + (row_h - 24) // 2))
                if is_hover:
                    self.hovered_item = mock_item

            # Name label
            name_color = (130, 135, 145) if is_out_of_stock else COLOR_WHITE
            name_lbl = self.fonts["small"].render(item_name, True, name_color)
            surface.blit(name_lbl, (sx + 70, by + (row_h - name_lbl.get_height()) // 2))

            # Price / Out of Stock badge
            base_buy, _ = self.shop_prices[item_name]
            buy_price = max(1, int(base_buy * price_scalar))

            if is_out_of_stock:
                stock_lbl = self.fonts["small"].render("OUT OF STOCK", True, (220, 80, 80))
                surface.blit(stock_lbl, (sx + 336 - stock_lbl.get_width() - 12, by + (row_h - stock_lbl.get_height()) // 2))
            else:
                # Color code price based on market conditions & player gold
                if player.gold < buy_price:
                    prc_color = COLOR_RED
                elif price_scalar < 0.90:
                    prc_color = (100, 240, 140)  # Green = discounted
                elif price_scalar > 1.15:
                    prc_color = (255, 140, 60)   # Orange = high demand/tax
                else:
                    prc_color = COLOR_YELLOW

                prc_lbl = self.fonts["medium"].render(f"{buy_price}g", True, prc_color)
                surface.blit(prc_lbl, (sx + 336 - prc_lbl.get_width() - 12, by + (row_h - prc_lbl.get_height()) // 2))

            # Store bounds for click buy actions (only if in stock)
            if not is_out_of_stock:
                self.slot_rects["shop"].append((row_rect, idx))

        # RIGHT PANEL: PLAYER INVENTORY BACKPACK
        right_box = pygame.Rect(sx + 380, sy + 60, 340, 420)
        pygame.draw.rect(surface, COLOR_DARK_GRAY, right_box, border_radius=6)
        pygame.draw.rect(surface, COLOR_UI_BORDER, right_box, 1, border_radius=6)

        lbl_p = self.fonts["medium"].render("Sell Items", True, COLOR_WHITE)
        surface.blit(lbl_p, (sx + 392, sy + 72))

        # Sell All Materials Button
        sell_all_rect = pygame.Rect(sx + 546, sy + 68, 160, 26)
        m_pos = pygame.mouse.get_pos()
        is_sa_hover = sell_all_rect.collidepoint(m_pos)
        pygame.draw.rect(surface, (80, 50, 20) if is_sa_hover else (50, 30, 15), sell_all_rect, border_radius=3)
        pygame.draw.rect(surface, (240, 180, 40), sell_all_rect, width=1, border_radius=3)
        sa_lbl = self.fonts["small"].render("Sell All Junk/Ores", True, COLOR_YELLOW)
        surface.blit(sa_lbl, (sell_all_rect.centerx - sa_lbl.get_width() // 2, sell_all_rect.centery - sa_lbl.get_height() // 2))
        self.slot_rects["sell_all"] = [(sell_all_rect, 0)]

        # Render mini inventory backpack (6 cols, 4 rows)
        grid_start_x = sx + 392
        grid_start_y = sy + 110
        slot_sz = 42
        spacing = 10

        for r in range(4):
            for c in range(6):
                idx = r * 6 + c
                if idx >= player.inventory.size:
                    break

                x = grid_start_x + c * (slot_sz + spacing)
                y = grid_start_y + r * (slot_sz + spacing)

                slot_rect = pygame.Rect(x, y, slot_sz, slot_sz)
                is_hover = slot_rect.collidepoint(m_pos)
                bg_color = (80, 85, 95) if is_hover else (35, 37, 45)

                pygame.draw.rect(surface, bg_color, slot_rect, border_radius=3)

                item = player.inventory.slots[idx]
                if item:
                    icon_img = pygame.transform.scale(item.icon, (28, 28))
                    surface.blit(icon_img, (x + 7, y + 7))

                    rarity_c = RARITY_COLORS.get(item.rarity, COLOR_UI_BORDER)
                    pygame.draw.rect(surface, rarity_c, slot_rect, 2, border_radius=3)

                    if item.quantity > 1:
                        qty_txt = self.fonts["small"].render(str(item.quantity), True, COLOR_WHITE)
                        surface.blit(qty_txt, (x + slot_sz - qty_txt.get_width() - 4, y + slot_sz - qty_txt.get_height() - 2))

                    if is_hover:
                        self.hovered_item = item
                else:
                    pygame.draw.rect(surface, COLOR_UI_BORDER, slot_rect, 1, border_radius=3)

                # Store coordinates for sell clicks
                self.slot_rects["inventory"].append((slot_rect, idx))

    def draw_tooltip(self, surface: pygame.Surface, item: Any, mouse_pos: Tuple[int, int], player: Any = None) -> None:
        """Floating tooltip showing description, stats, rarity colors, and side-by-side equipped gear comparison."""
        stat_count = len(getattr(item, "stats", {})) if hasattr(item, "stats") and item.stats else 0
        eq_item = player.equipment.slots.get(item.item_type) if (player and hasattr(item, "item_type") and hasattr(player, "equipment")) else None

        tw = 260
        th = 60 + max(1, stat_count) * 18 + (20 if eq_item and eq_item != item else 0) + 24
        is_anchored = "inventory" in self.open_panels
        tx = mouse_pos[0] if is_anchored else mouse_pos[0] + 16
        ty = mouse_pos[1] if is_anchored else mouse_pos[1] + 16

        # Keep tooltip bounded on screen right/bottom boundaries
        if tx + tw > SCREEN_WIDTH: tx = SCREEN_WIDTH - tw - 10
        if ty + th > SCREEN_HEIGHT: ty = SCREEN_HEIGHT - th - 10
        if ty < 10: ty = 10

        box = pygame.Rect(tx, ty, tw, th)
        pygame.draw.rect(surface, (15, 17, 24, 245), box, border_radius=4)

        # Color outline by rarity
        rarity_c = RARITY_COLORS.get(item.rarity, COLOR_UI_BORDER)
        pygame.draw.rect(surface, rarity_c, box, 1, border_radius=4)

        # 1. Item Name
        name_lbl = self.fonts["medium"].render(item.name, True, rarity_c)
        surface.blit(name_lbl, (tx + 10, ty + 8))

        # 2. Item Rarity / Category label
        cat_lbl = self.fonts["small"].render(f"{item.rarity} {item.item_type.title()}", True, COLOR_GRAY)
        surface.blit(cat_lbl, (tx + 10, ty + 28))

        # 2b. Sell price tag
        sell_val = self.get_item_sell_price(item)
        if sell_val > 0:
            val_lbl = self.fonts["small"].render(f"Sell: {sell_val}g", True, COLOR_YELLOW)
            surface.blit(val_lbl, (tx + tw - val_lbl.get_width() - 10, ty + 28))

        # 2c. Equipped item preview header if replacing gear
        curr_y = ty + 46
        if eq_item and eq_item != item:
            eq_name = getattr(eq_item, "name", "None")[:20]
            eq_lbl = self.fonts["tiny"].render(f"Equipped: [{eq_name}]", True, (160, 180, 200))
            surface.blit(eq_lbl, (tx + 10, curr_y))
            curr_y += 16

        # 3. Item stats & Side-by-Side Equipment Comparison
        if item.stats:
            for k, val in item.stats.items():
                eq_val = eq_item.stats.get(k, 0) if (eq_item and hasattr(eq_item, "stats")) else 0
                diff = val - eq_val

                diff_str = ""
                diff_c = COLOR_GREEN
                if eq_item and eq_item != item:
                    if diff > 0:
                        diff_str = f" (+{diff} gain)"
                        diff_c = (100, 240, 140)
                    elif diff < 0:
                        diff_str = f" ({diff} drop)"
                        diff_c = (240, 100, 100)
                    else:
                        diff_str = " (= same)"
                        diff_c = COLOR_GRAY

                stat_txt = f"+{val} {k.upper()}{diff_str}"
                stat_lbl = self.fonts["small"].render(stat_txt, True, diff_c)
                surface.blit(stat_lbl, (tx + 10, curr_y))
                curr_y += 18

        # 4. Item Description text
        desc_txt = getattr(item, "description", "")[:40]
        desc_lbl = self.fonts["tiny"].render(desc_txt, True, (200, 200, 210))
        surface.blit(desc_lbl, (tx + 10, curr_y + 2))

    def draw_dialogue_box(self, surface: pygame.Surface, dialogue_manager: Any) -> None:
        """Typing dialogue node panel at screen bottom with dynamic height, sprite portrait, and collision-free choices list."""
        node = dialogue_manager.current_node
        if not node:
            return

        dw = SCREEN_WIDTH - 80
        max_txt_w = dw - 180

        # Word wrap visible dialogue text with clean paragraph newline handling
        raw_paragraphs = dialogue_manager.visible_text.split("\n")
        lines = []
        for para in raw_paragraphs:
            p_str = para.strip()
            if not p_str:
                continue
            words = p_str.split(" ")
            curr_line = []
            for w in words:
                test_line = " ".join(curr_line + [w])
                if self.fonts["small"].size(test_line)[0] <= max_txt_w:
                    curr_line.append(w)
                else:
                    if curr_line:
                        lines.append(" ".join(curr_line))
                    curr_line = [w]
            if curr_line:
                lines.append(" ".join(curr_line))

        n_choices = len(node.choices) if (dialogue_manager.typing_finished and node.choices) else 0
        text_h = len(lines) * 20
        choices_h = n_choices * 34 + (10 if n_choices > 0 else 0)

        # Dynamic panel height calculation to guarantee zero text/choice overlap
        dh = max(160, 52 + text_h + 16 + choices_h + 16)
        dx = 40
        dy = SCREEN_HEIGHT - dh - 20

        # Warm RPG Dialogue Box (Harvest Moon Parchment Style)
        box = pygame.Rect(dx, dy, dw, dh)
        pygame.draw.rect(surface, (252, 246, 222), box, border_radius=8)
        pygame.draw.rect(surface, (255, 252, 240), box.inflate(-4, -4), border_radius=6)
        pygame.draw.rect(surface, (130, 95, 45), box, 3, border_radius=8)
        pygame.draw.rect(surface, (190, 155, 95), box, 1, border_radius=8)

        # ESC Leave hint badge at top-right of dialogue box
        esc_lbl = self.fonts["small"].render("[ESC] Leave", True, (130, 100, 70))
        surface.blit(esc_lbl, (dx + dw - esc_lbl.get_width() - 18, dy + 14))

        # Speaker portrait socket
        px, py = dx + 18, dy + 18
        pw, ph = 120, 120
        pygame.draw.rect(surface, (235, 225, 195), (px, py, pw, ph), border_radius=6)
        pygame.draw.rect(surface, (130, 95, 45), (px, py, pw, ph), 2, border_radius=6)

        # Draw actual NPC sprite portrait if available
        name_str = node.speaker_name
        short_id = name_str.split()[-1].lower()
        asset_map = {
            "eldrin": "npc_eldrin", "silas": "npc_silas", "dennis": "npc_dennis",
            "faye": "npc_faye", "mira": "npc_mira", "garth": "npc_garth",
            "kai": "npc_kai", "finn": "npc_finn", "spirit": "npc_spirit"
        }
        key = asset_map.get(short_id)
        npc_img = None
        if key:
            from rpg.animation import entity_assets
            from rpg.constants import DIR_DOWN
            frames = entity_assets.get(key, {}).get("idle", {}).get(DIR_DOWN)
            if frames:
                npc_img = frames[0]

        if npc_img:
            scaled = pygame.transform.smoothscale(npc_img, (96, 96))
            surface.blit(scaled, (px + 12, py + 12))
        else:
            # Stylized avatar fallback
            pygame.draw.circle(surface, (230, 180, 140), (px + 60, py + 60), 30)
            pygame.draw.circle(surface, (120, 80, 40), (px + 60, py + 52), 34, 4)
            pygame.draw.circle(surface, COLOR_BLACK, (px + 50, py + 56), 3)
            pygame.draw.circle(surface, COLOR_BLACK, (px + 70, py + 56), 3)
            pygame.draw.circle(surface, COLOR_RED, (px + 60, py + 72), 6, 2)

        # Floating Speaker Name Badge (Harvest Moon Style Nameplate)
        rel_suffix = ""
        if hasattr(dialogue_manager, "game") and hasattr(dialogue_manager.game, "npc_memory"):
            mem = dialogue_manager.game.npc_memory.get_memory(short_id.title())
            rel_level = mem.friendship_level.replace("_", " ").title()
            rel_suffix = f" [{rel_level}]"

        full_name_text = name_str + rel_suffix
        name_lbl = self.fonts["medium"].render(full_name_text, True, COLOR_WHITE)
        badge_w = name_lbl.get_width() + 24
        badge_h = 30
        badge_rect = pygame.Rect(dx + 160, dy - 14, badge_w, badge_h)

        # Nameplate shadow & blue gradient body
        pygame.draw.rect(surface, (20, 30, 50), badge_rect.move(2, 2), border_radius=4)
        pygame.draw.rect(surface, (25, 75, 170), badge_rect, border_radius=4)
        pygame.draw.rect(surface, (255, 215, 0), badge_rect, 2, border_radius=4)
        surface.blit(name_lbl, (badge_rect.x + 12, badge_rect.y + 15 - name_lbl.get_height() // 2))

        # Render dialogue text lines in dark brown pixel text on parchment
        txt_y = dy + 32
        for idx, line in enumerate(lines):
            lbl = self.fonts["small"].render(line, True, (50, 35, 25))
            surface.blit(lbl, (dx + 160, txt_y + idx * 22))

        # Choices list starts cleanly BELOW the last line of text
        if dialogue_manager.typing_finished and node.choices:
            choice_x = dx + 160
            choice_w = dw - 180
            choice_start_y = txt_y + text_h + 12
            m_pos = pygame.mouse.get_pos()

            for idx, choice in enumerate(node.choices):
                cy = choice_start_y + idx * 34
                choice_rect = pygame.Rect(choice_x, cy, choice_w, 30)

                if choice_rect.collidepoint(m_pos):
                    dialogue_manager.selected_choice_idx = idx

                is_selected = (idx == dialogue_manager.selected_choice_idx)
                bg_c = (255, 220, 100) if is_selected else (235, 225, 195)
                border_c = (180, 130, 40) if is_selected else (160, 130, 90)
                text_c = (40, 20, 10) if is_selected else (70, 50, 30)

                pygame.draw.rect(surface, bg_c, choice_rect, border_radius=4)
                pygame.draw.rect(surface, border_c, choice_rect, 2, border_radius=4)

                # Fit choice text cleanly inside choice_rect without overflowing
                avail_choice_w = choice_w - 24
                choice_str = choice.text
                if self.fonts["small"].size(choice_str)[0] > avail_choice_w:
                    while choice_str and self.fonts["small"].size(choice_str + "...")[0] > avail_choice_w:
                        choice_str = choice_str[:-1]
                    choice_str += "..."

                lbl = self.fonts["small"].render(choice_str, True, text_c)
                surface.blit(lbl, (choice_x + 12, cy + 15 - lbl.get_height() // 2))
        elif dialogue_manager.typing_finished:
            hint = self.fonts["small"].render("[Space/Enter] Continue", True, (130, 100, 70))
            surface.blit(hint, (dx + dw - hint.get_width() - 20, dy + dh - 24))

    def draw_exploration_log_panel(self, surface: pygame.Surface, game: Any) -> None:
        """Renders Region Exploration Log & Progression Panel [R]."""
        if "progression" not in self.open_panels or not game:
            return

        prog_mgr = getattr(getattr(game, "living_world", None), "progression", None) if hasattr(game, "living_world") else None
        if not prog_mgr:
            return

        w, h = 740, 490
        x = (SCREEN_WIDTH - w) // 2
        y = (SCREEN_HEIGHT - h) // 2

        # 1. Overlay & Panel Frame
        overlay = pygame.Surface((w, h), pygame.SRCALPHA)
        overlay.fill((16, 20, 30, 245))
        surface.blit(overlay, (x, y))

        # Outer Border
        pygame.draw.rect(surface, (0, 180, 216), (x, y, w, h), width=2, border_radius=6)

        # Title Banner
        pygame.draw.rect(surface, (25, 38, 56), (x, y, w, 38), border_top_left_radius=6, border_top_right_radius=6)
        pygame.draw.line(surface, (0, 180, 216), (x, y + 38), (x + w, y + 38), width=1)

        title_surf = self.fonts["medium"].render("[R] REGION EXPLORATION LOG & WORLD PROGRESSION", True, (255, 215, 0))
        surface.blit(title_surf, (x + 14, y + 9))

        close_txt = self.fonts["small"].render("[R] / [ESC] Close", True, (160, 200, 220))
        surface.blit(close_txt, (x + w - close_txt.get_width() - 14, y + 12))

        # 2. Left Column: Region List Selection
        regions_list = list(prog_mgr.regions.values())
        if self.progression_select_idx >= len(regions_list):
            self.progression_select_idx = 0

        list_x = x + 14
        list_y = y + 48
        list_w = 210

        state_badge_colors = {
            "unknown": (120, 120, 130),
            "rumor_heard": (60, 210, 230),
            "discovered": (240, 200, 40),
            "locked": (230, 120, 30),
            "available": (60, 200, 80),
            "unlocked": (30, 200, 80),
            "mastered": (255, 215, 0)
        }

        for idx, reg in enumerate(regions_list):
            card_rect = pygame.Rect(list_x, list_y + idx * 68, list_w, 62)
            is_selected = (idx == self.progression_select_idx)

            # Hover / click selection
            m_pos = pygame.mouse.get_pos()
            if card_rect.collidepoint(m_pos):
                if pygame.mouse.get_pressed()[0]:
                    self.progression_select_idx = idx

            bg_col = (35, 50, 75) if is_selected else (22, 28, 42)
            border_col = (0, 210, 255) if is_selected else (50, 60, 80)

            pygame.draw.rect(surface, bg_col, card_rect, border_radius=4)
            pygame.draw.rect(surface, border_col, card_rect, width=2 if is_selected else 1, border_radius=4)

            # Name
            disp_name = "???" if reg.state.value == "unknown" else reg.name
            name_surf = self.fonts["medium"].render(disp_name, True, (255, 255, 255) if is_selected else (200, 210, 220))
            surface.blit(name_surf, (list_x + 10, list_y + idx * 68 + 8))

            # State Badge
            st_val = reg.state.value.upper().replace("_", " ")
            st_col = state_badge_colors.get(reg.state.value, (180, 180, 180))
            badge_surf = self.fonts["small"].render(f"[{st_val}]", True, st_col)
            surface.blit(badge_surf, (list_x + 10, list_y + idx * 68 + 34))

        # 3. Right Column: Detailed Exploration Log Card
        detail_x = x + 234
        detail_y = y + 48
        detail_w = 492
        detail_h = 432

        sel_reg = regions_list[self.progression_select_idx]

        card_bg = pygame.Surface((detail_w, detail_h), pygame.SRCALPHA)
        card_bg.fill((20, 26, 38, 220))
        surface.blit(card_bg, (detail_x, detail_y))
        pygame.draw.rect(surface, (0, 180, 216), (detail_x, detail_y, detail_w, detail_h), width=1, border_radius=4)

        curr_y = detail_y + 12

        if sel_reg.state.value == "unknown":
            # Secret / Unrevealed region
            unkn_surf = self.fonts["large"].render("??? UNKNOWN REGION ???", True, (160, 160, 170))
            surface.blit(unkn_surf, (detail_x + 16, curr_y))
            curr_y += 36
            hint_surf = self.fonts["medium"].render("Speak with villagers or explore noticeboards to uncover rumors.", True, (140, 150, 170))
            surface.blit(hint_surf, (detail_x + 16, curr_y))
            return

        # Header Title
        t_surf = self.fonts["large"].render(sel_reg.name, True, (255, 255, 255))
        surface.blit(t_surf, (detail_x + 16, curr_y))

        st_val = sel_reg.state.value.upper().replace("_", " ")
        st_col = state_badge_colors.get(sel_reg.state.value, (180, 180, 180))
        st_surf = self.fonts["medium"].render(f"[{st_val}]", True, st_col)
        surface.blit(st_surf, (detail_x + detail_w - st_surf.get_width() - 16, curr_y + 4))
        curr_y += 32

        pygame.draw.line(surface, (50, 70, 95), (detail_x + 16, curr_y), (detail_x + detail_w - 16, curr_y), 1)
        curr_y += 8

        # Lore / Description (Wrapped)
        curr_y = self._render_wrapped_text(surface, f"Lore: {sel_reg.narrative_lore}", self.fonts["small"], (200, 220, 240), detail_x + 16, curr_y, detail_w - 32, 16)
        curr_y += 4

        # Known Rumor (Wrapped)
        curr_y = self._render_wrapped_text(surface, f"Rumor: \"{sel_reg.rumor}\"", self.fonts["small"], (240, 200, 40), detail_x + 16, curr_y, detail_w - 32, 16)
        curr_y += 8

        # Region Identity Metadata Box
        ident_hdr = self.fonts["medium"].render("Region Identity & Atmosphere:", True, (0, 180, 216))
        surface.blit(ident_hdr, (detail_x + 16, curr_y))
        curr_y += 18

        ident = sel_reg.identity
        ident_lines = [
            f" • Ambient Theme: {ident.ambient_music}  |  Mechanic: {ident.regional_mechanic}",
            f" • Gathering Resources: {', '.join(ident.resources[:3])}",
            f" • Dominant Fauna/Enemies: {', '.join(ident.enemies[:3])}"
        ]
        for il in ident_lines:
            curr_y = self._render_wrapped_text(surface, il, self.fonts["small"], (170, 190, 210), detail_x + 20, curr_y, detail_w - 40, 16)

        curr_y += 8

        # Narrative Progress & Unlock Vectors Box
        req_hdr = self.fonts["medium"].render("Narrative Unlock Requirements & Progress:", True, (0, 180, 216))
        surface.blit(req_hdr, (detail_x + 16, curr_y))
        curr_y += 18

        from rpg.progression import RegionState
        if sel_reg.state in [RegionState.UNLOCKED, RegionState.MASTERED] or getattr(sel_reg.state, "value", sel_reg.state) in ["unlocked", "mastered"]:
            unl_lbl = self.fonts["medium"].render("[OK] Region path is fully open and accessible!", True, (60, 200, 80))
            surface.blit(unl_lbl, (detail_x + 20, curr_y))
            curr_y += 22
        else:
            for grp in sel_reg.requirement_groups:
                grp_desc = f"Path Vector ({grp.description}):"
                g_surf = self.fonts["small"].render(grp_desc, True, (255, 215, 0))
                surface.blit(g_surf, (detail_x + 20, curr_y))
                curr_y += 16
                for req in grp.requirements:
                    req_met = prog_mgr.evaluate_requirement(req, game)
                    icon_str = "[OK]" if req_met else "[X]"
                    col = (60, 200, 80) if req_met else (230, 120, 30)
                    r_text = f"  {icon_str} {req.narrative_clue}"
                    curr_y = self._render_wrapped_text(surface, r_text, self.fonts["small"], col, detail_x + 24, curr_y, detail_w - 48, 16)
            curr_y += 6

        # Region Mastery Progress Box
        m_hdr = self.fonts["medium"].render("Region Exploration Mastery:", True, (255, 215, 0))
        surface.blit(m_hdr, (detail_x + 16, curr_y))
        curr_y += 18

        mastery = sel_reg.mastery

        # Text details above progress bar
        m_details = f"Landmarks: {mastery.landmarks_found}/{mastery.max_landmarks}  |  Elites: {mastery.elites_culled}/{mastery.max_elites}  |  Secrets: {mastery.secrets_found}/{mastery.max_secrets}"
        md_surf = self.fonts["small"].render(m_details, True, (180, 200, 220))
        surface.blit(md_surf, (detail_x + 20, curr_y))
        curr_y += 16

        # Draw Progress Bar below text
        bar_w = 440
        bar_h = 10
        bar_x = detail_x + 20
        pygame.draw.rect(surface, (30, 40, 55), (bar_x, curr_y, bar_w, bar_h), border_radius=3)
        fill_w = int(bar_w * (mastery.exploration_percent / 100.0))
        if fill_w > 0:
            pygame.draw.rect(surface, (255, 215, 0), (bar_x, curr_y, fill_w, bar_h), border_radius=3)
        pygame.draw.rect(surface, (0, 180, 216), (bar_x, curr_y, bar_w, bar_h), width=1, border_radius=3)
        curr_y += 16

        # Fast Travel Button if Waypoint Activated
        reg_id = getattr(sel_reg, "region_id", getattr(sel_reg, "id", ""))
        if hasattr(game, "world_manager") and reg_id in game.world_manager.activated_waypoints:
            ft_rect = pygame.Rect(detail_x + detail_w - 160, detail_y + detail_h - 34, 144, 26)
            is_ft_hover = ft_rect.collidepoint(pygame.mouse.get_pos())
            pygame.draw.rect(surface, (0, 140, 180) if is_ft_hover else (0, 80, 110), ft_rect, border_radius=4)
            pygame.draw.rect(surface, (0, 220, 255), ft_rect, width=1, border_radius=4)
            ft_lbl = self.fonts["small"].render("[CLICK] Fast Travel", True, (255, 255, 255))
            surface.blit(ft_lbl, (ft_rect.centerx - ft_lbl.get_width() // 2, ft_rect.centery - ft_lbl.get_height() // 2))

            if pygame.mouse.get_pressed()[0] and is_ft_hover:
                can_ft, reason = game.world_manager.can_fast_travel(reg_id, game)
                if can_ft:
                    self.close_all_panels()
                    game.sound_manager.play_sound("magic")
                    game.effects_manager.trigger_flash((255, 255, 255), 300)
                    game.world_manager.load_map(reg_id, game.player, portal_spawn=False)
                else:
                    from rpg.notification import NotificationPriority
                    self.notifications.push_toast(reason, NotificationPriority.MEDIUM, color=(240, 120, 30))

    def draw_fast_travel_panel(self, surface: pygame.Surface, game: Any) -> None:
        """Renders the Ancient Waypoint fast-travel destination picker."""
        w, h = 460, 330
        x = (SCREEN_WIDTH - w) // 2
        y = (SCREEN_HEIGHT - h) // 2

        overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 150))
        surface.blit(overlay, (0, 0))

        pygame.draw.rect(surface, COLOR_UI_BG, (x, y, w, h), border_radius=8)
        pygame.draw.rect(surface, COLOR_UI_BORDER, (x, y, w, h), 2, border_radius=8)

        title = self.fonts["medium"].render("ANCIENT WAYPOINT TRAVEL", True, COLOR_GOLD)
        surface.blit(title, (x + (w - title.get_width()) // 2, y + 14))

        hint = self.fonts["tiny"].render("[W/S] Select   [F/ENTER] Travel   [ESC] Close", True, COLOR_LIGHT_GRAY)
        surface.blit(hint, (x + (w - hint.get_width()) // 2, y + h - 22))

        destinations = getattr(game, "fast_travel_destinations", [])
        selected = getattr(game, "fast_travel_index", 0)

        if not destinations:
            empty = self.fonts["small"].render("No other waypoints have been activated.", True, COLOR_LIGHT_GRAY)
            surface.blit(empty, (x + (w - empty.get_width()) // 2, y + h // 2))
            return

        for idx, region_id in enumerate(destinations):
            row = pygame.Rect(x + 24, y + 54 + idx * 38, w - 48, 32)
            is_selected = (idx == selected)
            if is_selected:
                pygame.draw.rect(surface, (45, 65, 90), row, border_radius=5)
                pygame.draw.rect(surface, COLOR_UI_HIGHLIGHT, row, 1, border_radius=5)

            can_travel, _ = game.world_manager.can_fast_travel(region_id, game)
            label_color = COLOR_WHITE if can_travel else (150, 150, 150)
            region_name = region_id.replace("_", " ").title()
            prefix = "▶ " if is_selected else "  "
            txt = self.fonts["small"].render(f"{prefix}{region_name}", True, label_color)
            surface.blit(txt, (row.x + 10, row.y + 8))

            if not can_travel:
                lock = self.fonts["tiny"].render("LOCKED", True, (230, 90, 90))
                surface.blit(lock, (row.right - lock.get_width() - 10, row.y + 9))

    def draw_warehouse_panel(self, surface: pygame.Surface, game: Any) -> None:
        """Renders the Guild Commodity Warehouse & Territorial Concession Deeds modal."""
        if not game or not hasattr(game, "monopoly_manager"):
            return

        mm = game.monopoly_manager
        pw, ph = 560, 420
        px = SCREEN_WIDTH // 2 - pw // 2
        py = SCREEN_HEIGHT // 2 - ph // 2

        # Background overlay
        bg_overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        bg_overlay.fill((0, 0, 0, 160))
        surface.blit(bg_overlay, (0, 0))

        # Main panel
        panel_surf = pygame.Surface((pw, ph), pygame.SRCALPHA)
        panel_surf.fill((22, 25, 34, 245))
        surface.blit(panel_surf, (px, py))
        pygame.draw.rect(surface, (218, 165, 32), (px, py, pw, ph), 2, border_radius=8)

        # Title
        title = self.fonts["large"].render("🏰 GUILD COMMODITY WAREHOUSE & DEEDS", True, (255, 215, 0))
        surface.blit(title, (px + pw // 2 - title.get_width() // 2, py + 16))

        # Close hint
        close_lbl = self.fonts["tiny"].render("[ESC/E] Close", True, (160, 160, 170))
        surface.blit(close_lbl, (px + pw - close_lbl.get_width() - 16, py + 18))

        # --- LEFT COLUMN: WAREHOUSE STOCKPILE ---
        left_w = 250
        left_x = px + 20
        curr_y = py + 56

        wh = mm.warehouse
        cap_txt = f"Stockpile ({wh.get_total_items()}/{wh.capacity})"
        cap_lbl = self.fonts["medium"].render(cap_txt, True, (100, 220, 255))
        surface.blit(cap_lbl, (left_x, curr_y))
        curr_y += 26

        from rpg.monopoly import COMMODITY_MARKET_PRICES, COMMODITY_DISPLAY_NAMES
        for item_id, count in wh.stock.items():
            name = COMMODITY_DISPLAY_NAMES.get(item_id, item_id.capitalize())
            price = COMMODITY_MARKET_PRICES.get(item_id, 5)
            row_bg = pygame.Rect(left_x, curr_y, left_w, 32)
            pygame.draw.rect(surface, (30, 35, 48), row_bg, border_radius=4)
            pygame.draw.rect(surface, (60, 70, 95), row_bg, 1, border_radius=4)

            item_lbl = self.fonts["small"].render(f"{name}: {count}", True, (255, 255, 255))
            surface.blit(item_lbl, (left_x + 8, curr_y + 8))

            val_lbl = self.fonts["tiny"].render(f"@{price}g", True, (255, 215, 0))
            surface.blit(val_lbl, (left_x + left_w - val_lbl.get_width() - 8, curr_y + 10))
            curr_y += 38

        # Bulk Actions: Quick-Deposit, Liquidate All, and Claim All Dividends
        dep_rect = pygame.Rect(left_x, py + ph - 50, 78, 34)
        liq_rect = pygame.Rect(left_x + 84, py + ph - 50, 78, 34)
        claim_rect = pygame.Rect(left_x + 168, py + ph - 50, 82, 34)

        m_pos = pygame.mouse.get_pos()
        is_dep_hover = dep_rect.collidepoint(m_pos)
        is_liq_hover = liq_rect.collidepoint(m_pos)
        is_claim_hover = claim_rect.collidepoint(m_pos)

        pygame.draw.rect(surface, (30, 90, 60) if is_dep_hover else (20, 65, 40), dep_rect, border_radius=5)
        pygame.draw.rect(surface, (100, 240, 140), dep_rect, 1, border_radius=5)
        dep_lbl = self.fonts["tiny"].render("📥 Deposit", True, (255, 255, 255))
        surface.blit(dep_lbl, (dep_rect.centerx - dep_lbl.get_width() // 2, dep_rect.centery - dep_lbl.get_height() // 2))

        pygame.draw.rect(surface, (160, 110, 20) if is_liq_hover else (110, 75, 15), liq_rect, border_radius=5)
        pygame.draw.rect(surface, (255, 215, 0), liq_rect, 1, border_radius=5)
        liq_lbl = self.fonts["tiny"].render("💰 Sell All", True, (255, 255, 255))
        surface.blit(liq_lbl, (liq_rect.centerx - liq_lbl.get_width() // 2, liq_rect.centery - liq_lbl.get_height() // 2))

        pygame.draw.rect(surface, (80, 40, 120) if is_claim_hover else (55, 25, 85), claim_rect, border_radius=5)
        pygame.draw.rect(surface, (200, 140, 255), claim_rect, 1, border_radius=5)
        claim_lbl = self.fonts["tiny"].render("💎 Claim All", True, (255, 255, 255))
        surface.blit(claim_lbl, (claim_rect.centerx - claim_lbl.get_width() // 2, claim_rect.centery - claim_lbl.get_height() // 2))

        # --- RIGHT COLUMN: RESOURCE DEEDS ---
        right_x = px + 290
        right_w = 250
        curr_y = py + 56

        deeds_title = self.fonts["medium"].render("Territorial Deeds", True, (100, 220, 255))
        surface.blit(deeds_title, (right_x, curr_y))
        curr_y += 26

        for deed in mm.deeds.values():
            d_rect = pygame.Rect(right_x, curr_y, right_w, 82)
            pygame.draw.rect(surface, (30, 35, 48), d_rect, border_radius=4)
            border_c = (255, 215, 0) if deed.is_owned else (70, 80, 105)
            pygame.draw.rect(surface, border_c, d_rect, 1, border_radius=4)

            d_name = self.fonts["small"].render(deed.name[:24], True, (255, 230, 100) if deed.is_owned else (255, 255, 255))
            surface.blit(d_name, (right_x + 8, curr_y + 6))

            loc_lbl = self.fonts["tiny"].render(f"📍 {deed.location_name}", True, (180, 180, 190))
            surface.blit(loc_lbl, (right_x + 8, curr_y + 24))

            # Daily yield summary
            yield_str = "+ " + ", ".join(f"{v} {COMMODITY_DISPLAY_NAMES.get(k, k).split()[0]}" for k, v in deed.daily_yield.items()) + "/day"
            y_lbl = self.fonts["tiny"].render(yield_str, True, (100, 230, 120))
            surface.blit(y_lbl, (right_x + 8, curr_y + 42))

            # Status / Buy button
            if deed.is_owned:
                own_lbl = self.fonts["tiny"].render("✅ ACTIVE CONCESSION", True, (255, 215, 0))
                surface.blit(own_lbl, (right_x + 8, curr_y + 60))
            else:
                buy_btn = pygame.Rect(right_x + right_w - 90, curr_y + 54, 82, 22)
                is_buy_hover = buy_btn.collidepoint(pygame.mouse.get_pos())
                pygame.draw.rect(surface, (20, 120, 60) if is_buy_hover else (15, 80, 40), buy_btn, border_radius=3)
                pygame.draw.rect(surface, (100, 240, 140), buy_btn, 1, border_radius=3)
                b_lbl = self.fonts["tiny"].render(f"Buy {deed.cost}g", True, (255, 255, 255))
                surface.blit(b_lbl, (buy_btn.centerx - b_lbl.get_width() // 2, buy_btn.centery - b_lbl.get_height() // 2))

            curr_y += 92
