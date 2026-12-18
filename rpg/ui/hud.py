"""
Echoes of Asterra - UI HUDMixin
HUD, minimap widgets, banners and festival overlays.
"""
import pygame

from typing import Tuple, Any
from rpg.constants import (
    COLOR_WHITE, COLOR_GRAY, COLOR_RED, COLOR_GREEN, COLOR_YELLOW, COLOR_GOLD, COLOR_UI_BG, COLOR_UI_BORDER, COLOR_UI_TEXT, COLOR_UI_HIGHLIGHT, COLOR_BAR_HP, COLOR_BAR_MANA, COLOR_BAR_STAMINA, COLOR_BAR_EXP, STATE_PLAYING, SKILL_FIREBALL, SKILL_ICE_SPIKE, SKILL_HEALING, SKILL_DASH
)
from rpg.settings import SCREEN_WIDTH, SCREEN_HEIGHT


class HUDMixin:
    """HUD, minimap widgets, banners and festival overlays."""

    def show_banner(self, title: str, subtitle: str = "", color: Tuple[int, int, int] = (240, 140, 30), duration: float = 4.0) -> None:
        """Displays a screen-centered top banner message overlay."""
        self.banner_title = title
        self.banner_subtitle = subtitle
        self.banner_color = color
        self.banner_timer = duration
        self.banner_duration = duration

    def draw_banner_notification(self, surface: pygame.Surface, dt: float) -> None:
        """Renders active top banner notification just below HUD at Y=90."""
        if self.banner_timer <= 0:
            return

        self.banner_timer = max(0.0, self.banner_timer - dt)

        # Calculate alpha fade
        alpha = 240
        if self.banner_timer > self.banner_duration - 0.3:
            alpha = int(240 * ((self.banner_duration - self.banner_timer) / 0.3))
        elif self.banner_timer < 0.5:
            alpha = int(240 * (self.banner_timer / 0.5))

        alpha = max(0, min(240, alpha))
        if alpha <= 0:
            return

        t_surf = self.fonts["large"].render(self.banner_title, True, self.banner_color)
        sub_surf = self.fonts["small"].render(self.banner_subtitle, True, (230, 240, 250)) if self.banner_subtitle else None

        req_w = max(t_surf.get_width(), sub_surf.get_width() if sub_surf else 0) + 40
        w = max(420, min(SCREEN_WIDTH - 60, req_w))
        h = 58 if sub_surf else 42
        x = (SCREEN_WIDTH - w) // 2
        y = 90

        banner_bg = pygame.Surface((w, h), pygame.SRCALPHA)
        banner_bg.fill((16, 22, 34, alpha))
        surface.blit(banner_bg, (x, y))

        pygame.draw.rect(surface, (*self.banner_color, alpha), (x, y, w, h), width=2, border_radius=4)

        surface.blit(t_surf, (x + (w - t_surf.get_width()) // 2, y + 6))
        if sub_surf:
            surface.blit(sub_surf, (x + (w - sub_surf.get_width()) // 2, y + 32))

    def _draw_offscreen_boss_indicators(self, surface: pygame.Surface, game: Any) -> None:
        """Renders pulsing danger chevrons on screen borders pointing to offscreen Bosses/Nemesis."""
        if not game or not hasattr(game, "enemies") or not game.enemies or not hasattr(game, "camera"):
            return

        camera_offset = game.camera.get_offset()
        for enemy in game.enemies:
            if getattr(enemy, "hp", 0) <= 0:
                continue
            is_boss = getattr(enemy, "is_boss", False) or getattr(enemy, "is_nemesis", False) or enemy.__class__.__name__ == "ChronoDoppelganger"
            if not is_boss:
                continue

            # Calculate screen coords
            screen_x = enemy.pos.x - camera_offset.x
            screen_y = enemy.pos.y - camera_offset.y

            # Check if offscreen
            if 40 <= screen_x <= SCREEN_WIDTH - 40 and 90 <= screen_y <= SCREEN_HEIGHT - 40:
                continue  # Already visible on camera

            clamped_x = max(50, min(SCREEN_WIDTH - 50, screen_x))
            clamped_y = max(95, min(SCREEN_HEIGHT - 50, screen_y))

            # Calculate distance
            if hasattr(game, "player") and hasattr(game.player, "pos"):
                dx = enemy.pos.x - game.player.pos.x
                dy = enemy.pos.y - game.player.pos.y
                dist_m = int(((dx * dx + dy * dy) ** 0.5) / 16.0)
            else:
                dist_m = 50

            # Pulsing color
            pulse = int((pygame.time.get_ticks() / 250) % 2)
            bg_c = (140, 20, 30) if pulse == 0 else (90, 10, 20)
            border_c = (255, 60, 80)

            badge_w, badge_h = 100, 24
            bx = int(clamped_x - badge_w // 2)
            by = int(clamped_y - badge_h // 2)

            pygame.draw.rect(surface, bg_c, (bx, by, badge_w, badge_h), border_radius=4)
            pygame.draw.rect(surface, border_c, (bx, by, badge_w, badge_h), 1, border_radius=4)

            boss_tag = f"☠️ BOSS {dist_m}m"
            b_lbl = self.fonts["tiny"].render(boss_tag, True, (255, 240, 240))
            surface.blit(b_lbl, (bx + badge_w // 2 - b_lbl.get_width() // 2, by + badge_h // 2 - b_lbl.get_height() // 2))

    def _draw_recall_bar(self, surface: pygame.Surface, player: Any) -> None:
        """Renders the town-return recall channeling progress bar above the HUD."""
        duration = max(0.001, float(getattr(player, "recall_channel_duration", 3.0)))
        remaining = max(0.0, float(getattr(player, "recall_channel_timer", 0.0)))
        ratio = max(0.0, min(1.0, 1.0 - remaining / duration))

        bar_w, bar_h = 280, 16
        bx = (SCREEN_WIDTH - bar_w) // 2
        by = 96

        label_font = self.fonts.get("small")
        label = label_font.render(f"✨ Returning to Asterra Village... {remaining:.1f}s", True, (180, 235, 255))
        surface.blit(label, (bx + (bar_w - label.get_width()) // 2, by - 18))

        pygame.draw.rect(surface, (20, 28, 42), (bx - 2, by - 2, bar_w + 4, bar_h + 4), border_radius=5)
        pygame.draw.rect(surface, (30, 42, 60), (bx, by, bar_w, bar_h), border_radius=4)
        if ratio > 0:
            fill = pygame.Rect(bx, by, max(2, int(bar_w * ratio)), bar_h)
            pygame.draw.rect(surface, (0, 200, 255), fill, border_radius=4)
        pygame.draw.rect(surface, (120, 220, 255), (bx - 2, by - 2, bar_w + 4, bar_h + 4), 1, border_radius=5)

    def draw_hud(self, surface: pygame.Surface, player: Any, game: Any = None) -> None:
        """Renders standard top-left health/mana bars, location badges, active buffs, and offscreen danger chevrons with modular HUD declutter modes."""
        if self.hud_mode == "hidden":
            # Recall channel bar is still shown during hidden mode for vital feedback
            if getattr(player, "is_channeling_recall", False):
                self._draw_recall_bar(surface, player)
            return

        # Draw offscreen boss danger indicators
        if game:
            self._draw_offscreen_boss_indicators(surface, game)

        if self.hud_mode == "minimal":
            # Minimal compact floating bars in top-left with no backdrop bar
            self._draw_hud_bar(surface, 20, 16, 160, 14, player.hp, player.max_hp, COLOR_BAR_HP, "HP")
            self._draw_hud_bar(surface, 20, 34, 160, 10, player.mana, player.max_mana, COLOR_BAR_MANA, "MP")
            self._draw_hud_bar(surface, 20, 48, 160, 10, player.stamina, player.max_stamina, COLOR_BAR_STAMINA, "STAM")
            if getattr(player, "is_channeling_recall", False):
                self._draw_recall_bar(surface, player)
            return

        # HUD Panel background
        bg_bar = pygame.Surface((SCREEN_WIDTH, 80))
        bg_bar.fill((20, 22, 28))
        pygame.draw.line(bg_bar, COLOR_UI_BORDER, (0, 79), (SCREEN_WIDTH, 79), 2)
        surface.blit(bg_bar, (0, 0))

        # Check recall bar
        if getattr(player, "is_channeling_recall", False):
            self._draw_recall_bar(surface, player)

        # 1. HP Bar
        self._draw_hud_bar(surface, 20, 16, 200, 16, player.hp, player.max_hp, COLOR_BAR_HP, "HP")
        # 2. Mana Bar
        self._draw_hud_bar(surface, 20, 38, 200, 12, player.mana, player.max_mana, COLOR_BAR_MANA, "MP")
        # 3. Stamina Bar
        self._draw_hud_bar(surface, 20, 56, 200, 12, player.stamina, player.max_stamina, COLOR_BAR_STAMINA, "STAM")

        # 4. XP Bar (faded thin strip along very top of screen)
        xp_ratio = player.xp / max(1, player.xp_needed)
        pygame.draw.rect(surface, (40, 20, 40), (0, 0, SCREEN_WIDTH, 4))
        pygame.draw.rect(surface, COLOR_BAR_EXP, (0, 0, int(SCREEN_WIDTH * xp_ratio), 4))

        # 5. Level & Gold Text
        lvl_txt = self.fonts["medium"].render(f"Level {player.level}", True, COLOR_WHITE)
        gold_txt = self.fonts["medium"].render(f"Gold: {player.gold}g", True, COLOR_YELLOW)
        surface.blit(lvl_txt, (240, 14))
        surface.blit(gold_txt, (240, 36))

        # 5b. Current Map Location Name & Safe Zone Save Indicator
        if game and hasattr(game, 'world_manager'):
            map_name = game.world_manager.current_map_name.replace("_", " ").title()
            depth_str = f" (F{game.world_manager.dungeon_depth})" if game.world_manager.current_map_name == "crypt" else ""

            can_save = False
            if hasattr(game, "is_save_allowed"):
                can_save, _ = game.is_save_allowed()

            loc_txt = self.fonts["small"].render(f">> {map_name}{depth_str}", True, (180, 200, 220))
            surface.blit(loc_txt, (240, 56))

            save_badge_c = (80, 240, 120) if can_save else (240, 140, 120)
            save_badge_txt = "🛡️ Safe [ESC]" if can_save else "⚔️ Hostile"
            s_badge = self.fonts["tiny"].render(save_badge_txt, True, save_badge_c)
            surface.blit(s_badge, (330, 58))

            # 5b2. Sunken Mire Tide & Rot Badge
            if game.world_manager.current_map_name == "sunken_mire" and hasattr(game, "mire_manager") and game.mire_manager:
                mm = game.mire_manager
                t_phase = mm.tide_phase.upper()
                w_lvl = int(mm.water_level * 100)
                tide_col = (60, 180, 255) if mm.tide_phase in ["high", "rising"] else (255, 200, 80)
                tide_badge = pygame.Rect(380, 52, 136, 22)
                pygame.draw.rect(surface, (20, 25, 35), tide_badge, border_radius=3)
                pygame.draw.rect(surface, tide_col, tide_badge, 1, border_radius=3)
                t_txt = self.fonts["tiny"].render(f"🌊 TIDE: {t_phase} ({w_lvl}%)", True, tide_col)
                surface.blit(t_txt, (386, 56))

                r_lvl = int(mm.rot_level)
                rot_col = (255, 80, 80) if r_lvl >= 60 else (160, 240, 100)
                rot_badge = pygame.Rect(380, 78, 136, 20)
                pygame.draw.rect(surface, (25, 20, 30), rot_badge, border_radius=3)
                pygame.draw.rect(surface, rot_col, rot_badge, 1, border_radius=3)
                r_txt = self.fonts["tiny"].render(f"☣️ ROT: {r_lvl}%", True, rot_col)
                surface.blit(r_txt, (386, 81))

            # 5b3. Conspiracy Syndicate Countdown Badge
            if hasattr(game, "conspiracy_manager") and game.conspiracy_manager:
                cm = game.conspiracy_manager
                c_inf = int(cm.syndicate_influence)
                coup_day = cm.current_day
                consp_col = (255, 80, 80) if c_inf >= 50 or cm.days_until_coup <= 5 else (200, 160, 255)
                c_badge = pygame.Rect(240, 78, 134, 20)
                pygame.draw.rect(surface, (25, 20, 30), c_badge, border_radius=3)
                pygame.draw.rect(surface, consp_col, c_badge, 1, border_radius=3)
                c_txt = self.fonts["tiny"].render(f"🕵️ COUP: D{coup_day}/30 ({c_inf}%)", True, consp_col)
                surface.blit(c_txt, (244, 81))

        # 5b3. Active Alchemical Elixir Buff Badges
        buff_x = 524
        if getattr(player, "waterstrider_timer", 0.0) > 0:
            w_sec = int(player.waterstrider_timer)
            w_badge = pygame.Rect(buff_x, 52, 110, 22)
            pygame.draw.rect(surface, (15, 30, 45), w_badge, border_radius=3)
            pygame.draw.rect(surface, (0, 220, 255), w_badge, 1, border_radius=3)
            w_txt = self.fonts["tiny"].render(f"💧 STRIDER {w_sec}s", True, (160, 240, 255))
            surface.blit(w_txt, (buff_x + 6, 56))
            buff_x += 116

        if getattr(player, "cleansing_draught_timer", 0.0) > 0:
            c_sec = int(player.cleansing_draught_timer)
            c_badge = pygame.Rect(buff_x, 52, 115, 22)
            pygame.draw.rect(surface, (20, 40, 25), c_badge, border_radius=3)
            pygame.draw.rect(surface, (100, 255, 120), c_badge, 1, border_radius=3)
            c_txt = self.fonts["tiny"].render(f"🧪 CLEANSE {c_sec}s", True, (160, 255, 180))
            surface.blit(c_txt, (buff_x + 6, 56))
            buff_x += 121

        if getattr(player, "leyline_surge_timer", 0.0) > 0:
            s_sec = int(player.leyline_surge_timer)
            s_badge = pygame.Rect(buff_x, 52, 105, 22)
            pygame.draw.rect(surface, (40, 30, 15), s_badge, border_radius=3)
            pygame.draw.rect(surface, (255, 220, 40), s_badge, 1, border_radius=3)
            s_txt = self.fonts["tiny"].render(f"⚡ SURGE {s_sec}s", True, (255, 240, 160))
            surface.blit(s_txt, (buff_x + 6, 56))
            buff_x += 111

        # 5c. Harvest Moon / Stardew Valley Time & Season HUD Clock Card
        self._draw_harvest_moon_clock(surface, game)

        # 5d. Combo Counter overlay
        if getattr(player, "combo_count", 0) > 1 and getattr(player, "combo_timer", 0) > 0:
            cb_str = f"COMBO x{player.combo_count}!"
            cb_lbl = self.fonts["large"].render(cb_str, True, COLOR_YELLOW)
            surface.blit(cb_lbl, (SCREEN_WIDTH // 2 - cb_lbl.get_width() // 2, 88))

        # 5e. Quick Skill Hotkeys (Far Right: Q, E, C, X)
        box_sz = 34
        box_gap = 38
        hx = SCREEN_WIDTH - 162
        hy = 14

        skills_layout = [
            ("Q", "Fireb", player.skill_manager.skills[SKILL_FIREBALL]),
            ("E", "IceSp", player.skill_manager.skills[SKILL_ICE_SPIKE]),
            ("C", "Heal", player.skill_manager.skills[SKILL_HEALING]),
            ("X", "Dash", player.skill_manager.skills[SKILL_DASH])
        ]

        for idx, (key, label, skill) in enumerate(skills_layout):
            sx = hx + idx * box_gap
            sy = hy
            box = pygame.Rect(sx, sy, box_sz, box_sz)
            pygame.draw.rect(surface, COLOR_UI_BG[:3], box, border_radius=4)

            border_c = COLOR_UI_HIGHLIGHT if skill.unlocked else COLOR_GRAY
            pygame.draw.rect(surface, border_c, box, 1 if skill.timer <= 0 else 2, border_radius=4)

            if skill.unlocked and skill.timer > 0:
                cooldown_ratio = skill.timer / skill.cooldown
                shader_h = int(box_sz * cooldown_ratio)
                pygame.draw.rect(surface, (100, 10, 10, 180), (sx, sy + box_sz - shader_h, box_sz, shader_h), border_radius=4)
                cd_lbl = self.fonts["tiny"].render(f"{skill.timer:.1f}s", True, COLOR_RED)
                surface.blit(cd_lbl, (sx + box_sz // 2 - cd_lbl.get_width() // 2, sy + 10))
            else:
                lbl = self.fonts["tiny"].render(label[:4], True, COLOR_UI_TEXT if skill.unlocked else COLOR_GRAY)
                surface.blit(lbl, (sx + box_sz // 2 - lbl.get_width() // 2, sy + 14))

            num_lbl = self.fonts["tiny"].render(key, True, COLOR_WHITE)
            surface.blit(num_lbl, (sx + 2, sy + 1))

        # 5f. Quick Item Consumable Hotbar (Keys 1-4, positioned directly to the left of Skills)
        item_hx = hx - 160
        item_hy = hy
        if hasattr(player.inventory, "quick_slots"):
            for s_num in range(1, 5):
                sx = item_hx + (s_num - 1) * box_gap
                sy = item_hy
                box = pygame.Rect(sx, sy, box_sz, box_sz)
                pygame.draw.rect(surface, (25, 28, 38), box, border_radius=4)

                bound_name = player.inventory.quick_slots.get(s_num)
                found_item = None
                if bound_name:
                    for it in player.inventory.slots:
                        if it and it.name == bound_name:
                            found_item = it
                            break

                if found_item:
                    icon_img = pygame.transform.scale(found_item.icon, (20, 20))
                    surface.blit(icon_img, (sx + 7, sy + 7))
                    pygame.draw.rect(surface, (255, 215, 0), box, 1, border_radius=4)
                    if found_item.quantity > 1:
                        q_lbl = self.fonts["tiny"].render(str(found_item.quantity), True, COLOR_WHITE)
                        surface.blit(q_lbl, (sx + box_sz - q_lbl.get_width() - 2, sy + box_sz - q_lbl.get_height() - 1))
                else:
                    pygame.draw.rect(surface, (60, 65, 75), box, 1, border_radius=4)
                    if bound_name:
                        name_sub = self.fonts["tiny"].render(bound_name[:3], True, (130, 130, 130))
                        surface.blit(name_sub, (sx + 3, sy + 14))

                key_lbl = self.fonts["tiny"].render(f"[{s_num}]", True, (255, 215, 0) if found_item else (150, 150, 150))
                surface.blit(key_lbl, (sx + 2, sy + 1))

        # 6. Dynamic Boss HP & Posture Stagger Bar (when boss enemy is present)
        if game and hasattr(game, "enemies"):
            boss = next((e for e in game.enemies if getattr(e, "enemy_key", "") in ["boss", "demon_lord", "dragon"] or getattr(e, "name", "").startswith("Shadow") or getattr(e, "is_boss", False)), None)
            if boss and getattr(boss, "hp", 0) > 0:
                bw, bh = 420, 16
                bx = SCREEN_WIDTH // 2 - bw // 2
                by = SCREEN_HEIGHT - 65
                self._draw_hud_bar(surface, bx, by, bw, bh, boss.hp, boss.max_hp, COLOR_RED, f"BOSS: {boss.name.upper()}")
                stagger_pct = max(0.0, min(1.0, boss.poise / max(1.0, boss.max_poise)))
                stagger_bar_box = pygame.Rect(bx, by + 18, bw, 8)
                pygame.draw.rect(surface, (40, 40, 20), stagger_bar_box, border_radius=2)
                fill_w = int(bw * (1.0 - stagger_pct))
                if getattr(boss, "is_staggered", False):
                    pygame.draw.rect(surface, COLOR_YELLOW, (bx, by + 18, bw, 8), border_radius=2)
                    stg_lbl = self.fonts["tiny"].render("STAGGERED! (TAKING 2x DAMAGE)", True, COLOR_YELLOW)
                    surface.blit(stg_lbl, (bx + bw // 2 - stg_lbl.get_width() // 2, by + 28))
                else:
                    pygame.draw.rect(surface, (255, 180, 40), (bx, by + 18, fill_w, 8), border_radius=2)
                pygame.draw.rect(surface, COLOR_UI_BORDER, stagger_bar_box, 1, border_radius=2)

        # 7. Style Scoring Combat HUD (only during active combat)
        if game and hasattr(game, "style_scoring"):
            self._draw_style_scoring_hud(surface, player, game)

        # 8. Companion Party HUD Widget
        self._draw_companion_hud(surface, game)

        # 9. Caravan Ambush Emergency HUD Badge
        self._draw_caravan_ambush_hud(surface, game)

        # 10. Cataclysm Epoch HUD Indicator Badge (Pillar #4)
        self._draw_epoch_hud(surface, game)

    def _draw_epoch_hud(self, surface: pygame.Surface, game: Any) -> None:
        """Renders an active Cataclysm Epoch indicator badge on the top HUD if an epoch is active."""
        if not game or not hasattr(game, "epoch_manager"):
            return
        em = game.epoch_manager
        if not em or em.current_epoch == "standard":
            return

        epoch_data = em.get_current_epoch_data()
        badge_w, badge_h = 240, 22
        badge_x = SCREEN_WIDTH // 2 - badge_w // 2
        badge_y = 78

        epoch_icon = "🌊" if em.current_epoch == "deluge" else ("🔥" if em.current_epoch == "scorched" else "❄️")
        bg_col = (20, 80, 140, 210) if em.current_epoch == "deluge" else ((140, 50, 20, 210) if em.current_epoch == "scorched" else (40, 100, 150, 210))
        border_col = (100, 220, 255) if em.current_epoch == "deluge" else ((255, 160, 40) if em.current_epoch == "scorched" else (200, 240, 255))

        badge_bg = pygame.Surface((badge_w, badge_h), pygame.SRCALPHA)
        badge_bg.fill(bg_col)
        surface.blit(badge_bg, (badge_x, badge_y))
        pygame.draw.rect(surface, border_col, (badge_x, badge_y, badge_w, badge_h), 1, border_radius=4)

        text = f"{epoch_icon} EPOCH: {epoch_data.name.split('(')[0].strip()}"
        lbl = self.fonts["tiny"].render(text, True, (255, 255, 255))
        surface.blit(lbl, (badge_x + badge_w // 2 - lbl.get_width() // 2, badge_y + 4))

    def _draw_caravan_ambush_hud(self, surface: pygame.Surface, game: Any) -> None:
        """Renders emergency flashing warning badge if a trade caravan is currently under bandit attack."""
        if not game:
            return
        caravan_mgr = getattr(game, "caravan_manager", None)
        if not caravan_mgr and hasattr(game, "living_world"):
            caravan_mgr = getattr(game.living_world, "caravans", None)
        if not caravan_mgr or not caravan_mgr.active_ambushes:
            return

        # Display for first active ambush
        ambush = list(caravan_mgr.active_ambushes.values())[0]
        zone_name = str(ambush.get("target", "Wilds")).capitalize()
        timer_left = int(ambush.get("ambush_timer", 60))
        raiders = ambush.get("raiders_count", 3)

        # Flashing red/yellow alert badge at top center
        badge_w, badge_h = 340, 26
        badge_x = SCREEN_WIDTH // 2 - badge_w // 2
        badge_y = 52

        import time
        flash = int(time.time() * 4) % 2 == 0
        bg_col = (180, 40, 40, 220) if flash else (120, 30, 30, 200)
        border_col = (255, 215, 0) if flash else (255, 80, 80)

        badge_bg = pygame.Surface((badge_w, badge_h), pygame.SRCALPHA)
        badge_bg.fill(bg_col)
        surface.blit(badge_bg, (badge_x, badge_y))
        pygame.draw.rect(surface, border_col, (badge_x, badge_y, badge_w, badge_h), 2, border_radius=4)

        text = f"⚠️ CARAVAN ATTACKED! {zone_name} ({timer_left}s, {raiders} Raiders)"
        lbl = self.fonts["tiny"].render(text, True, (255, 255, 255))
        surface.blit(lbl, (badge_x + badge_w // 2 - lbl.get_width() // 2, badge_y + 6))

    def _draw_companion_hud(self, surface: pygame.Surface, game: Any) -> None:
        """Renders active party companion status card under the left HUD."""
        if not game or not hasattr(game, "companion_manager") or not game.companion_manager:
            return
        active_comp = game.companion_manager.get_active_companion()
        if not active_comp or not active_comp.is_in_party:
            return

        comp_w, comp_h = 160, 42
        comp_rect = pygame.Rect(20, 88, comp_w, comp_h)
        pygame.draw.rect(surface, (25, 28, 35), comp_rect, border_radius=4)
        pygame.draw.rect(surface, COLOR_UI_BORDER, comp_rect, 1, border_radius=4)

        mode_colors = {
            "attack": (255, 120, 100),
            "tank": (100, 180, 255),
            "heal": (100, 255, 140)
        }
        c_name_lbl = self.fonts["tiny"].render(f"🤝 {active_comp.name} (Lv.{active_comp.level})", True, COLOR_WHITE)
        m_color = mode_colors.get(active_comp.mode, COLOR_WHITE)
        mode_lbl = self.fonts["tiny"].render(f"[{active_comp.mode.upper()[:3]}]", True, m_color)
        surface.blit(c_name_lbl, (26, 92))
        surface.blit(mode_lbl, (comp_rect.right - mode_lbl.get_width() - 6, 92))

        # Mini HP Bar
        bar_w, bar_h = 148, 6
        bx, by = 26, 114
        pygame.draw.rect(surface, (15, 17, 22), (bx, by, bar_w, bar_h), border_radius=2)
        hp_ratio = max(0.0, min(1.0, active_comp.hp / float(active_comp.max_hp)))
        pygame.draw.rect(surface, (60, 200, 80), (bx, by, int(bar_w * hp_ratio), bar_h), border_radius=2)

    def draw_festival_minigame_overlay(self, surface: pygame.Surface, game: Any) -> None:
        """Renders the active seasonal festival minigame modal overlay."""
        minigame_id = getattr(self, "active_festival_minigame", None)
        if not minigame_id or not hasattr(game, "festival_manager") or not game.festival_manager:
            return

        fm = game.festival_manager
        pw, ph = 420, 260
        px = (SCREEN_WIDTH - pw) // 2
        py = (SCREEN_HEIGHT - ph) // 2
        box = pygame.Rect(px, py, pw, ph)

        pygame.draw.rect(surface, (20, 22, 30), box, border_radius=8)
        pygame.draw.rect(surface, COLOR_GOLD, box, 2, border_radius=8)

        cls_hint = self.fonts["tiny"].render("[ESC] Exit", True, COLOR_GRAY)
        surface.blit(cls_hint, (px + pw - cls_hint.get_width() - 12, py + 12))

        if minigame_id == "archery":
            hdr = self.fonts["medium"].render("🎯 Village Festival Archery Contest", True, COLOR_GOLD)
            surface.blit(hdr, (px + 16, py + 16))

            desc = self.fonts["small"].render(f"Arrows Remaining: {fm.archery_shots_left} / 5  •  Score: {fm.archery_accumulated_score}", True, COLOR_WHITE)
            surface.blit(desc, (px + 16, py + 50))

            dt = getattr(game, "dt", 0.016)
            gauge_speed = getattr(self, "archery_gauge_speed", 1.8)
            gauge_dir = getattr(self, "archery_gauge_dir", 1)
            gauge_pos = getattr(self, "archery_gauge_pos", 0.5) + gauge_dir * gauge_speed * dt
            if gauge_pos >= 1.0:
                gauge_pos = 1.0
                gauge_dir = -1
            elif gauge_pos <= 0.0:
                gauge_pos = 0.0
                gauge_dir = 1
            self.archery_gauge_pos = gauge_pos
            self.archery_gauge_dir = gauge_dir

            gx, gy = px + 30, py + 90
            gw, gh = 360, 28
            pygame.draw.rect(surface, (35, 38, 48), (gx, gy, gw, gh), border_radius=4)
            pygame.draw.rect(surface, (80, 85, 95), (gx, gy, gw, gh), 1, border_radius=4)

            bx_start = gx + int(gw * 0.45)
            bx_w = int(gw * 0.10)
            pygame.draw.rect(surface, (255, 215, 0), (bx_start, gy, bx_w, gh), border_radius=2)

            ix_start = gx + int(gw * 0.35)
            ix_w = int(gw * 0.30)
            pygame.draw.rect(surface, (100, 200, 255), (ix_start, gy, ix_w, gh), 2, border_radius=2)

            mx = gx + int(gw * gauge_pos)
            pygame.draw.line(surface, (255, 60, 60), (mx, gy - 6), (mx, gy + gh + 6), 4)

            prompt = self.fonts["medium"].render("Press [SPACE] or [J] to Shoot!", True, COLOR_YELLOW)
            surface.blit(prompt, (px + pw // 2 - prompt.get_width() // 2, py + 160))

        elif minigame_id == "harvest":
            hdr = self.fonts["medium"].render("🌾 Village Harvest Sprint", True, COLOR_GREEN)
            surface.blit(hdr, (px + 16, py + 16))

            dt = getattr(game, "dt", 0.016)
            self.harvest_sprint_timer = max(0.0, getattr(self, "harvest_sprint_timer", 15.0) - dt)
            time_left = self.harvest_sprint_timer
            crops = getattr(self, "harvest_sprint_crops", 0)

            t_lbl = self.fonts["medium"].render(f"Time Left: {time_left:.1f}s", True, COLOR_RED if time_left < 5.0 else COLOR_WHITE)
            c_lbl = self.fonts["medium"].render(f"Crops Gathered: {crops} / 8", True, COLOR_YELLOW)
            surface.blit(t_lbl, (px + 16, py + 52))
            surface.blit(c_lbl, (px + 16, py + 86))

            bar_w, bar_h = 360, 20
            bx, by = px + 30, py + 130
            pygame.draw.rect(surface, (35, 38, 48), (bx, by, bar_w, bar_h), border_radius=4)
            pygame.draw.rect(surface, (60, 200, 80), (bx, by, int(bar_w * (crops / 8.0)), bar_h), border_radius=4)

            if time_left <= 0.0:
                res = fm.finalize_minigame_score("harvest", fm.evaluate_harvest_sprint(crops, 0.0), season=game.world_state.season, player=game.player)
                self.active_festival_minigame = None
                self.show_banner("HARVEST SPRINT COMPLETE", f"Score: {res['score']} ({res['tier']} Tier)! +{res['gold']}g", color=(100, 255, 100))
            else:
                prompt = self.fonts["medium"].render("Mash [F] / [SPACE] to Harvest Crops!", True, COLOR_WHITE)
                surface.blit(prompt, (px + pw // 2 - prompt.get_width() // 2, py + 180))

        elif minigame_id == "feast":
            hdr = self.fonts["medium"].render("🍖 Dennis's Feast & Brew Challenge", True, (255, 160, 80))
            surface.blit(hdr, (px + 16, py + 16))

            score_txt = self.fonts["small"].render(f"Your Score: {fm.feast_player_score}  •  Dennis Target: {fm.feast_dennis_score}", True, COLOR_WHITE)
            surface.blit(score_txt, (px + 16, py + 50))

            f_lbl = self.fonts["small"].render(f"Fullness: {fm.feast_player_fullness} / 100", True, COLOR_RED if fm.feast_player_fullness > 80 else COLOR_YELLOW)
            surface.blit(f_lbl, (px + 16, py + 76))

            bar_w, bar_h = 360, 16
            bx, by = px + 30, py + 98
            pygame.draw.rect(surface, (35, 38, 48), (bx, by, bar_w, bar_h), border_radius=3)
            f_color = COLOR_RED if fm.feast_player_fullness > 80 else (255, 180, 40)
            pygame.draw.rect(surface, f_color, (bx, by, int(bar_w * min(1.0, fm.feast_player_fullness / 100.0)), bar_h), border_radius=3)
            pygame.draw.rect(surface, (80, 85, 95), (bx, by, bar_w, bar_h), 1, border_radius=3)

            opts = [
                ("[1] Roast Boar (+25 pts, +22 Fullness)", (255, 200, 120)),
                ("[2] Honey Mead (+15 pts, +14 Fullness)", (255, 220, 140)),
                ("[3] Pace Yourself (+5 pts, -12 Fullness)", (140, 220, 180)),
                ("[4/Space] Pass / Lock In Score", COLOR_WHITE)
            ]
            for idx, (opt_txt, opt_col) in enumerate(opts):
                o_lbl = self.fonts["tiny"].render(opt_txt, True, opt_col)
                surface.blit(o_lbl, (px + 30, py + 130 + idx * 24))

    def _draw_style_scoring_hud(self, surface: pygame.Surface, player: Any, game: Any) -> None:
        """
        Renders a compact combat style meter in the top-right area (below skill hotbar).
        Shows current grade letter, combo count, and style meter fill.
        Only visible when player is in active combat.
        """
        if not hasattr(game, "style_scoring"):
            return

        # Only show during active combat
        if getattr(player, "out_of_combat_timer", 5.0) > 2.0:
            return

        ss = game.style_scoring
        grade = ss.evaluate()
        grade_color = ss.get_grade_color()

        # Position: below skill hotbar on the right
        panel_w, panel_h = 110, 50
        px = SCREEN_WIDTH - panel_w - 12
        py = 68

        # Semi-transparent panel background
        panel_surf = pygame.Surface((panel_w, panel_h), pygame.SRCALPHA)
        panel_surf.fill((15, 18, 25, 180))
        pygame.draw.rect(panel_surf, grade_color + (160,), (0, 0, panel_w, panel_h), 1, border_radius=5)
        surface.blit(panel_surf, (px, py))

        # Grade letter (large, left side)
        grade_lbl = self.fonts["large"].render(grade, True, grade_color)
        surface.blit(grade_lbl, (px + 8, py + 6))

        # "RANK" tiny label above grade
        rank_lbl = self.fonts["tiny"].render("RANK", True, (140, 150, 170))
        surface.blit(rank_lbl, (px + 8, py + 2))

        # Combo counter (right side)
        combo = getattr(player, "combo_count", 0)
        if combo > 0:
            combo_lbl = self.fonts["medium"].render(f"x{combo}", True, COLOR_YELLOW)
            surface.blit(combo_lbl, (px + 48, py + 8))

        # Style meter bar (bottom strip)
        bar_x = px + 4
        bar_y = py + panel_h - 10
        bar_w = panel_w - 8
        bar_h = 5

        # Calculate score as 0-100 for the bar fill
        score = 0.0
        score += min(25.0, ss.max_combo * 5.0)
        score += min(20.0, ss.perfect_dodges * 10.0)
        score += min(20.0, ss.parries * 10.0)
        score += min(15.0, ss.elemental_reactions * 7.5)
        score += min(10.0, ss.finishers_landed * 5.0)
        score -= ss.hits_taken * 5.0
        score = max(0.0, min(100.0, score))

        ratio = score / 100.0
        pygame.draw.rect(surface, (30, 30, 40), (bar_x, bar_y, bar_w, bar_h), border_radius=2)
        fill_w = int(bar_w * ratio)
        if fill_w > 0:
            pygame.draw.rect(surface, grade_color, (bar_x, bar_y, fill_w, bar_h), border_radius=2)

        # Kills counter
        if ss.kills > 0:
            kill_lbl = self.fonts["tiny"].render(f"Kills:{ss.kills}", True, (180, 200, 220))
            surface.blit(kill_lbl, (px + 48, py + 30))

    def _draw_harvest_moon_clock(self, surface: pygame.Surface, game: Any) -> None:
        """
        Renders a Harvest Moon / Stardew Valley style time & season HUD clock.
        Displays season badge, day/year counter, 12h digital clock, and Sun/Moon icon.
        """
        if not game or not hasattr(game, "world_state"):
            return

        ws = game.world_state
        tod = getattr(ws, "time_of_day", 12.0)
        day = getattr(ws, "day", 1)
        season = str(getattr(ws, "season", "spring")).upper()

        # Calculate time components (12-hour format)
        hours = int(tod) % 24
        mins = int((tod % 1.0) * 60)
        period = "AM" if hours < 12 else "PM"
        display_h = 12 if hours in [0, 12] else hours % 12
        clock_str = f"{display_h:02d}:{mins:02d} {period}"

        # Calculate season & year
        day_of_season = (day - 1) % 30 + 1
        year = (day - 1) // 120 + 1

        # Position unified Clock & Weather box at top center (Compact 188x44)
        box_w, box_h = 188, 44
        bx = SCREEN_WIDTH // 2 - box_w // 2
        by = 10

        # Draw retro brass/wooden frame
        frame_rect = pygame.Rect(bx, by, box_w, box_h)
        pygame.draw.rect(surface, (25, 22, 30), frame_rect, border_radius=6)
        pygame.draw.rect(surface, (210, 170, 60), frame_rect, 2, border_radius=6)

        # Season colors and badge text
        season_colors = {
            "SPRING": (120, 220, 140),  # Fresh Green
            "SUMMER": (255, 210, 60),   # Sun Yellow
            "AUTUMN": (230, 130, 50),   # Crimson Orange
            "WINTER": (120, 200, 255)   # Ice Blue
        }
        s_color = season_colors.get(season, (200, 200, 200))

        # 1. Season & Day Line (e.g., "SPRING 12")
        season_str = f"{season[:3]} {day_of_season} · Yr {year}"
        s_lbl = self.fonts["tiny"].render(season_str, True, s_color)
        surface.blit(s_lbl, (bx + 8, by + 5))

        # 2. Digital Clock Line (e.g., "08:30 AM")
        t_lbl = self.fonts["small"].render(clock_str, True, COLOR_WHITE)
        surface.blit(t_lbl, (bx + 8, by + 22))

        # 3. Sun / Moon Icon
        icon_cx = bx + 96
        icon_cy = by + 28
        is_day = 6 <= hours < 18

        if is_day:
            pygame.draw.circle(surface, (255, 220, 50), (icon_cx, icon_cy), 5)
            pygame.draw.circle(surface, (255, 240, 150), (icon_cx, icon_cy), 3)
        else:
            pygame.draw.circle(surface, (200, 230, 255), (icon_cx, icon_cy), 5)
            pygame.draw.circle(surface, (25, 22, 30), (icon_cx - 2, icon_cy - 1), 4)

        # Subtle Vertical Divider
        pygame.draw.line(surface, (65, 70, 85), (bx + 110, by + 6), (bx + 110, by + 38), 1)

        # 4. Integrated Weather Pill (Right side of card)
        w_info = game.weather.get_weather_info() if hasattr(game, "weather") else {
            "name": "Clear Weather", "label": "CLEAR", "icon": "☀️",
            "color": (255, 220, 100), "effects": ["☀️ Sunlit baseline environment"]
        }
        w_rect = pygame.Rect(bx + 114, by + 5, 68, 34)
        pygame.draw.rect(surface, (18, 20, 28), w_rect, border_radius=4)
        pygame.draw.rect(surface, w_info["color"], w_rect, 1, border_radius=4)

        w_txt = f"{w_info['icon']} {w_info['label'][:5]}"
        w_lbl = self.fonts["tiny"].render(w_txt, True, w_info["color"])
        surface.blit(w_lbl, (w_rect.x + (w_rect.w - w_lbl.get_width()) // 2, w_rect.y + 4))

        sub_lbl = self.fonts["tiny"].render("WEATHER", True, (140, 150, 170))
        surface.blit(sub_lbl, (w_rect.x + (w_rect.w - sub_lbl.get_width()) // 2, w_rect.y + 18))

        # 5. Active Greed Curse HUD Badge (if player challenged Greed Altar)
        if hasattr(game, "player") and getattr(game.player, "greed_curse_active", False):
            gb_rect = pygame.Rect(bx + box_w + 10, by + 10, 160, 32)
            pygame.draw.rect(surface, (45, 12, 18), gb_rect, border_radius=4)
            pygame.draw.rect(surface, (255, 60, 60), gb_rect, 1, border_radius=4)
            g_txt = self.fonts["small"].render("GREED CURSE ACTIVATED", True, (255, 180, 60))
            sub_txt = self.fonts["small"].render("ATK +50% | Loot x2", True, (255, 220, 220))
            surface.blit(g_txt, (gb_rect.x + 8, gb_rect.y + 2))
            surface.blit(sub_txt, (gb_rect.x + 8, gb_rect.y + 16))

        # 6. Weather Hover Tooltip Window Check (Triggers when hovering over Weather Pill or Clock Card)
        mx, my = pygame.mouse.get_pos()
        if w_rect.collidepoint(mx, my) or frame_rect.collidepoint(mx, my):
            effects = w_info["effects"]
            tw = 230
            th = 34 + len(effects) * 20 + 8
            tx = max(10, min(SCREEN_WIDTH - tw - 10, bx + box_w // 2 - tw // 2))
            ty = by + box_h + 6

            tip_surf = pygame.Surface((tw, th), pygame.SRCALPHA)
            tip_surf.fill((15, 18, 26, 240))
            surface.blit(tip_surf, (tx, ty))

            pygame.draw.rect(surface, w_info["color"], (tx, ty, tw, th), 2, border_radius=6)

            # Tooltip Header
            hdr_lbl = self.fonts["small"].render(w_info["name"].upper(), True, w_info["color"])
            surface.blit(hdr_lbl, (tx + 10, ty + 8))

            pygame.draw.line(surface, (70, 80, 100), (tx + 8, ty + 28), (tx + tw - 8, ty + 28), 1)

            # Tooltip Bullet Points
            ey = ty + 34
            for eff in effects:
                e_lbl = self.fonts["tiny"].render(eff, True, COLOR_WHITE)
                surface.blit(e_lbl, (tx + 12, ey))
                ey += 20

    def draw_quest_tracker_widget(self, surface: pygame.Surface, game: Any) -> None:
        """Renders small active quest overlay widget on the right side of the screen."""
        if not hasattr(game, "quest_manager"):
            return

        quest = game.quest_manager.get_tracked_quest()
        if not quest:
            return

        w = 210
        padding = 8
        line_h = 18

        # Calculate dynamic box height
        h = 28 + len(quest.objectives) * line_h + 8

        # Position right side below minimap
        x = SCREEN_WIDTH - w - 10
        y = 290 if getattr(game, "minimap_enabled", True) else 90

        # Background translucent box
        bg_surf = pygame.Surface((w, h), pygame.SRCALPHA)
        bg_surf.fill((16, 20, 28, 200))
        surface.blit(bg_surf, (x, y))
        pygame.draw.rect(surface, (70, 90, 120), (x, y, w, h), 1, border_radius=4)

        # Header title
        title_txt = f"★ {quest.title}" if game.quest_manager.tracked_quest_id == quest.id else f"Quest: {quest.title}"
        if len(title_txt) > 23:
            title_txt = title_txt[:21] + ".."
        title_lbl = self.fonts["small"].render(title_txt, True, (240, 210, 100))
        surface.blit(title_lbl, (x + padding, y + 6))

        # Waypoint Compass Direction Needle & Distance Calculation
        landmark_coords = {
            "silas": (400, 300), "town": (400, 300), "village": (400, 300),
            "dennis": (450, 260), "forge": (450, 260), "elder": (360, 240),
            "guild": (360, 240), "crypt": (960, 200), "dungeon": (960, 200),
            "cavern": (960, 200), "mire": (800, 800), "sunken": (800, 800),
            "outpost": (200, 700)
        }
        target_pos = None
        q_text_lower = f"{quest.title} {' '.join(o.text for o in quest.objectives)}".lower()
        for kw, coord in landmark_coords.items():
            if kw in q_text_lower:
                target_pos = coord
                break

        if target_pos and hasattr(game, "player") and hasattr(game.player, "pos"):
            import math
            px, py_pos = game.player.pos.x, game.player.pos.y
            dx = target_pos[0] - px
            dy = target_pos[1] - py_pos
            dist_px = (dx * dx + dy * dy) ** 0.5
            dist_m = int(dist_px / 16.0)

            angle_deg = math.degrees(math.atan2(dy, dx))
            arrows = ["→", "↘", "↓", "↙", "←", "↖", "↑", "↗"]
            arrow_idx = int((angle_deg + 22.5) % 360 / 45)
            arrow_sym = arrows[arrow_idx]

            compass_str = f"🧭{arrow_sym}{dist_m}m"
            c_lbl = self.fonts["tiny"].render(compass_str, True, (0, 220, 255))
            surface.blit(c_lbl, (x + w - c_lbl.get_width() - 6, y + 7))

        # Divider
        pygame.draw.line(surface, (60, 80, 100), (x + 6, y + 24), (x + w - 6, y + 24), 1)

        # Draw objective lines
        cur_y = y + 28
        for obj in quest.objectives:
            chk = "[v]" if obj.is_complete() else "[ ]"
            color = (100, 220, 120) if obj.is_complete() else (200, 200, 200)
            txt = f"{chk} {obj.text} ({obj.current_count}/{obj.required_count})"
            if len(txt) > 25:
                txt = txt[:23] + ".."
            obj_lbl = self.fonts["small"].render(txt, True, color)
            surface.blit(obj_lbl, (x + padding, cur_y))
            cur_y += line_h

    def _draw_hud_bar(self, surface: pygame.Surface, x: int, y: int, w: int, h: int, val: float, val_max: float, color: Tuple[int, int, int], tag: str) -> None:
        """Helper to render stats bar gradients with shape icons and high-contrast numerical overlays."""
        # Base shadow box
        pygame.draw.rect(surface, (12, 14, 18), (x, y, w, h), border_radius=4)

        # Colored fill
        ratio = max(0.0, min(1.0, val / max(1.0, val_max)))
        if ratio > 0:
            fill_w = max(4, int(w * ratio))
            pygame.draw.rect(surface, color, (x, y, fill_w, h), border_radius=4)
            # Highlights shine
            pygame.draw.rect(surface, tuple(min(255, c + 45) for c in color), (x, y, fill_w, max(2, h // 3)), border_radius=2)

        # Draw border frame
        pygame.draw.rect(surface, (60, 75, 95), (x, y, w, h), 1, border_radius=4)

        # Shape icons mapping for colorblind accessibility
        icons = {
            "HP": "❤️",
            "MP": "🔷",
            "STAM": "⚡"
        }
        icon = icons.get(tag, "•")
        lbl_str = f"{icon} {tag} {int(val)}/{int(val_max)}"

        # Crisp text overlay with dark drop shadow
        shadow = self.fonts["tiny"].render(lbl_str, True, (0, 0, 0))
        surface.blit(shadow, (x + 7, y + h // 2 - shadow.get_height() // 2))
        lbl = self.fonts["tiny"].render(lbl_str, True, (255, 255, 255))
        surface.blit(lbl, (x + 6, y + h // 2 - lbl.get_height() // 2 - 1))

    def draw_floor_interaction_prompts(self, surface: pygame.Surface, game: Any) -> None:
        """Renders subtle floor key hints ([E] Talk, [E] Open Chest) over nearby interactable entities."""
        if getattr(game, "game_state", None) != STATE_PLAYING:
            return
        if self.open_panels:
            return
        if hasattr(game, "dialogue_manager") and getattr(game.dialogue_manager, "current_node", None) is not None:
            return
        if not hasattr(game, "player") or not hasattr(game, "camera"):
            return

        p_pos = game.player.pos
        cam_offset = game.camera.get_offset()
        font = self.fonts.get("small", pygame.font.SysFont("Arial", 14))

        # Check nearby NPCs
        if hasattr(game, "npcs"):
            for npc in game.npcs:
                if hasattr(npc, "pos"):
                    dist = (npc.pos - p_pos).length()
                    if dist <= 54.0:
                        screen_p = npc.pos - cam_offset
                        name_str = getattr(npc, "name", "NPC")
                        prompt_txt = f"[F] Talk to {name_str}"

                        lbl = font.render(prompt_txt, True, (255, 215, 0))
                        bg_w = lbl.get_width() + 16
                        bg_h = 24
                        bx = screen_p.x - bg_w // 2
                        by = screen_p.y - 48

                        bg = pygame.Surface((bg_w, bg_h), pygame.SRCALPHA)
                        bg.fill((16, 22, 34, 210))
                        surface.blit(bg, (bx, by))
                        pygame.draw.rect(surface, (0, 180, 216), (bx, by, bg_w, bg_h), width=1, border_radius=4)
                        surface.blit(lbl, (bx + 8, by + 3))

        # Check nearby Chests
        if hasattr(game, "chests"):
            for chest in game.chests:
                if hasattr(chest, "rect"):
                    chest_center = pygame.math.Vector2(chest.rect.center)
                    dist = (chest_center - p_pos).length()
                    if dist <= 58.0:
                        screen_p = chest_center - cam_offset
                        if chest.is_open:
                            prompt_txt = "[Opened Chest]"
                            txt_col = (160, 160, 160)
                            border_col = (80, 80, 80)
                        else:
                            prompt_txt = "[F] Open Chest"
                            txt_col = (255, 215, 0)
                            border_col = (255, 180, 0)

                        lbl = font.render(prompt_txt, True, txt_col)
                        bg_w = lbl.get_width() + 16
                        bg_h = 24
                        bx = screen_p.x - bg_w // 2
                        by = screen_p.y - 42

                        bg = pygame.Surface((bg_w, bg_h), pygame.SRCALPHA)
                        bg.fill((16, 22, 34, 220))
                        surface.blit(bg, (bx, by))
                        pygame.draw.rect(surface, border_col, (bx, by, bg_w, bg_h), width=1, border_radius=4)
                        surface.blit(lbl, (bx + 8, by + 3))
