"""
Echoes of Asterra - Game GameStateMixin
Run lifecycle, saving rules, fast travel, settings and respawn.
"""
import pygame
from typing import List, Tuple, Any
from rpg.constants import (
    STATE_MENU, STATE_PLAYING, STATE_PAUSED, MAP_VILLAGE, MAP_FOREST, MAP_LAKE, MAP_DUNGEON
)
from rpg.settings import SCREEN_WIDTH, SCREEN_HEIGHT, TILE_SIZE
from rpg.world import WAYPOINT_POSITIONS


class GameStateMixin:
    """Run lifecycle, saving rules, fast travel, settings and respawn."""

    def _show_inventory_tip(self, **kwargs: Any) -> None:
        if "inventory" not in self.tutorial_flags:
            self.tutorial_flags.add("inventory")
            if hasattr(self, "ui_manager") and hasattr(self.ui_manager, "notification_manager"):
                from rpg.notification import NotificationPriority
                self.ui_manager.notification_manager.push_toast(
                    "Tip: Right-click items to equip/use. Press 1-4 for shortcuts!",
                    priority=NotificationPriority.HIGH
                )

    def _show_combat_tip(self, **kwargs: Any) -> None:
        if "combat" not in self.tutorial_flags:
            self.tutorial_flags.add("combat")
            if hasattr(self, "ui_manager") and hasattr(self.ui_manager, "notification_manager"):
                from rpg.notification import NotificationPriority
                self.ui_manager.notification_manager.push_toast(
                    "Tip: Left-Click to attack, Space to dodge roll!",
                    priority=NotificationPriority.HIGH
                )

    def _show_levelup_tip(self, **kwargs: Any) -> None:
        if "levelup" not in self.tutorial_flags:
            self.tutorial_flags.add("levelup")
            if hasattr(self, "ui_manager") and hasattr(self.ui_manager, "notification_manager"):
                from rpg.notification import NotificationPriority
                self.ui_manager.notification_manager.push_toast(
                    "Tip: Level Up! Press [C] to view Stats & Skills!",
                    priority=NotificationPriority.HIGH
                )

    def _show_quest_tip(self, **kwargs: Any) -> None:
        if "quest" not in self.tutorial_flags:
            self.tutorial_flags.add("quest")
            if hasattr(self, "ui_manager") and hasattr(self.ui_manager, "notification_manager"):
                from rpg.notification import NotificationPriority
                self.ui_manager.notification_manager.push_toast(
                    "Tip: Active quest targets are marked on your Minimap [M]!",
                    priority=NotificationPriority.HIGH
                )

    def _on_town_invested(self, investment_id: str = "", **kwargs: Any) -> None:

        names = {
            "silas_market": "Silas Royal Market (-20% Shop Tax)",
            "watchtower": "Village Watchtower (Raid Shield)",
            "master_forge": "Dennis Master Forge (Tier 2 Gear)"
        }
        inv_name = names.get(investment_id, investment_id.replace("_", " ").title())
        if hasattr(self, "ui_manager") and hasattr(self.ui_manager, "notification_manager"):
            from rpg.notification import NotificationPriority
            self.ui_manager.notification_manager.push_toast(
                f"🏛️ Settlement Upgraded: {inv_name}!",
                priority=NotificationPriority.HIGH
            )

    def _on_boss_defeated(self, boss_id: str = "", boss_name: str = "", **kwargs: Any) -> None:
        if boss_id == "mire_leviathan":
            if hasattr(self, "world_manager"):
                self.world_manager.leviathan_defeated = True
            if hasattr(self, "ui_manager") and hasattr(self.ui_manager, "celebration"):
                from rpg.celebration import CelebrationTier
                self.ui_manager.celebration.trigger_celebration(
                    CelebrationTier.MAJOR,
                    "MORVATH THE MIRE LEVIATHAN SLAIN!",
                    "The floodwaters recede. The Leylines of Asterra resonate with divine triumph!",
                    event_bus=self.event_bus
                )

    def toggle_fullscreen(self) -> None:
        """Toggles between fullscreen and windowed mode (no SCALED mode, Pygbag-compatible)."""
        self.is_fullscreen = not self.is_fullscreen
        flags = pygame.FULLSCREEN if self.is_fullscreen else 0
        self.screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT), flags)

    def persist_settings(self) -> None:
        """Persists user-facing settings to disk/localStorage."""
        from rpg.settings_store import save_settings
        save_settings({
            "music_volume": self.sound_manager.music_volume,
            "sfx_volume": self.sound_manager.sfx_volume,
            "target_fps": self.target_fps,
            "dialogue_speed": self.dialogue_speed,
            "difficulty_profile": self.difficulty_profile,
            "hud_mode": self.ui_manager.hud_mode,
        })

    def return_from_settings(self) -> None:
        """Returns to pause menu if opened during gameplay, otherwise returns to main menu."""
        self.persist_settings()
        if getattr(self, "_from_pause_menu", False):
            self.game_state = STATE_PAUSED
            self._from_pause_menu = False
            self.resume_map_music()
        else:
            self.game_state = STATE_MENU

    def resume_map_music(self) -> None:
        """Resumes the appropriate background music for the current map location."""
        if not hasattr(self, "world_manager") or not self.world_manager:
            return
        map_name = getattr(self.world_manager, "current_map_name", None)
        if not map_name:
            return
        if map_name == MAP_VILLAGE:
            self.sound_manager.play_music("village_music", force=True)
        elif map_name == MAP_FOREST:
            self.sound_manager.play_music("forest_music", force=True)
        elif map_name == MAP_LAKE:
            self.sound_manager.play_music("lake_music", force=True)
        elif map_name == MAP_DUNGEON and not getattr(self.world_manager, "boss_defeated", False):
            self.sound_manager.play_music("boss_music", force=True)
        else:
            self.sound_manager.play_music("dungeon_music", force=True)

    def is_save_allowed(self) -> Tuple[bool, str]:
        """
        Evaluates whether saving is safe and allowed based on region safety,
        enemy combat aggro, hostile proximity, and player health state.

        Returns:
            (allowed: bool, reason: str)
        """
        # 1. Player health / death status check
        if getattr(self.player, "state", "") == "dead" or getattr(self.player, "hp", 1) <= 0:
            return False, "Cannot save game while fallen or defeated!"

        current_map = getattr(self.world_manager, "current_map_name", "")

        # 2. Village is ALWAYS a designated safe zone
        if current_map == MAP_VILLAGE:
            return True, "Safe Zone (Village)"

        # 3. Wilderness threat checks (Forest, Cave, Crypt, etc.)
        threat_radius = 280.0  # ~9 tile radius

        enemies = getattr(self, "enemies", [])

        for enemy in enemies:
            if getattr(enemy, "hp", 1) <= 0:
                continue

            # Check if enemy is actively chasing / targeting the player
            if getattr(enemy, "state", "") in ("chase", "attack"):
                return False, f"Cannot save! In combat with {enemy.name}!"

            # Check proximity to hostile enemies in wilderness
            dist = self.player.pos.distance_to(enemy.pos)
            if dist < threat_radius:
                return False, f"Unsafe area! {enemy.name} is nearby."

        return True, "Safe to save"

    def open_fast_travel_menu(self, destinations: List[str]) -> None:
        """Opens the waypoint fast-travel picker for the given region ids."""
        self.fast_travel_destinations = list(destinations)
        self.fast_travel_index = 0
        self.ui_manager.open_panels = {"fast_travel"}
        self.sound_manager.play_sound("click")

    def confirm_fast_travel(self) -> None:
        """Travels to the selected waypoint if the destination is currently allowed."""
        if not self.fast_travel_destinations:
            return
        region_id = self.fast_travel_destinations[self.fast_travel_index % len(self.fast_travel_destinations)]
        can_travel, reason = self.world_manager.can_fast_travel(region_id, self)
        if not can_travel:
            self.ui_manager.show_banner("FAST TRAVEL LOCKED", reason, (240, 120, 30), duration=3.0)
            self.sound_manager.play_sound("error")
            return

        wp = WAYPOINT_POSITIONS[region_id]
        spawn_x = wp[0] * TILE_SIZE + TILE_SIZE // 2
        spawn_y = wp[1] * TILE_SIZE + TILE_SIZE // 2
        self.ui_manager.close_all_panels()
        self.world_manager.load_map(region_id, self.player, portal_spawn=True, portal_coord=(spawn_x, spawn_y))
        self.services.reset_services()
        self.sound_manager.play_sound("magic")

    def clear_transition_flags(self) -> None:
        """Purges any lingering state transition flags and forcefully closes all UI panels to ensure a clean state."""
        self._from_main_menu = False
        self._from_pause_menu = False
        if hasattr(self, "ui_manager") and self.ui_manager:
            self.ui_manager.close_all_panels()

    def reset_run_state(self) -> None:
        """
        Resets every run-scoped subsystem before starting a new adventure or
        loading a save. Global cross-run systems (Mythos, achievements,
        bestiary) and long-lived infrastructure are preserved.
        """
        # Player stats, inventory, equipment, buffs and skills
        self.player.reset_run_state()

        # Core run managers (reset in place: callers may hold references)
        self.world_manager.reset()
        self.quest_manager.reset()
        self.factions.reset()
        self.npc_memory.reset()
        self.memory_manager.reset()
        self.reputation_manager.reset()
        self.bounty_manager.reset()

        # Living world simulation, including scheduler/progression/director/schedules/economy
        self.living_world.reset()

        # Expansion pillars owned directly by Game
        for manager_attr in (
            "conspiracy_manager", "outpost_manager", "epoch_manager", "monopoly_manager",
            "dungeon_architect", "chrono_manager", "discovery_manager",
            "mire_manager", "leyline_manager", "pact_manager",
        ):
            manager = getattr(self, manager_attr, None)
            if manager is not None and hasattr(manager, "reset"):
                manager.reset()

        self.style_scoring.reset()

        # Re-link cached aliases after resets
        self.world_state = self.living_world.world_state
        self.ecology = self.living_world.ecology
        self.caravans = self.living_world.caravans
        self.nemesis_manager = self.living_world.nemesis
        self.companion_manager = self.living_world.companions
        self.festival_manager = self.living_world.festival
        self.living_world.faction_war.faction_manager = self.factions
        self.companion_sprite = None
        self.enemies.clear()
        self.minimap.current_map_name = ""

        # UI / dialogue / transition state
        self.dialogue_manager.close()
        self.ui_manager.close_all_panels()
        self.clear_transition_flags()

    def start_new_game(self) -> None:
        """Resets variables and loads the starting Village map."""
        self.reset_run_state()

        # Re-apply cross-run Mythos inheritance after the reset
        if hasattr(self, "mythos_reader"):
            self.mythos_reader.apply_historical_world_buffs()
            self.mythos_reader.inject_legend_into_dialogue_manager(self.dialogue_manager)

        # Reset tutorial flags and push initial onboarding notifications for New Adventure
        self.tutorial_flags.clear()
        if hasattr(self, "ui_manager") and self.ui_manager:
            self.ui_manager.show_banner(
                "WELCOME TO ASTERRA",
                f"Mode: {self.difficulty_profile.upper()} · Press [I] Backpack, [C] Character, [M] Minimap",
                color=(255, 215, 0),
                duration=6.0
            )

        if hasattr(self, "notification_manager") and self.notification_manager:
            from rpg.notification import NotificationPriority
            self.notification_manager.active_toasts.clear()
            self.notification_manager.toast_queue.clear()
            self.notification_manager.push_toast(
                f"Difficulty Mode: {self.difficulty_profile.upper()} (Adjust in Settings [ESC])",
                priority=NotificationPriority.HIGH
            )
            self.notification_manager.push_toast(
                "Welcome to Asterra! Press [I] Backpack, [C] Character, [M] Minimap",
                priority=NotificationPriority.HIGH
            )

        # Load map and switch state to PLAYING
        self.world_manager.load_map(MAP_VILLAGE, self.player, portal_spawn=False)
        self.services.reset_services()

        self.sound_manager.play_music("village_music", force=True)
        self.game_state = STATE_PLAYING

    def respawn_player(self) -> None:
        """
        Respawns the player at the Village safe zone with death penalties while maintaining full world state:
        1. Player ALWAYS respawns at MAP_VILLAGE.
        2. Un-equipped inventory items drop at the death location (death_pos in death_map)
           with a 300s (5-minute) despawn timer (Minecraft-style).
        3. XP Penalty: -25% of current level XP requirement (minimum 0). Permanent.
        4. Gold Penalty: -30% of current Gold. Permanent, not recoverable.
        5. Equipped gear, quests, map exploration, chests, boss kills, and world simulation stay intact.
        """
        import random
        player = self.player
        death_map = getattr(self.world_manager, "current_map_name", MAP_VILLAGE)
        death_pos = (player.pos.x, player.pos.y)

        if not hasattr(self.world_manager, "persistent_dropped_items"):
            self.world_manager.persistent_dropped_items = {}

        if death_map not in self.world_manager.persistent_dropped_items:
            self.world_manager.persistent_dropped_items[death_map] = []

        # 1. Store un-equipped inventory items to persistent dropped items for death_map
        for idx in range(len(player.inventory.slots)):
            item = player.inventory.slots[idx]
            if item is not None:
                scatter_offset = (
                    death_pos[0] + random.uniform(-20.0, 20.0),
                    death_pos[1] + random.uniform(-20.0, 20.0)
                )
                self.world_manager.persistent_dropped_items[death_map].append({
                    "pos": scatter_offset,
                    "item": item,
                    "despawn_timer": 300.0
                })
                player.inventory.slots[idx] = None

        # 2. Apply XP and Gold penalties
        xp_loss = int(player.xp_needed * 0.25)
        gold_loss = int(player.gold * 0.30)

        player.xp = max(0, player.xp - xp_loss)
        player.gold = max(0, player.gold - gold_loss)

        # 3. Restore Player Vitals & State Machine
        player.state = "idle"
        player.action_timer = 0.0
        player.frame_index = 0.0
        player.is_invincible = False
        player.hp = player.max_hp
        player.mana = player.max_mana
        player.stamina = player.max_stamina

        # 4. ALWAYS respawn player at MAP_VILLAGE (Village safe town)
        self.world_manager.load_map(MAP_VILLAGE, player, portal_spawn=False)

        self.clear_transition_flags()
        self.game_state = STATE_PLAYING
        self.sound_manager.play_sound("levelup")
        from rpg.combat import DamageNumber
        DamageNumber(player.rect.center, f"RESPAWNED IN VILLAGE! (-{xp_loss} XP, -{gold_loss} Gold)", (255, 215, 0), [self.ui_sprites], size=18)
