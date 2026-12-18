"""
Echoes of Asterra - UI InteractionMixin
Mouse/keyboard interaction, panel toggles and slot metadata.
"""
import pygame

from typing import List, Tuple, Any
from rpg.constants import (
    STATE_MENU, STATE_PLAYING, STATE_PAUSED, STATE_DIALOGUE, STATE_SHOP, STATE_SETTINGS, STATE_TUTORIAL
)
from rpg.settings import SCREEN_WIDTH, SCREEN_HEIGHT
from rpg.items import create_item
from rpg.crafting import CraftingSystem


class InteractionMixin:
    """Mouse/keyboard interaction, panel toggles and slot metadata."""

    def toggle_hud_mode(self) -> str:
        """Cycles HUD declutter mode: full -> minimal -> hidden -> full."""
        modes = ["full", "minimal", "hidden"]
        curr_i = modes.index(self.hud_mode) if self.hud_mode in modes else 0
        self.hud_mode = modes[(curr_i + 1) % len(modes)]
        return self.hud_mode

    def get_item_sell_price(self, item: Any) -> int:
        """Returns the sell gold value for an item, with fallback calculation for any item in the game."""
        if not item:
            return 0

        # Check explicit shop prices table first
        if hasattr(item, "name") and item.name in self.shop_prices:
            _, sell_price = self.shop_prices[item.name]
            if sell_price > 0:
                return sell_price

        # Fallback calculation based on rarity and stats
        from rpg.constants import RARITY_COMMON, RARITY_UNCOMMON, RARITY_RARE, RARITY_EPIC, RARITY_LEGENDARY
        base_val = 5
        rarity_multipliers = {
            RARITY_COMMON: 1,
            RARITY_UNCOMMON: 2,
            RARITY_RARE: 4,
            RARITY_EPIC: 8,
            RARITY_LEGENDARY: 15
        }
        mult = rarity_multipliers.get(getattr(item, "rarity", RARITY_COMMON), 1)

        # Add value for stats
        stats_dict = getattr(item, "stats", {})
        stat_val = sum(stats_dict.values()) * 3 if stats_dict else 0

        return max(2, (base_val + stat_val) * mult)

    def refresh_slots_metadata(self) -> None:
        """Reads metadata for all slots from disk and caches it in memory."""
        from rpg.save import SaveSystem
        self.slots_meta = {
            1: SaveSystem.get_slot_meta(1),
            2: SaveSystem.get_slot_meta(2),
            3: SaveSystem.get_slot_meta(3)
        }

    @property
    def pause_slot_actions(self) -> List[str]:
        """Returns the list of active slot actions available based on slot state and action source."""
        meta = self.slots_meta.get(self.selected_slot_idx + 1, {"exists": False})
        if self.pause_action_source == "save":
            return ["Create Save" if not meta["exists"] else "Overwrite Save", "Rename Profile", "Delete Save", "Back"] if meta["exists"] else ["Create Save", "Back"]
        else:
            return ["Load Profile", "Rename Profile", "Delete Save", "Back"] if meta["exists"] else ["Back"]

    def toggle_panel(self, panel_name: str, game: Any = None) -> None:
        """Toggles visibility of an RPG panel (inventory, character, quests, crafting, progression). Enforces exclusive single active panel."""
        if panel_name in self.open_panels:
            self.open_panels.remove(panel_name)
        else:
            # Exclusive single panel mode: Close all other active panels
            self.open_panels.clear()
            self.open_panels.add(panel_name)
            if panel_name == "inventory" and game and hasattr(game, "event_bus"):
                game.event_bus.emit("first_inventory_open")

    def close_all_panels(self) -> None:
        """Closes all active RPG panels and resets internal UI cursors."""
        self.open_panels.clear()
        self.selected_inventory_slot = 0
        self.active_char_tab = "factions"

    def handle_click(self, mouse_pos: Tuple[int, int], game: Any, right_click: bool = False) -> None:
        """Catches button coordinates clicked to trigger panels interactions."""
        player = game.player
        state = game.game_state

        # 1. Main Menu click checks
        if state == STATE_MENU:
            for idx in range(len(self.menu_options)):
                bx = SCREEN_WIDTH // 2 - 140
                by = 230 + idx * 52
                rect = pygame.Rect(bx, by, 280, 44)
                if rect.collidepoint(mouse_pos):
                    self.execute_menu_choice(idx, game)
                    return

        # Settings Menu click checks
        elif state == STATE_SETTINGS:
            for idx in range(len(self.settings_options)):
                bx = SCREEN_WIDTH // 2 - 160
                by = 175 + idx * 56
                rect = pygame.Rect(bx, by, 320, 44)

                if rect.collidepoint(mouse_pos):
                    self.settings_select_idx = idx
                    if idx == 0:
                        if mouse_pos[0] < bx + 160:
                            game.sound_manager.set_music_volume(game.sound_manager.music_volume - 0.1)
                        else:
                            game.sound_manager.set_music_volume(game.sound_manager.music_volume + 0.1)
                        game.sound_manager.play_sound("click")
                    elif idx == 1:
                        if mouse_pos[0] < bx + 160:
                            game.sound_manager.set_sfx_volume(game.sound_manager.sfx_volume - 0.1)
                        else:
                            game.sound_manager.set_sfx_volume(game.sound_manager.sfx_volume + 0.1)
                        game.sound_manager.play_sound("click")
                    elif idx == 2:
                        game.toggle_fullscreen()
                        game.sound_manager.play_sound("click")
                    elif idx == 3:
                        fps_options = [30, 60, 120, 144, 0]
                        curr_fps = getattr(game, "target_fps", 60)
                        curr_i = fps_options.index(curr_fps) if curr_fps in fps_options else 1
                        dir_step = -1 if mouse_pos[0] < bx + 160 else 1
                        game.target_fps = fps_options[(curr_i + dir_step) % len(fps_options)]
                        game.sound_manager.play_sound("click")
                    elif idx == 4:
                        diff_options = ["explorer", "normal", "veteran", "nightmare"]
                        curr_diff = str(getattr(game, "difficulty_profile", "normal")).lower()
                        curr_i = diff_options.index(curr_diff) if curr_diff in diff_options else 1
                        dir_step = -1 if mouse_pos[0] < bx + 160 else 1
                        game.difficulty_profile = diff_options[(curr_i + dir_step) % len(diff_options)]
                        game.sound_manager.play_sound("click")
                    elif idx == 5:
                        game.sound_manager.play_sound("click")
                        game.return_from_settings()
                    return


        # 2. Pause Menu click checks
        elif state == STATE_PAUSED:
            p_state = self.pause_menu_state
            if p_state == "main":
                px = SCREEN_WIDTH // 2 - 160
                py = SCREEN_HEIGHT // 2 - 215
                for idx in range(len(self.pause_options)):
                    bx = px + 30
                    by = py + 62 + idx * 56
                    rect = pygame.Rect(bx, by, 260, 42)
                    if rect.collidepoint(mouse_pos):
                        self.execute_pause_choice(idx, game)
                        return
            elif p_state in ["save_slots", "load_slots"]:
                px = SCREEN_WIDTH // 2 - 250
                py = SCREEN_HEIGHT // 2 - 205
                for idx in range(3):
                    bx = px + 30
                    by = py + 68 + idx * 82
                    rect = pygame.Rect(bx, by, 440, 72)
                    if rect.collidepoint(mouse_pos):
                        self.execute_pause_choice(idx, game)
                        return
                # Cancel button
                cancel_rect = pygame.Rect(px + 30, py + 326, 440, 40)
                if cancel_rect.collidepoint(mouse_pos):
                    self.execute_pause_choice(3, game)
                    return
            elif p_state == "slot_actions":
                px = SCREEN_WIDTH // 2 - 200
                py = SCREEN_HEIGHT // 2 - 180
                opts = self.pause_slot_actions

                for idx, opt in enumerate(opts):
                    bx = px + 30
                    by = py + 135 + idx * 42
                    rect = pygame.Rect(bx, by, 340, 34)
                    if rect.collidepoint(mouse_pos):
                        self.execute_pause_choice(idx, game)
                        return

        # Tutorial Screen tab and page navigation clicks
        elif state == STATE_TUTORIAL:
            tw, th = 800, 520
            tx = (SCREEN_WIDTH - tw) // 2
            ty = (SCREEN_HEIGHT - th) // 2

            close_rect = pygame.Rect(tx + tw - 36, ty + 12, 24, 24)
            if close_rect.collidepoint(mouse_pos):
                game.sound_manager.play_sound("click")
                if getattr(game, "_from_pause_menu", False):
                    game.game_state = STATE_PAUSED
                    game._from_pause_menu = False
                    if hasattr(game, "resume_map_music"):
                        game.resume_map_music()
                else:
                    game.game_state = STATE_MENU
                return

            tabs = [
                "Controls", "Combat", "Travel", "Upgrades",
                "Time & Tides", "Nemesis", "Companions", "Soul Pacts",
                "Intrigue", "Epochs", "Dungeon", "Tips"
            ]
            tab_y = ty + 46
            tab_w = 120
            tab_h = 24
            tab_gap_x = 6
            tab_gap_y = 4
            tabs_per_row = 6
            total_row_w = tabs_per_row * tab_w + (tabs_per_row - 1) * tab_gap_x
            start_tab_x = tx + (tw - total_row_w) // 2

            # Check tab clicks (2-row layout)
            for idx in range(len(tabs)):
                row = idx // tabs_per_row
                col = idx % tabs_per_row
                tab_x = start_tab_x + col * (tab_w + tab_gap_x)
                tab_y_pos = tab_y + row * (tab_h + tab_gap_y)
                tab_rect = pygame.Rect(tab_x, tab_y_pos, tab_w, tab_h)
                if tab_rect.collidepoint(mouse_pos):
                    self.tutorial_page_idx = idx
                    game.sound_manager.play_sound("click")
                    return

            # Check Prev / Next button clicks
            btn_w, btn_h = 100, 26
            prev_rect = pygame.Rect(tx + 28, ty + th - 38, btn_w, btn_h)
            next_rect = pygame.Rect(tx + tw - 28 - btn_w, ty + th - 38, btn_w, btn_h)

            if prev_rect.collidepoint(mouse_pos):
                self.tutorial_page_idx = (self.tutorial_page_idx - 1) % len(tabs)
                game.sound_manager.play_sound("click")
                return
            elif next_rect.collidepoint(mouse_pos):
                self.tutorial_page_idx = (self.tutorial_page_idx + 1) % len(tabs)
                game.sound_manager.play_sound("click")
                return
            return

        # Dialogue box clicks
        elif state == STATE_DIALOGUE:
            node = game.dialogue_manager.current_node
            if node:
                n_choices = len(node.choices) if (game.dialogue_manager.typing_finished and node.choices) else 0
                dw = SCREEN_WIDTH - 80
                dh = 160 + max(0, n_choices * 36)
                dx = 40
                dy = SCREEN_HEIGHT - dh - 20
                box = pygame.Rect(dx, dy, dw, dh)

                if box.collidepoint(mouse_pos):
                    if game.dialogue_manager.typing_finished and node.choices:
                        choice_x = dx + 160
                        choice_w = dw - 180
                        choice_start_y = dy + 92
                        for idx, choice in enumerate(node.choices[:4]):
                            cy = choice_start_y + idx * 36
                            choice_rect = pygame.Rect(choice_x, cy, choice_w, 32)
                            if choice_rect.collidepoint(mouse_pos):
                                game.dialogue_manager.selected_choice_idx = idx
                                break
                    prev_st = game.game_state
                    game.dialogue_manager.advance()
                    if not game.dialogue_manager.current_node and game.game_state == prev_st:
                        game.game_state = STATE_PLAYING
            return

        # Character Panel tab clicks
        if "character" in self.open_panels:
            cw, ch = 680, 460
            cx = (SCREEN_WIDTH - cw) // 2
            cy = (SCREEN_HEIGHT - ch) // 2
            tab_x, tab_y = cx + 290, cy + 52
            tab1_rect = pygame.Rect(tab_x, tab_y, 58, 24)
            tab2_rect = pygame.Rect(tab_x + 62, tab_y, 48, 24)
            tab3_rect = pygame.Rect(tab_x + 114, tab_y, 44, 24)
            tab4_rect = pygame.Rect(tab_x + 162, tab_y, 56, 24)
            tab5_rect = pygame.Rect(tab_x + 222, tab_y, 56, 24)
            tab6_rect = pygame.Rect(tab_x + 282, tab_y, 62, 24)

            if tab1_rect.collidepoint(mouse_pos):
                self.active_char_tab = "factions"
                return
            elif tab2_rect.collidepoint(mouse_pos):
                self.active_char_tab = "social"
                return
            elif tab3_rect.collidepoint(mouse_pos):
                self.active_char_tab = "town"
                return
            elif tab4_rect.collidepoint(mouse_pos):
                self.active_char_tab = "achievements"
                return
            elif tab5_rect.collidepoint(mouse_pos):
                self.active_char_tab = "bestiary"
                return
            elif tab6_rect.collidepoint(mouse_pos):
                self.active_char_tab = "nemesis"
                return



        # 3. Shop Window clicks
        elif state == STATE_SHOP:
            # Silas Sells: Click item row to buy
            for rect, idx in self.slot_rects["shop"]:
                if rect.collidepoint(mouse_pos) and not right_click:
                    goods_name = self.shop_goods[idx]
                    buy_price_base, _ = self.shop_prices[goods_name]
                    econ_cat = self._get_item_econ_category(goods_name)

                    price_mod = 1.0
                    stock_ratio = 1.0
                    current_map = getattr(game.world_manager, "current_map_name", "village") if hasattr(game, "world_manager") else "village"

                    if hasattr(game, "living_world"):
                        price_mod = game.living_world.get_combined_price_multiplier(econ_cat, current_map)
                        stocks = getattr(game.living_world.economy, "stocks", {})
                        if econ_cat in stocks:
                            res = stocks[econ_cat]
                            stock_ratio = res.current_stock / max(1.0, res.max_capacity)

                    if stock_ratio < 0.30:
                        if hasattr(self, "notification_manager"):
                            from rpg.notification import NotificationPriority
                            self.notification_manager.push_toast(f"'{goods_name}' is currently Out of Stock!", priority=NotificationPriority.HIGH)
                        return

                    buy_price = max(1, int(buy_price_base * price_mod))

                    if player.gold >= buy_price:
                        # Try adding to inventory
                        bought_item = create_item(goods_name, 1)
                        if bought_item and player.inventory.add_item(bought_item):
                            player.gold -= buy_price
                            player.sound_manager.play_sound("heal")
                            if hasattr(game, "event_bus"):
                                game.event_bus.emit("item_bought", item_name=goods_name, price=buy_price)
                            # Sync quest logs count
                            game.quest_manager.handle_inventory_change(player.inventory)
                    else:
                        if hasattr(self, "notification_manager"):
                            from rpg.notification import NotificationPriority
                            self.notification_manager.push_toast("Not enough gold!", priority=NotificationPriority.HIGH)
                    return

            # Sell All Materials Button click
            for sa_rect, _ in self.slot_rects.get("sell_all", []):
                if sa_rect.collidepoint(mouse_pos):
                    total_sold_gold = 0
                    items_sold_count = 0
                    for s_idx, slot in enumerate(player.inventory.slots):
                        if slot and getattr(slot, "item_type", "") == "material":
                            s_price = self.get_item_sell_price(slot)
                            if s_price > 0:
                                gained = s_price * slot.quantity
                                total_sold_gold += gained
                                items_sold_count += slot.quantity
                                player.inventory.slots[s_idx] = None
                    if items_sold_count > 0:
                        player.gold += total_sold_gold
                        player.sound_manager.play_sound("heal")
                        from rpg.notification import NotificationPriority
                        self.notifications.push_toast(f"Sold {items_sold_count} materials for +{total_sold_gold}g!", NotificationPriority.HIGH, color=(255, 215, 0))
                        game.quest_manager.handle_inventory_change(player.inventory)
                    return

            # Player Sell: Click (Left-click OR Right-click) item in Sell Panel to sell to Silas
            for rect, idx in self.slot_rects["inventory"]:
                if rect.collidepoint(mouse_pos):
                    item = player.inventory.slots[idx]
                    if item:
                        sell_price = self.get_item_sell_price(item)
                        if sell_price > 0:
                            # Sell 1 from stack
                            player.gold += sell_price
                            player.sound_manager.play_sound("click")
                            item.quantity -= 1
                            if item.quantity <= 0:
                                player.inventory.slots[idx] = None
                            # Sync quest counters
                            game.quest_manager.handle_inventory_change(player.inventory)
                    return
            return

        # 4. Inventory Backpack & Equipment slots & Quest Journal interactions
        elif state == STATE_PLAYING:
            # Quest Journal panel clicks (tab switching and pin/track active quest)
            if "quests" in self.open_panels:
                tab_q = pygame.Rect(40 + 16, 100 + 14, 110, 26)
                tab_l = pygame.Rect(40 + 132, 100 + 14, 130, 26)
                if tab_q.collidepoint(mouse_pos):
                    self.quest_tab = "quests"
                    game.sound_manager.play_sound("click")
                    return
                elif tab_l.collidepoint(mouse_pos):
                    self.quest_tab = "logs"
                    game.sound_manager.play_sound("click")
                    return

                if self.quest_tab == "quests":
                    for rect, q_id in self.slot_rects.get("quest_panel", []):
                        if rect.collidepoint(mouse_pos):
                            game.quest_manager.set_tracked_quest(q_id)
                            game.sound_manager.play_sound("click")
                            return

            # Warehouse panel clicks (Deposit matching, Liquidate all, Claim all passive dividends)
            if "warehouse" in self.open_panels and hasattr(game, "monopoly_manager"):
                pw, ph = 560, 420
                px = SCREEN_WIDTH // 2 - pw // 2
                py = SCREEN_HEIGHT // 2 - ph // 2
                left_x = px + 20
                dep_rect = pygame.Rect(left_x, py + ph - 50, 78, 34)
                liq_rect = pygame.Rect(left_x + 84, py + ph - 50, 78, 34)
                claim_rect = pygame.Rect(left_x + 168, py + ph - 50, 82, 34)
                if dep_rect.collidepoint(mouse_pos):
                    dep_count = game.monopoly_manager.deposit_matching_from_inventory(player.inventory)
                    if dep_count > 0:
                        from rpg.notification import NotificationPriority
                        game.notification_manager.push_toast(f"Deposited {dep_count} items to warehouse!", NotificationPriority.MEDIUM)
                        game.sound_manager.play_sound("buy")
                    else:
                        from rpg.notification import NotificationPriority
                        game.notification_manager.push_toast("No matching commodities in bag.", NotificationPriority.LOW)
                    return
                elif liq_rect.collidepoint(mouse_pos):
                    total_sold, total_rev = game.monopoly_manager.liquidate_all(player)
                    if total_sold > 0:
                        from rpg.notification import NotificationPriority
                        game.notification_manager.push_toast(f"Sold {total_sold} commodities for +{total_rev}G!", NotificationPriority.HIGH)
                        game.sound_manager.play_sound("coin")
                    return
                elif claim_rect.collidepoint(mouse_pos):
                    div_summary = game.monopoly_manager.claim_all_passive_dividends(game, player)
                    gold_earned = div_summary.get("total_gold", 0)
                    dep_items = div_summary.get("deposited_commodities", 0)
                    from rpg.notification import NotificationPriority
                    game.notification_manager.push_toast(f"Claimed +{gold_earned}G & deposited {dep_items} items!", NotificationPriority.CRITICAL, (255, 215, 0))
                    game.sound_manager.play_sound("levelup")
                    return

            # Sort button click
            ix, iy = 40, 120
            ih = 380
            sort_rect = pygame.Rect(ix + 16, iy + ih - 44, 100, 26)
            if sort_rect.collidepoint(mouse_pos) and not right_click:
                player.inventory.auto_sort()
                player.sound_manager.play_sound("click")
                return

            # Check gear slots right click (unequip)
            for rect, slot_type in self.slot_rects["equipment"]:
                if rect.collidepoint(mouse_pos) and right_click:
                    player.equipment.unequip(slot_type, player)
                    return

            # Check inventory grid clicks
            for rect, idx in self.slot_rects["inventory"]:
                if rect.collidepoint(mouse_pos):
                    if right_click:
                        # Consume / equip item
                        player.inventory.use_item(idx, player)
                    else:
                        # Check for double-click (within 250ms on same slot)
                        now = pygame.time.get_ticks()
                        if now - self.last_click_time < 250 and self.last_click_slot == idx:
                            # Cancel drag if started
                            player.inventory.dragged_item = None
                            player.inventory.drag_source_idx = -1
                            # Consume / equip item
                            player.inventory.use_item(idx, player)
                        else:
                            # Start dragging item
                            player.inventory.start_drag(idx)
                            self.last_click_time = now
                            self.last_click_slot = idx
                    return

            # Crafting anvil clicking
            if "crafting" in self.open_panels:
                recipes = CraftingSystem.get_recipes_list()
                for idx, recipe_name in enumerate(recipes):
                    y_pos = 100 + 50 + idx * 36
                    recipe_rect = pygame.Rect(40 + 16, y_pos, 460 - 32, 32)
                    if recipe_rect.collidepoint(mouse_pos) and not right_click:
                        if CraftingSystem.craft(recipe_name, player.inventory):
                            player.sound_manager.play_sound("levelup")
                        return
