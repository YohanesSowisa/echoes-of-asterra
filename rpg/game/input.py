"""
Echoes of Asterra - Game GameInputMixin
Event processing, key handling and world interactions.
"""
import pygame
import sys
from typing import Tuple
from rpg.constants import (
    STATE_MENU, STATE_PLAYING, STATE_PAUSED, STATE_GAME_OVER, STATE_VICTORY, STATE_DIALOGUE, STATE_SHOP, STATE_SETTINGS, STATE_TUTORIAL, SKILL_FIREBALL, SKILL_ICE_SPIKE, SKILL_HEALING, SKILL_DASH
)
from rpg.settings import KEY_CHARACTER, KEY_QUEST, KEY_INTERACT


class GameInputMixin:
    """Event processing, key handling and world interactions."""

    def process_events(self) -> None:
        """Captures window clicks, quick menu key toggles, and interactions."""
        events = pygame.event.get()
        self.input_handler.process_events(events)

        for event in events:
            if event.type == pygame.QUIT:
                self.persist_settings()
                self.sound_manager.stop_music()
                pygame.quit()
                sys.exit()

            elif event.type == pygame.KEYDOWN:
                # Developer Debug Overlay hotkey check (F9, F10, F11)
                if self.debug_overlay.handle_keydown(event.key):
                    continue

                if self.game_state == STATE_PLAYING:
                    # Festival Minigame Input Interception
                    if hasattr(self.ui_manager, "active_festival_minigame") and self.ui_manager.active_festival_minigame:
                        minigame_id = self.ui_manager.active_festival_minigame
                        if event.key == pygame.K_ESCAPE:
                            self.ui_manager.active_festival_minigame = None
                            continue

                        if minigame_id == "archery":
                            if event.key in [pygame.K_SPACE, pygame.K_j, pygame.K_RETURN]:
                                timing_pos = getattr(self.ui_manager, "archery_gauge_pos", 0.5)
                                score, grade = self.festival_manager.shoot_archery_arrow(timing_pos)
                                from rpg.combat import DamageNumber
                                col = (255, 215, 0) if score >= 75 else (200, 200, 200)
                                DamageNumber(self.player.rect.center, f"🏹 {grade} (+{score} pts)!", col, [self.ui_sprites], size=18)
                                self.sound_manager.play_sound("hit")
                                if self.festival_manager.archery_shots_left <= 0:
                                    res = self.festival_manager.finalize_minigame_score("archery", self.festival_manager.archery_accumulated_score, season=self.world_state.season, player=self.player)
                                    self.ui_manager.active_festival_minigame = None
                                    self.ui_manager.show_banner("ARCHERY CONTEST COMPLETE", f"Score: {res['score']} ({res['tier']} Tier)! +{res['gold']}g", color=(255, 215, 0))
                                continue

                        elif minigame_id == "harvest":
                            if event.key in [pygame.K_f, pygame.K_SPACE, pygame.K_j]:
                                self.ui_manager.harvest_sprint_crops = getattr(self.ui_manager, "harvest_sprint_crops", 0) + 1
                                from rpg.combat import DamageNumber
                                DamageNumber(self.player.rect.center, f"🌾 Harvested! ({self.ui_manager.harvest_sprint_crops}/8)", (100, 255, 100), [self.ui_sprites], size=16)
                                if self.ui_manager.harvest_sprint_crops >= 8:
                                    time_left = getattr(self.ui_manager, "harvest_sprint_timer", 0.0)
                                    score = self.festival_manager.evaluate_harvest_sprint(8, time_left)
                                    res = self.festival_manager.finalize_minigame_score("harvest", score, season=self.world_state.season, player=self.player)
                                    self.ui_manager.active_festival_minigame = None
                                    self.ui_manager.show_banner("HARVEST SPRINT COMPLETE", f"Score: {res['score']} ({res['tier']} Tier)! +{res['gold']}g", color=(100, 255, 100))
                                continue

                        elif minigame_id == "feast":
                            act = None
                            if event.key == pygame.K_1: act = "roast"
                            elif event.key == pygame.K_2: act = "mead"
                            elif event.key == pygame.K_3: act = "pace"
                            elif event.key in [pygame.K_4, pygame.K_SPACE, pygame.K_RETURN]: act = "pass"

                            if act:
                                is_over, msg, cur_score, cur_full = self.festival_manager.feast_action(act)
                                from rpg.combat import DamageNumber
                                DamageNumber(self.player.rect.center, msg, (255, 200, 100), [self.ui_sprites], size=16)
                                if is_over:
                                    res = self.festival_manager.finalize_minigame_score("feast", cur_score, season=self.world_state.season, player=self.player)
                                    self.ui_manager.active_festival_minigame = None
                                    self.ui_manager.show_banner("FEAST CHALLENGE COMPLETE", f"Score: {res['score']} ({res['tier']} Tier)! +{res['gold']}g", color=(255, 215, 0))
                                continue

                    # Waypoint fast-travel picker navigation
                    if "fast_travel" in self.ui_manager.open_panels:
                        total = max(1, len(self.fast_travel_destinations))
                        if event.key in [pygame.K_w, pygame.K_UP]:
                            self.fast_travel_index = (self.fast_travel_index - 1) % total
                            self.sound_manager.play_sound("click")
                        elif event.key in [pygame.K_s, pygame.K_DOWN]:
                            self.fast_travel_index = (self.fast_travel_index + 1) % total
                            self.sound_manager.play_sound("click")
                        elif event.key in [pygame.K_RETURN, pygame.K_SPACE, KEY_INTERACT]:
                            self.confirm_fast_travel()
                        elif event.key == pygame.K_ESCAPE:
                            self.ui_manager.close_all_panels()
                            self.sound_manager.play_sound("click")
                        continue

                    # Keyboard WASD / Arrow / Tab / 1-6 tab navigation when Character Panel is open
                    if "character" in self.ui_manager.open_panels:
                        if event.key in [pygame.K_a, pygame.K_d, pygame.K_LEFT, pygame.K_RIGHT, pygame.K_TAB, pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_4, pygame.K_5, pygame.K_6]:
                            tabs = ["factions", "social", "town", "achievements", "bestiary", "nemesis"]
                            curr_t = getattr(self.ui_manager, "active_char_tab", "factions")
                            curr_i = tabs.index(curr_t) if curr_t in tabs else 0

                            if event.key in [pygame.K_a, pygame.K_LEFT]:
                                self.ui_manager.active_char_tab = tabs[(curr_i - 1) % len(tabs)]
                            elif event.key in [pygame.K_d, pygame.K_RIGHT, pygame.K_TAB]:
                                self.ui_manager.active_char_tab = tabs[(curr_i + 1) % len(tabs)]
                            elif event.key == pygame.K_1:
                                self.ui_manager.active_char_tab = "factions"
                            elif event.key == pygame.K_2:
                                self.ui_manager.active_char_tab = "social"
                            elif event.key == pygame.K_3:
                                self.ui_manager.active_char_tab = "town"
                            elif event.key == pygame.K_4:
                                self.ui_manager.active_char_tab = "achievements"
                            elif event.key == pygame.K_5:
                                self.ui_manager.active_char_tab = "bestiary"
                            elif event.key == pygame.K_6:
                                self.ui_manager.active_char_tab = "nemesis"
                            self.sound_manager.play_sound("click")
                            continue

                    # Keyboard WASD / Arrow / Enter / 1-4 navigation when Inventory Panel is open
                    if "inventory" in self.ui_manager.open_panels:
                        sel_idx = self.ui_manager.selected_inventory_slot
                        cols = 6

                        total_slots = self.player.inventory.size

                        if event.key in [pygame.K_w, pygame.K_UP]:
                            self.ui_manager.selected_inventory_slot = (sel_idx - cols) % total_slots
                            self.sound_manager.play_sound("click")
                            continue
                        elif event.key in [pygame.K_s, pygame.K_DOWN]:
                            self.ui_manager.selected_inventory_slot = (sel_idx + cols) % total_slots
                            self.sound_manager.play_sound("click")
                            continue
                        elif event.key in [pygame.K_a, pygame.K_LEFT]:
                            self.ui_manager.selected_inventory_slot = (sel_idx - 1) % total_slots
                            self.sound_manager.play_sound("click")
                            continue
                        elif event.key in [pygame.K_d, pygame.K_RIGHT]:
                            self.ui_manager.selected_inventory_slot = (sel_idx + 1) % total_slots
                            self.sound_manager.play_sound("click")
                            continue
                        elif event.key in [pygame.K_RETURN, pygame.K_SPACE]:
                            # Use / Equip item in currently selected slot!
                            self.player.inventory.use_item(self.ui_manager.selected_inventory_slot, self.player)
                            continue
                        elif event.key == pygame.K_r:
                            self.player.inventory.auto_sort()
                            self.sound_manager.play_sound("click")
                            continue
                        elif event.key in [pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_4]:
                            slot_num = event.key - pygame.K_1 + 1
                            item = self.player.inventory.slots[self.ui_manager.selected_inventory_slot]
                            if item:
                                if item.item_type in ["material", "quest"]:
                                    self.ui_manager.show_banner("CANNOT ASSIGN KEY", f"{item.name} is a material and cannot be bound to hotbar.", (240, 90, 80), duration=2.5)
                                    self.sound_manager.play_sound("hit")
                                else:
                                    self.player.inventory.assign_quick_slot(slot_num, item)
                                    self.ui_manager.show_banner(f"BOUND TO KEY [{slot_num}]", f"{item.name} assigned to Quick-Slot {slot_num}", (60, 220, 100), duration=2.5)
                                    self.sound_manager.play_sound("levelup")
                            continue


                    # Keyboard W/S / Up/Down navigation when Exploration Log (progression) Panel is open
                    if "progression" in self.ui_manager.open_panels:
                        if event.key in [pygame.K_w, pygame.K_s, pygame.K_UP, pygame.K_DOWN]:
                            num_regions = len(self.living_world.progression.regions) if hasattr(self, "living_world") and hasattr(self.living_world, "progression") else 6
                            if event.key in [pygame.K_w, pygame.K_UP]:
                                self.ui_manager.progression_select_idx = (self.ui_manager.progression_select_idx - 1) % max(1, num_regions)
                            else:
                                self.ui_manager.progression_select_idx = (self.ui_manager.progression_select_idx + 1) % max(1, num_regions)
                            self.sound_manager.play_sound("click")
                            continue

                    # Quick-Use Hotbar Item / Skill Keys (1-4, F1-F4) during gameplay when no panel is open
                    if not self.ui_manager.open_panels and event.key in [pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_4, pygame.K_F1, pygame.K_F2, pygame.K_F3, pygame.K_F4]:
                        if event.key in [pygame.K_1, pygame.K_F1]: slot_num = 1
                        elif event.key in [pygame.K_2, pygame.K_F2]: slot_num = 2
                        elif event.key in [pygame.K_3, pygame.K_F3]: slot_num = 3
                        else: slot_num = 4

                        skill_names = {1: SKILL_FIREBALL, 2: SKILL_ICE_SPIKE, 3: SKILL_HEALING, 4: SKILL_DASH}
                        target_skill = skill_names.get(slot_num)
                        is_skill_unlocked = self.player.skill_manager.is_unlocked(target_skill) if target_skill else False

                        # If F-key was pressed or if numerical key was pressed and the corresponding skill IS unlocked -> Cast skill
                        if event.key in [pygame.K_F1, pygame.K_F2, pygame.K_F3, pygame.K_F4] or is_skill_unlocked:
                            if self.player.handle_skill_casts_for_slot(slot_num):
                                continue
                        else:
                            # Skill is locked or unavailable -> Use quick slot item!
                            if self.player.inventory.use_quick_slot(slot_num, self.player):
                                item_name = self.player.inventory.quick_slots.get(slot_num, "Item")
                                from rpg.combat import DamageNumber
                                DamageNumber(self.player.rect.center, f"Used {item_name} [{slot_num}]", (100, 220, 255), [self.ui_sprites], size=16)
                                continue


                    # Key panel quick toggles
                    if event.key == pygame.K_i:
                        self.ui_manager.toggle_panel("inventory", self)
                        self.sound_manager.play_sound("click")
                    elif event.key == KEY_CHARACTER:
                        self.ui_manager.toggle_panel("character", self)
                        self.sound_manager.play_sound("click")
                    elif event.key == KEY_QUEST:
                        self.ui_manager.toggle_panel("quests", self)
                        self.sound_manager.play_sound("click")
                    elif event.key == pygame.K_g:
                        self.ui_manager.toggle_panel("crafting", self)
                        self.sound_manager.play_sound("click")
                    elif event.key == pygame.K_r:
                        self.ui_manager.toggle_panel("progression", self)
                        self.sound_manager.play_sound("click")

                    elif event.key == pygame.K_m:
                        self.minimap_enabled = not self.minimap_enabled
                        self.sound_manager.play_sound("click")
                    elif event.key == pygame.K_h:
                        mode = self.ui_manager.toggle_hud_mode()
                        from rpg.notification import NotificationPriority
                        self.notification_manager.push_toast(f"HUD Mode: {mode.upper()} ([H] to toggle)", NotificationPriority.LOW)
                        self.sound_manager.play_sound("click")
                        self.persist_settings()
                    elif event.key == pygame.K_t:
                        if not self.ui_manager.open_panels:
                            self.player.start_recall()
                            self.sound_manager.play_sound("magic")
                    elif event.key == pygame.K_z:
                        # Trigger Active Primordial Soul Pact Ability!
                        if hasattr(self, "player") and self.player:
                            self.player.execute_pact_ability()
                    elif event.key == KEY_INTERACT:
                        self.handle_interaction()
                    elif event.key == pygame.K_ESCAPE:
                        if self.ui_manager.open_panels:
                            self.ui_manager.close_all_panels()
                            self.sound_manager.play_sound("click")
                        else:
                            # Open pause
                            self.ui_manager.close_all_panels()
                            self.game_state = STATE_PAUSED
                            self.ui_manager.pause_menu_state = "main"
                            self.ui_manager.pause_select_idx = 0
                            self.ui_manager.refresh_slots_metadata()
                            self.sound_manager.play_sound("click")

                elif self.game_state == STATE_MENU:
                    if event.key in [pygame.K_w, pygame.K_UP]:
                        self.ui_manager.menu_select_idx = (self.ui_manager.menu_select_idx - 1) % len(self.ui_manager.menu_options)
                        self.sound_manager.play_sound("click")
                    elif event.key in [pygame.K_s, pygame.K_DOWN]:
                        self.ui_manager.menu_select_idx = (self.ui_manager.menu_select_idx + 1) % len(self.ui_manager.menu_options)
                        self.sound_manager.play_sound("click")
                    elif event.key in [pygame.K_RETURN, pygame.K_SPACE]:
                        self.ui_manager.execute_menu_choice(self.ui_manager.menu_select_idx, self)

                elif self.game_state == STATE_SETTINGS:
                    if event.key in [pygame.K_w, pygame.K_UP]:
                        self.ui_manager.settings_select_idx = (self.ui_manager.settings_select_idx - 1) % len(self.ui_manager.settings_options)
                        self.sound_manager.play_sound("click")
                    elif event.key in [pygame.K_s, pygame.K_DOWN]:
                        self.ui_manager.settings_select_idx = (self.ui_manager.settings_select_idx + 1) % len(self.ui_manager.settings_options)
                        self.sound_manager.play_sound("click")
                    elif event.key in [pygame.K_a, pygame.K_LEFT]:
                        if self.ui_manager.settings_select_idx == 0:
                            self.sound_manager.set_music_volume(self.sound_manager.music_volume - 0.1)
                            self.sound_manager.play_sound("click")
                        elif self.ui_manager.settings_select_idx == 1:
                            self.sound_manager.set_sfx_volume(self.sound_manager.sfx_volume - 0.1)
                            self.sound_manager.play_sound("click")
                        elif self.ui_manager.settings_select_idx == 2:
                            self.toggle_fullscreen()
                            self.sound_manager.play_sound("click")
                        elif self.ui_manager.settings_select_idx == 3:
                            fps_options = [30, 60, 120, 144, 0]
                            curr_idx = fps_options.index(self.target_fps) if self.target_fps in fps_options else 1
                            self.target_fps = fps_options[(curr_idx - 1) % len(fps_options)]
                            self.sound_manager.play_sound("click")
                        elif self.ui_manager.settings_select_idx == 4:
                            spd_options = ["normal", "fast", "instant"]
                            curr_spd = str(getattr(self, "dialogue_speed", "normal")).lower()
                            curr_i = spd_options.index(curr_spd) if curr_spd in spd_options else 0
                            self.dialogue_speed = spd_options[(curr_i - 1) % len(spd_options)]
                            self.dialogue_manager.set_type_speed(self.dialogue_speed)
                            self.sound_manager.play_sound("click")
                        elif self.ui_manager.settings_select_idx == 5:
                            diff_options = ["explorer", "normal", "veteran", "nightmare"]
                            curr_diff = str(getattr(self, "difficulty_profile", "normal")).lower()
                            curr_i = diff_options.index(curr_diff) if curr_diff in diff_options else 1
                            self.difficulty_profile = diff_options[(curr_i - 1) % len(diff_options)]
                            self.sound_manager.play_sound("click")
                    elif event.key in [pygame.K_d, pygame.K_RIGHT]:
                        if self.ui_manager.settings_select_idx == 0:
                            self.sound_manager.set_music_volume(self.sound_manager.music_volume + 0.1)
                            self.sound_manager.play_sound("click")
                        elif self.ui_manager.settings_select_idx == 1:
                            self.sound_manager.set_sfx_volume(self.sound_manager.sfx_volume + 0.1)
                            self.sound_manager.play_sound("click")
                        elif self.ui_manager.settings_select_idx == 2:
                            self.toggle_fullscreen()
                            self.sound_manager.play_sound("click")
                        elif self.ui_manager.settings_select_idx == 3:
                            fps_options = [30, 60, 120, 144, 0]
                            curr_idx = fps_options.index(self.target_fps) if self.target_fps in fps_options else 1
                            self.target_fps = fps_options[(curr_idx + 1) % len(fps_options)]
                            self.sound_manager.play_sound("click")
                        elif self.ui_manager.settings_select_idx == 4:
                            spd_options = ["normal", "fast", "instant"]
                            curr_spd = str(getattr(self, "dialogue_speed", "normal")).lower()
                            curr_i = spd_options.index(curr_spd) if curr_spd in spd_options else 0
                            self.dialogue_speed = spd_options[(curr_i + 1) % len(spd_options)]
                            self.dialogue_manager.set_type_speed(self.dialogue_speed)
                            self.sound_manager.play_sound("click")
                        elif self.ui_manager.settings_select_idx == 5:
                            diff_options = ["explorer", "normal", "veteran", "nightmare"]
                            curr_diff = str(getattr(self, "difficulty_profile", "normal")).lower()
                            curr_i = diff_options.index(curr_diff) if curr_diff in diff_options else 1
                            self.difficulty_profile = diff_options[(curr_i + 1) % len(diff_options)]
                            self.sound_manager.play_sound("click")
                    elif event.key in [pygame.K_RETURN, pygame.K_SPACE]:
                        if self.ui_manager.settings_select_idx == 2:
                            self.toggle_fullscreen()
                            self.sound_manager.play_sound("click")
                        elif self.ui_manager.settings_select_idx == 3:
                            fps_options = [30, 60, 120, 144, 0]
                            curr_idx = fps_options.index(self.target_fps) if self.target_fps in fps_options else 1
                            self.target_fps = fps_options[(curr_idx + 1) % len(fps_options)]
                            self.sound_manager.play_sound("click")
                        elif self.ui_manager.settings_select_idx == 4:
                            spd_options = ["normal", "fast", "instant"]
                            curr_spd = str(getattr(self, "dialogue_speed", "normal")).lower()
                            curr_i = spd_options.index(curr_spd) if curr_spd in spd_options else 0
                            self.dialogue_speed = spd_options[(curr_i + 1) % len(spd_options)]
                            self.dialogue_manager.set_type_speed(self.dialogue_speed)
                            self.sound_manager.play_sound("click")
                        elif self.ui_manager.settings_select_idx == 5:
                            diff_options = ["explorer", "normal", "veteran", "nightmare"]
                            curr_diff = str(getattr(self, "difficulty_profile", "normal")).lower()
                            curr_i = diff_options.index(curr_diff) if curr_diff in diff_options else 1
                            self.difficulty_profile = diff_options[(curr_i + 1) % len(diff_options)]
                            self.sound_manager.play_sound("click")
                        elif self.ui_manager.settings_select_idx == 6:
                            self.sound_manager.play_sound("click")
                            self.return_from_settings()
                    elif event.key == pygame.K_ESCAPE:
                        self.sound_manager.play_sound("click")
                        self.return_from_settings()

                elif self.game_state == STATE_TUTORIAL:
                    if event.key in [pygame.K_a, pygame.K_LEFT]:
                        self.ui_manager.navigate_tutorial_grid("left")
                        self.sound_manager.play_sound("click")
                    elif event.key in [pygame.K_d, pygame.K_RIGHT]:
                        self.ui_manager.navigate_tutorial_grid("right")
                        self.sound_manager.play_sound("click")
                    elif event.key in [pygame.K_w, pygame.K_UP]:
                        self.ui_manager.navigate_tutorial_grid("up")
                        self.sound_manager.play_sound("click")
                    elif event.key in [pygame.K_s, pygame.K_DOWN]:
                        self.ui_manager.navigate_tutorial_grid("down")
                        self.sound_manager.play_sound("click")
                    elif event.key == pygame.K_TAB:
                        self.ui_manager.navigate_tutorial_grid("tab")
                        self.sound_manager.play_sound("click")
                    elif event.key in [pygame.K_ESCAPE, pygame.K_RETURN, pygame.K_SPACE]:
                        self.sound_manager.play_sound("click")
                        if getattr(self, "_from_pause_menu", False):
                            self.game_state = STATE_PAUSED
                            self._from_pause_menu = False
                            self.resume_map_music()
                        else:
                            self.game_state = STATE_MENU

                elif self.game_state == STATE_PAUSED:
                    # Rename Profile input typing mode
                    if self.ui_manager.pause_menu_state == "rename_input":
                        if event.key == pygame.K_ESCAPE:
                            self.ui_manager.pause_menu_state = "slot_actions"
                            self.ui_manager.pause_select_idx = 1
                            self.sound_manager.play_sound("click")
                        elif event.key == pygame.K_RETURN:
                            new_name = self.ui_manager.rename_input_text.strip()
                            if new_name:
                                from rpg.save import SaveSystem
                                SaveSystem.rename_slot(self.ui_manager.selected_slot_idx + 1, new_name)
                                self.ui_manager.refresh_slots_metadata()
                            self.ui_manager.pause_menu_state = "slot_actions"
                            self.ui_manager.pause_select_idx = 1
                            self.sound_manager.play_sound("levelup")
                        elif event.key == pygame.K_BACKSPACE:
                            self.ui_manager.rename_input_text = self.ui_manager.rename_input_text[:-1]
                            self.sound_manager.play_sound("click")
                        else:
                            # Append printable char
                            char = event.unicode
                            if char and char.isprintable() and len(self.ui_manager.rename_input_text) < 16:
                                self.ui_manager.rename_input_text += char
                                self.sound_manager.play_sound("click")
                        continue

                    # Dynamic wrap size
                    p_state = self.ui_manager.pause_menu_state
                    if p_state == "main":
                        opts_len = len(self.ui_manager.pause_options)
                    elif p_state in ["save_slots", "load_slots"]:
                        opts_len = 4
                    elif p_state == "slot_actions":
                        opts_len = len(self.ui_manager.pause_slot_actions)
                    else:
                        opts_len = 3

                    if event.key in [pygame.K_w, pygame.K_UP]:
                        self.ui_manager.pause_select_idx = (self.ui_manager.pause_select_idx - 1) % opts_len
                        self.sound_manager.play_sound("click")
                    elif event.key in [pygame.K_s, pygame.K_DOWN]:
                        self.ui_manager.pause_select_idx = (self.ui_manager.pause_select_idx + 1) % opts_len
                        self.sound_manager.play_sound("click")
                    elif event.key in [pygame.K_RETURN, pygame.K_SPACE]:
                        self.ui_manager.execute_pause_choice(self.ui_manager.pause_select_idx, self)
                    elif event.key == pygame.K_ESCAPE:
                        if self.ui_manager.pause_menu_state in ["save_slots", "load_slots"]:
                            if getattr(self, "_from_main_menu", False):
                                self.game_state = STATE_MENU
                            else:
                                self.ui_manager.pause_menu_state = "main"
                                self.ui_manager.pause_select_idx = 0
                            self.sound_manager.play_sound("click")
                        elif self.ui_manager.pause_menu_state == "slot_actions":
                            self.ui_manager.pause_menu_state = "save_slots" if self.ui_manager.pause_action_source == "save" else "load_slots"
                            self.ui_manager.pause_select_idx = self.ui_manager.selected_slot_idx
                            self.sound_manager.play_sound("click")
                        else:
                            if getattr(self, "_from_main_menu", False):
                                self.game_state = STATE_MENU
                            else:
                                self.game_state = STATE_PLAYING
                                self.resume_map_music()
                            self.sound_manager.play_sound("click")

                elif self.game_state == STATE_DIALOGUE:
                    if event.key in [pygame.K_SPACE, pygame.K_RETURN, KEY_INTERACT]:
                        if not self.dialogue_manager.typing_finished:
                            self.dialogue_manager.skip_typing()
                        else:
                            prev_st = self.game_state
                            self.dialogue_manager.advance()
                            # Only revert if dialogue closed and callback didn't transition state (e.g. to STATE_SHOP)
                            if not self.dialogue_manager.current_node and self.game_state == prev_st:
                                self.game_state = STATE_PLAYING
                    elif event.key in [pygame.K_s, pygame.K_DOWN]:
                        self.dialogue_manager.select_next_choice()
                    elif event.key in [pygame.K_w, pygame.K_UP]:
                        self.dialogue_manager.select_prev_choice()
                    elif event.key == pygame.K_ESCAPE:
                        self.dialogue_manager.close()
                        self.game_state = STATE_PLAYING

                elif self.game_state == STATE_SHOP:
                    if event.key == pygame.K_ESCAPE:
                        self.game_state = STATE_PLAYING
                        self.sound_manager.play_sound("click")

                elif self.game_state == STATE_GAME_OVER:
                    if event.key == pygame.K_r:
                        self.respawn_player()
                    elif event.key in [pygame.K_SPACE, pygame.K_RETURN]:
                        # Load last save or restart
                        from rpg.save import SaveSystem
                        if not SaveSystem.load_game(self.player, self.quest_manager, self.world_manager):
                            self.start_new_game()
                        
                        self.clear_transition_flags()
                        self.game_state = STATE_PLAYING

                        # Ensure player state is alive and responsive
                        self.player.state = "idle"
                        self.player.action_timer = 0.0
                        self.player.frame_index = 0.0
                        self.player.is_invincible = False
                        if self.player.hp <= 0:
                            self.player.hp = self.player.max_hp
                    elif event.key == pygame.K_ESCAPE:
                        self.game_state = STATE_MENU


                elif self.game_state == STATE_VICTORY:
                    if event.key in [pygame.K_ESCAPE, pygame.K_SPACE, pygame.K_RETURN]:
                        self.game_state = STATE_MENU

            elif event.type == pygame.MOUSEBUTTONDOWN:
                is_right = (event.button in [2, 3] or (event.button == 1 and bool(pygame.key.get_mods() & pygame.KMOD_CTRL)))
                if is_right:
                    self.ui_manager.handle_click(event.pos, self, right_click=True)
                elif event.button == 1:
                    # Check minimap fast travel click
                    if getattr(self, "minimap_enabled", True) and self.game_state == STATE_PLAYING and not self.ui_manager.open_panels:
                        if self.minimap.handle_click(event.pos, self):
                            continue
                    self.ui_manager.handle_click(event.pos, self, right_click=False)

            elif event.type == pygame.MOUSEBUTTONUP:
                if event.button == 1:
                    # Complete drag & drop
                    self.handle_drag_release(event.pos)

    def handle_drag_release(self, pos: Tuple[int, int]) -> None:
        """Finishes drag and drop items in slots."""
        if not self.player.inventory.dragged_item:
            return

        target_idx = -1
        # Find hovered slot
        for rect, idx in self.ui_manager.slot_rects["inventory"]:
            if rect.collidepoint(pos):
                target_idx = idx
                break

        if target_idx != -1:
            self.player.inventory.stop_drag(target_idx)
        else:
            self.player.inventory.cancel_drag()

    def handle_interaction(self) -> None:
        """Looks for nearby NPCs or closed chests to trigger interactions."""
        # 1. Check chests
        for chest in self.chests:
            if not chest.is_open:
                # Within 48 pixels range
                dist = (self.player.pos - chest.rect.center).length()
                if dist <= 56.0:
                    if chest.open_chest(self.player):
                        # Register in world manager opened registry
                        map_name = self.world_manager.current_map_name
                        self.world_manager.chests_opened[map_name].append(tuple(chest.grid_pos))
                        return

        # 2. Check NPCs range
        for npc in self.npcs:
            if npc.check_interaction_range(self.player.pos):
                npc.interact()
                return

        # 3. Check Waypoint Obelisks range
        for obelisk in self.waypoint_obelisks:
            if obelisk.check_interaction_range(self.player.pos):
                obelisk.interact(self.player)
                return

        # 4. Check Soul Pact Altars range
        for altar in getattr(self, "pact_altars", []):
            if altar.check_interaction_range(self.player.pos):
                altar.interact(self.player)
                return

        # 5. Check Leyline Conduits range
        for leyline in getattr(self, "leyline_sprites", []):
            if leyline.check_interaction_range(self.player.pos):
                leyline.interact(self.player)
                return

        # 6. Check Mire Botanical Herbs range
        for herb in getattr(self, "mire_herb_sprites", []):
            if herb.check_interaction_range(self.player.pos):
                herb.interact(self.player)
                return

        # 7. Check Spore Nests range
        for nest in getattr(self, "spore_nest_sprites", []):
            if nest.check_interaction_range(self.player.pos):
                nest.interact(self.player)
                return
