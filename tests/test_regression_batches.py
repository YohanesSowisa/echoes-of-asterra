"""
Echoes of Asterra - Cross-module regression batches
Covers fixes from the audit batches: save/reset/loot/weather/enemies/crypt,
event wiring, chrono payload rewind, and UI/world/enemy/game package splits.
"""
import os
import tempfile
import unittest
from unittest.mock import patch

# Configure headless Pygame environment
os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"

import pygame

from rpg.constants import (
    QUEST_ACTIVE, STATE_MENU, STATE_PLAYING, STATE_SETTINGS, STATE_PAUSED, STATE_DIALOGUE, STATE_VICTORY
)
from rpg.settings import SCREEN_WIDTH, SCREEN_HEIGHT
from rpg.game import Game
from rpg.save import SaveSystem
from rpg.items import create_item


class TestBatch2Regressions(unittest.TestCase):
    """Regression coverage for save/load, run reset, death loot, weather, enemies and crypt depth."""

    def setUp(self) -> None:
        pygame.init()
        self.screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
        self.game = Game(self.screen)
        self.game.start_new_game()

    def _save_and_reload(self) -> None:
        import rpg.save as save_mod
        with tempfile.TemporaryDirectory() as td:
            target = os.path.join(td, "savegame_98.json")
            with patch.object(save_mod, "get_save_path", lambda slot: target):
                self.assertTrue(SaveSystem.save_game(self.game.player, self.game.quest_manager, self.game.world_manager, slot=98))
                self.assertTrue(SaveSystem.load_game(self.game.player, self.game.quest_manager, self.game.world_manager, slot=98))

    def test_new_game_resets_run_state(self) -> None:
        """A new adventure must not inherit day, waypoints, hotbar, cooldowns or stats,
        while global systems (achievements, bestiary, Mythos) stay intact."""
        g = self.game
        g.living_world.scheduler.day = 7
        g.world_manager.activated_waypoints.add("forest")
        g.player.inventory.quick_slots[1] = "Asterra Sword"
        g.player.potion_cooldown_timer = 2.5
        g.player.level = 9
        g.player.base_max_hp = 500
        g.achievement_manager.achievements["first_blood"].unlocked = True
        g.bestiary_manager.entries["slime"].kills = 7
        mythos_records = list(g.mythos_manager.records)

        g.start_new_game()

        self.assertEqual(g.living_world.scheduler.day, 1)
        self.assertEqual(g.world_manager.activated_waypoints, {"village"})
        self.assertEqual(g.player.inventory.quick_slots[1], "Red Potion")
        self.assertEqual(g.player.potion_cooldown_timer, 0.0)
        self.assertEqual(g.player.level, 1)
        self.assertEqual(g.player.base_max_hp, 100)
        self.assertTrue(g.achievement_manager.achievements["first_blood"].unlocked)
        self.assertEqual(g.bestiary_manager.entries["slime"].kills, 7)
        self.assertEqual(g.mythos_manager.records, mythos_records)

    def test_load_resets_managers_missing_from_payload(self) -> None:
        """Applying a payload with empty manager data must clear stale in-memory state."""
        g = self.game
        payload = SaveSystem.build_save_payload(g.player, g.quest_manager, g.world_manager)
        payload["outposts"] = {}
        g.outpost_manager.outposts["stale_key"] = object()

        self.assertTrue(SaveSystem.apply_save_payload(payload, g.player, g.quest_manager, g.world_manager))
        self.assertNotIn("stale_key", g.outpost_manager.outposts)

    def test_save_load_restores_position_and_xp_needed(self) -> None:
        """Loading must restore the exact position and XP requirement, not the map spawn."""
        g = self.game
        g.world_manager.load_map("forest", g.player, portal_spawn=False)
        spawn = g.world_manager.current_map_data["player_spawn"]
        target_pos = (spawn[0] + 48, spawn[1])
        g.player.pos.update(*target_pos)
        g.player.hitbox.center = (int(g.player.pos.x), int(g.player.pos.y))
        g.player.rect.center = g.player.hitbox.center
        g.player.level = 5
        g.player.xp_needed = int(180 * 5 ** 1.5)

        self._save_and_reload()

        self.assertEqual((g.player.pos.x, g.player.pos.y), (float(target_pos[0]), float(target_pos[1])))
        self.assertEqual(g.player.level, 5)
        self.assertEqual(g.player.xp_needed, int(180 * 5 ** 1.5))

    def test_crypt_depth_persists_across_save_load(self) -> None:
        """Reloading the crypt must not increment depth, and saved depth must be restored."""
        g = self.game
        g.world_manager.load_map("crypt", g.player, portal_spawn=False)
        g.world_manager.load_map("crypt", g.player, portal_spawn=False)
        self.assertEqual(g.world_manager.dungeon_depth, 1)

        g.world_manager.dungeon_depth = 4
        self._save_and_reload()

        self.assertEqual(g.world_manager.current_map_name, "crypt")
        self.assertEqual(g.world_manager.dungeon_depth, 4)

    def test_death_loot_timer_and_pickup_cleanup(self) -> None:
        """Death loot must not create gold items, must tick down, and must leave the registry on pickup."""
        g = self.game
        g.player.inventory.slots = [None] * g.player.inventory.size
        g.player.inventory.add_item(create_item("Rusty Sword", 1, roll_equipment_affixes=False))
        g.player.gold = 1000
        g.world_manager.load_map("forest", g.player, portal_spawn=False)

        g.respawn_player()

        self.assertEqual(g.player.gold, 700)
        drops = g.world_manager.persistent_dropped_items["forest"]
        self.assertEqual([d["item"].name for d in drops], ["Rusty Sword"])

        g.world_manager.load_map("forest", g.player, portal_spawn=False)
        drop = next(s for s in g.dropped_items if getattr(s, "persistent_entry", None) is not None)

        g.player.pos.update(50, 50)
        drop.update(1.0)
        self.assertAlmostEqual(drop.persistent_entry["despawn_timer"], drop.despawn_timer)
        self.assertLess(drop.despawn_timer, 300.0)

        g.player.pos.update(drop.pos)
        g.player.inventory.slots = [None] * g.player.inventory.size
        for _ in range(120):
            drop.update(0.016)
            if drop not in g.dropped_items:
                break

        self.assertNotIn(drop, g.dropped_items)
        self.assertEqual(len(g.world_manager.persistent_dropped_items["forest"]), 0)

    def test_weather_spawns_rain_only_for_rain(self) -> None:
        """Rain must spawn rain particles; fog must spawn none."""
        from rpg.weather import WEATHER_RAIN, WEATHER_FOG
        g = self.game
        camera = pygame.math.Vector2(0, 0)

        g.weather.change_weather(WEATHER_RAIN)
        g.weather.intensity = 1.0
        for _ in range(30):
            g.weather.update(g.particles, camera, 1 / 60)
        self.assertTrue(g.weather.weather_particles)
        self.assertTrue(all(type(p).__name__ in ("RainStreak", "RainRipple") for p in g.weather.weather_particles))

        g.weather.change_weather(WEATHER_FOG)
        g.weather.intensity = 1.0
        for _ in range(30):
            g.weather.update(g.particles, camera, 1 / 60)
        self.assertEqual(g.weather.weather_particles, [])

    def test_dead_enemy_is_pruned_and_does_not_block_save(self) -> None:
        """Killed enemies must leave game.enemies and stop blocking wilderness saves."""
        g = self.game
        g.world_manager.load_map("forest", g.player, portal_spawn=False)
        enemy = g.enemies[0]
        enemy.take_damage(99999)
        for _ in range(600):
            enemy.update(0.016)
            if enemy not in g.enemies:
                break

        self.assertNotIn(enemy, g.enemies)
        for other in g.enemies:
            other.pos.update(99999, 99999)
        self.assertTrue(g.is_save_allowed()[0])

    def test_bounty_board_resets_and_roundtrips(self) -> None:
        """Bounty board state must survive save/load and clear on New Game."""
        g = self.game
        g.bounty_manager.refresh_board(5)
        bounty = g.bounty_manager.available_bounties[0]
        g.bounty_manager.accept_bounty(bounty)

        self._save_and_reload()

        self.assertEqual([b.bounty_id for b in g.bounty_manager.active_bounties], [bounty.bounty_id])
        g.start_new_game()
        self.assertEqual(g.bounty_manager.active_bounties, [])
        self.assertEqual(g.bounty_manager.available_bounties, [])

    def test_dynamic_quest_roundtrip(self) -> None:
        """Dynamically generated quests (emergent) must be recreated with their progress."""
        from rpg.quests import Quest, QuestObjective
        g = self.game
        quest = Quest(
            "emergent_test", "Emergent Test", "Generated at runtime",
            [QuestObjective("Kill 2 slimes", "kill", "slime", 2)],
            {"exp": 10, "gold": 5}
        )
        quest.status = QUEST_ACTIVE
        quest.objectives[0].set_progress(2)
        g.quest_manager.quests["emergent_test"] = quest

        self._save_and_reload()

        restored = g.quest_manager.quests.get("emergent_test")
        self.assertIsNotNone(restored)
        self.assertEqual(restored.title, "Emergent Test")
        self.assertEqual(restored.objectives[0].current_count, 2)

    def test_player_titles_roundtrip(self) -> None:
        """Earned titles must render, persist across save/load, and clear on New Game."""
        g = self.game
        g.player.titles = {"Crypt Sovereign", "The Sovereign Baron"}
        g.ui_manager.open_panels = {"character"}
        g.draw()

        self._save_and_reload()

        self.assertEqual(g.player.titles, {"Crypt Sovereign", "The Sovereign Baron"})
        g.start_new_game()
        self.assertEqual(g.player.titles, set())

class TestBatch3Regressions(unittest.TestCase):
    """Regression coverage for event payloads, hazards, fast travel, bestiary, map cache and legacy keys."""

    def setUp(self) -> None:
        pygame.init()
        self.screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
        self.game = Game(self.screen)
        self.game.start_new_game()

    def test_notification_feed_uses_game_manager(self) -> None:
        """The drawn notification feed must be the same manager the game pushes to."""
        self.assertIs(self.game.ui_manager.notifications, self.game.notification_manager)

    def test_enemy_killed_event_feeds_living_world(self) -> None:
        """enemy_killed must carry map_name so faction activity, kill counts and achievements update."""
        g = self.game
        g.world_manager.load_map("forest", g.player, portal_spawn=False)
        g.living_world.faction_war.zone_kills["forest"] = 0
        enemy = g.enemies[0]
        enemy.take_damage(99999)
        for _ in range(600):
            enemy.update(0.016)
            if enemy not in g.enemies:
                break

        self.assertEqual(g.living_world.faction_war.zone_kills["forest"], 1)
        self.assertEqual(g.player.kill_count, 1)
        self.assertTrue(g.achievement_manager.achievements["first_blood"].unlocked)

    def test_crypt_spawns_hazard_tiles(self) -> None:
        """Generated dungeon hazards must be instantiated and survive an update/draw frame."""
        g = self.game
        g.world_manager.load_map("crypt", g.player, portal_spawn=False)
        self.assertTrue(g.world_manager.current_map_data.get("hazards"))
        self.assertGreater(len(g.hazard_tiles), 0)
        g.update()
        g.draw()

    def test_obelisk_opens_fast_travel_menu(self) -> None:
        """An activated obelisk must open a working fast-travel picker."""
        g = self.game
        g.world_manager.activated_waypoints.add("forest")
        g.world_manager.load_map("village", g.player, portal_spawn=False)
        obelisk = next(iter(g.waypoint_obelisks))
        obelisk.interact(g.player)

        self.assertIn("fast_travel", g.ui_manager.open_panels)
        self.assertIn("forest", g.fast_travel_destinations)
        can_travel, _ = g.world_manager.can_fast_travel("forest", g)
        self.assertTrue(can_travel)

        g.confirm_fast_travel()
        self.assertEqual(g.world_manager.current_map_name, "forest")

    def test_player_slow_effect_reduces_speed(self) -> None:
        """Ice hazards must be able to slow the player."""
        g = self.game
        g.player.apply_slow_effect(1.0)
        g.input_handler.update_keyboard_states = lambda: None
        g.input_handler.move_dir.update(1, 0)
        g.player.handle_movement_input(g.input_handler)
        self.assertLess(g.player.velocity.length(), g.player.speed)

    def test_legacy_save_load_keys_removed(self) -> None:
        """Unused F5/F9 bindings must not linger in settings or input actions."""
        from rpg import settings
        self.assertFalse(hasattr(settings, "KEY_SAVE"))
        self.assertFalse(hasattr(settings, "KEY_LOAD"))
        self.assertNotIn("save", self.game.input_handler.actions)
        self.assertNotIn("load", self.game.input_handler.actions)

    def test_bestiary_manager_loads_persisted_file(self) -> None:
        """A fresh BestiaryManager must load kills from its global save file."""
        import rpg.bestiary as bestiary_mod
        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(td, "bestiary.json")
            with patch.object(bestiary_mod, "BESTIARY_SAVE_PATH", path):
                first = bestiary_mod.BestiaryManager()
                first.entries["goblin"].kills = 3
                first.entries["goblin"].unlocked = True
                first.save_bestiary()

                second = bestiary_mod.BestiaryManager()
                self.assertEqual(second.entries["goblin"].kills, 3)

    def test_map_cache_records_generator_version(self) -> None:
        """Saved map layouts must carry the generator version used to build them."""
        import json
        from rpg.map_loader import MapGenerator, MAP_GENERATOR_VERSION
        MapGenerator.generate("village")
        path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "maps", "village.json")
        with open(path) as f:
            self.assertEqual(json.load(f).get("generator_version"), MAP_GENERATOR_VERSION)

    def test_leviathan_reinforcements_join_enemy_registry(self) -> None:
        """Summoned BogLeeches must be appended to game.enemies so they can be damaged."""
        g = self.game
        g.world_manager.load_map("submerged_temple", g.player, portal_spawn=False)
        boss = next((e for e in g.enemies if type(e).__name__ == "MireLeviathanBoss"), None)
        self.assertIsNotNone(boss)

        boss.hp = boss.max_hp
        boss.take_damage(boss.max_hp // 2 + 1)

        leeches = [e for e in g.enemies if type(e).__name__ == "BogLeech"]
        self.assertEqual(len(leeches), 2)

class TestChronoPayloadRewind(unittest.TestCase):
    """Regression coverage for the B' Chrono rewind: full save payload snapshots and restore."""

    def setUp(self) -> None:
        pygame.init()
        self.screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
        self.game = Game(self.screen)
        self.game.start_new_game()
        self.chrono = self.game.chrono_manager
        self.chrono.history.clear()

    def test_day_change_records_snapshot_automatically(self) -> None:
        """day_changed must capture a snapshot even without an explicit game_state argument."""
        self.chrono._on_day_changed(day=self.game.day)
        self.assertEqual(len(self.chrono.history), 1)
        self.assertTrue(self.chrono.history[0].save_payload)

    def test_snapshot_payload_does_not_nest_chrono(self) -> None:
        """A snapshot payload must exclude Chrono itself to avoid recursive history."""
        self.chrono._on_day_changed(day=self.game.day)
        self.assertNotIn("chrono", self.chrono.history[0].save_payload)

    def test_rewind_restores_full_payload_state(self) -> None:
        """Rewinding must restore gold, XP, position, waypoints and day from the payload."""
        g = self.game
        self.chrono._on_day_changed(day=g.day)
        snap_gold = g.player.gold
        snap_xp = g.player.xp
        snap_pos = (g.player.pos.x, g.player.pos.y)

        g.player.gold = 999
        g.player.xp = 12345
        g.player.pos.update(500, 500)
        g.world_manager.activated_waypoints.add("forest")
        g.living_world.scheduler.day = 5
        g.player.inventory.add_item(create_item("Chrono-Weaver Hourglass", 1))

        ok, _, target = self.chrono.execute_temporal_rewind(g, days_to_rewind=1)

        self.assertTrue(ok)
        self.assertIsNotNone(target)
        self.assertEqual(g.player.gold, snap_gold)
        self.assertEqual(g.player.xp, snap_xp)
        self.assertEqual((g.player.pos.x, g.player.pos.y), snap_pos)
        self.assertEqual(g.world_manager.activated_waypoints, {"village"})
        self.assertEqual(g.living_world.scheduler.day, 1)
        self.assertFalse(g.player.inventory.has_item("Chrono-Weaver Hourglass", 1))
        self.assertIsNotNone(self.chrono.active_doppelganger)
        self.assertEqual(self.chrono.total_rewinds_performed, 1)

    def test_save_payload_size_stays_bounded_with_chrono_history(self) -> None:
        """Chrono snapshots must not explode or recurse inside the save payload."""
        import json
        g = self.game
        for _ in range(4):
            self.chrono._on_day_changed(day=g.day)
            g.living_world.scheduler.day += 1

        payload = SaveSystem.build_save_payload(g.player, g.quest_manager, g.world_manager)
        size = len(json.dumps(payload))

        self.assertIn("chrono", payload)
        self.assertLess(size, 512 * 1024, f"save payload grew to {size} bytes")

class TestBatch4Regressions(unittest.TestCase):
    """Regression coverage for reachable alliance quests, settings, storage and save integrity."""

    def setUp(self) -> None:
        pygame.init()
        self.screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
        self.game = Game(self.screen)
        self.game.start_new_game()

    def test_alliance_quests_accept_from_town_board(self) -> None:
        """Both alliance forks must be reachable in-game and remain mutually exclusive."""
        g = self.game
        qm = g.quest_manager
        main = qm.quests["main_quest"]
        main.status = QUEST_ACTIVE
        main.objectives[0].set_progress(1)

        board = next(n for n in g.npcs if type(n).__name__ == "TownNoticeboard")
        board.interact()
        node = g.dialogue_manager.current_node
        choice = next(c for c in node.choices if "ALLIANCE" in c.text and "Knights" in c.text)
        choice.callback()

        self.assertEqual(qm.quests["knight_path_quest"].status, QUEST_ACTIVE)
        self.assertFalse(qm.is_quest_available("shadow_path_quest"))

    def test_save_payload_has_single_source_for_world_state(self) -> None:
        """world_state and progression must live only inside living_world."""
        payload = SaveSystem.build_save_payload(self.game.player, self.game.quest_manager, self.game.world_manager)
        self.assertNotIn("world_simulation", payload)
        self.assertNotIn("progression", payload)
        self.assertIn("living_world", payload)

    def test_save_game_reports_write_failure(self) -> None:
        """save_game must return False when the storage layer reports a write failure."""
        import rpg.save as save_mod
        with patch.object(save_mod.SaveSystem, "_write_save_json", return_value=False):
            ok = SaveSystem.save_game(self.game.player, self.game.quest_manager, self.game.world_manager, slot=97)
        self.assertFalse(ok)

    def test_storage_roundtrip(self) -> None:
        """The shared storage helper must persist and reload JSON atomically."""
        from rpg import storage
        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(td, "state.json")
            self.assertTrue(storage.save_json(path, {"a": 1}))
            self.assertEqual(storage.load_json(path), {"a": 1})
            self.assertEqual(storage.load_json(os.path.join(td, "missing.json"), default=[]), [])

    def test_settings_roundtrip(self) -> None:
        """User settings must persist known keys and fill defaults for the rest."""
        import rpg.settings_store as store
        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(td, "settings.json")
            with patch.object(store, "SETTINGS_FILE_PATH", path):
                self.assertTrue(store.save_settings({
                    "music_volume": 0.1,
                    "target_fps": 30,
                    "difficulty_profile": "veteran",
                }))
                loaded = store.load_settings()
                self.assertEqual(loaded["music_volume"], 0.1)
                self.assertEqual(loaded["target_fps"], 30)
                self.assertEqual(loaded["difficulty_profile"], "veteran")
                self.assertEqual(loaded["dialogue_speed"], "normal")

    def test_persist_settings_writes_current_values(self) -> None:
        """Game.persist_settings must write the live settings to storage."""
        import rpg.settings_store as store
        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(td, "settings.json")
            with patch.object(store, "SETTINGS_FILE_PATH", path):
                self.game.target_fps = 30
                self.game.persist_settings()
                self.assertEqual(store.load_settings()["target_fps"], 30)

class TestModule52Regressions(unittest.TestCase):
    """Regression coverage for event error handling, atomic inventory adds and wired attributes."""

    def setUp(self) -> None:
        pygame.init()
        self.screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
        self.game = Game(self.screen)
        self.game.start_new_game()

    def test_event_bus_strict_mode_reraises(self) -> None:
        """Strict EventBus mode must surface listener errors to tests."""
        from rpg.events import EventBus
        bus = EventBus(strict=True)

        def boom(**kwargs):
            raise RuntimeError("boom")

        bus.subscribe("x", boom)
        with self.assertRaises(RuntimeError):
            bus.emit("x")

    def test_event_bus_default_mode_isolates_listener_errors(self) -> None:
        """Production EventBus must log a listener error and still call the next listener."""
        from rpg.events import EventBus
        bus = EventBus()
        calls = []

        def boom(**kwargs):
            raise RuntimeError("boom")

        def ok(**kwargs):
            calls.append(1)

        bus.subscribe("x", boom)
        bus.subscribe("x", ok)
        bus.emit("x")
        self.assertEqual(calls, [1])

    def test_inventory_add_item_is_atomic_on_failure(self) -> None:
        """A failed add must not partially modify existing stacks or slots."""
        from rpg.inventory import Inventory
        inv = Inventory(2)
        first = create_item("Red Potion", 1, roll_equipment_affixes=False)
        max_stack = first.max_stack
        inv.slots[0] = create_item("Red Potion", max_stack - 1)
        inv.slots[1] = create_item("Red Potion", max_stack)

        before = [(s.name, s.quantity) if s else None for s in inv.slots]
        self.assertFalse(inv.add_item(create_item("Red Potion", 5)))
        after = [(s.name, s.quantity) if s else None for s in inv.slots]
        self.assertEqual(before, after)

    def test_pact_ability_accepts_enemy_list(self) -> None:
        """Casting a pact ability must not call sprite-group methods on the enemy list."""
        result = self.game.player.execute_pact_ability()
        self.assertIsInstance(result, tuple)

    def test_weather_backward_compatible_alias(self) -> None:
        """Legacy `current_weather` readers must see the real weather state."""
        self.assertEqual(self.game.weather.current_weather, self.game.weather.state)

class TestModule53Regressions(unittest.TestCase):
    """Regression coverage for cached particle surfaces, alpha buckets, fonts and profiling."""

    def setUp(self) -> None:
        pygame.init()
        self.screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))

    def test_rain_streak_surface_is_reused(self) -> None:
        """Rain streaks must pre-render once instead of allocating a surface per frame."""
        from rpg.weather import RainStreak
        streak = RainStreak(pygame.math.Vector2(100, 100), pygame.math.Vector2(-120, 650), 20.0, 180)
        target = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        streak.draw(target, pygame.math.Vector2(0, 0))
        first = streak._surface
        streak.draw(target, pygame.math.Vector2(0, 0))
        self.assertIs(streak._surface, first)

    def test_damage_number_alpha_bucket_reuses_image(self) -> None:
        """Damage numbers should only re-render when the alpha bucket changes."""
        from rpg.combat import DamageNumber
        from rpg.sprite import YSortedGroup
        group = YSortedGroup()
        number = DamageNumber((100, 100), "12", (255, 255, 255), [group])
        number.timer = 0.60
        number.update(0.001)
        first = number.image
        number.update(0.001)
        self.assertIs(number.image, first)

    def test_font_cache_returns_same_object(self) -> None:
        """Repeated font lookups must return the cached instance."""
        from rpg.fonts import get_font
        self.assertIs(get_font(16), get_font(16))

    def test_world_sprite_surface_rebuild_is_throttled(self) -> None:
        """Animated world sprites must not rebuild their surface every frame."""
        from unittest.mock import MagicMock
        from rpg.world import WaypointObelisk
        sprite = WaypointObelisk((100, 100), "village", True, [])
        sprite._build_surface = MagicMock()
        with patch("rpg.world.interactables._ANIMATED_SURFACE_INTERVAL_MS", 10000):
            sprite.update(0.016)
            sprite.update(0.016)
        self.assertEqual(sprite._build_surface.call_count, 1)

    def test_profiling_samples_close_on_dialogue_return(self) -> None:
        """Early returns in Game.update must still close the profiling sample."""
        game = Game(self.screen)
        game.start_new_game()
        game.services.profiling.enabled = True
        from rpg.constants import STATE_DIALOGUE
        game.game_state = STATE_DIALOGUE
        game.update()
        self.assertNotIn("update", game.services.profiling._start_times)


class TestInputEventPaths(unittest.TestCase):
    """Exercises real KEYDOWN paths through Game.process_events."""

    def setUp(self) -> None:
        pygame.init()
        pygame.event.clear()
        self.screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
        self.game = Game(self.screen)
        self.game.start_new_game()

    def _press(self, key: int) -> None:
        pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=key, unicode="", mod=0))
        self.game.update()

    def test_menu_navigation_and_new_adventure(self) -> None:
        g = self.game
        g.game_state = STATE_MENU
        g.ui_manager.menu_select_idx = 0
        self._press(pygame.K_DOWN)
        self.assertEqual(g.ui_manager.menu_select_idx, 1)
        self._press(pygame.K_UP)
        self.assertEqual(g.ui_manager.menu_select_idx, 0)
        self._press(pygame.K_RETURN)
        self.assertEqual(g.game_state, STATE_PLAYING)

    def test_settings_navigation_and_escape(self) -> None:
        g = self.game
        g.game_state = STATE_SETTINGS
        g.ui_manager.settings_select_idx = 0
        old_volume = g.sound_manager.music_volume
        self._press(pygame.K_RIGHT)
        self.assertGreaterEqual(g.sound_manager.music_volume, old_volume)
        self._press(pygame.K_DOWN)
        self.assertEqual(g.ui_manager.settings_select_idx, 1)
        self._press(pygame.K_ESCAPE)
        self.assertEqual(g.game_state, STATE_MENU)

    def test_panel_toggle_and_escape_roundtrip(self) -> None:
        g = self.game
        g.game_state = STATE_PLAYING
        self._press(pygame.K_i)
        self.assertIn("inventory", g.ui_manager.open_panels)
        self._press(pygame.K_ESCAPE)
        self.assertNotIn("inventory", g.ui_manager.open_panels)
        self._press(pygame.K_v)
        self.assertIn("character", g.ui_manager.open_panels)
        self._press(pygame.K_ESCAPE)
        self.assertNotIn("character", g.ui_manager.open_panels)

    def test_inventory_wasd_navigation(self) -> None:
        g = self.game
        g.game_state = STATE_PLAYING
        self._press(pygame.K_i)
        g.ui_manager.selected_inventory_slot = 0
        self._press(pygame.K_d)
        self.assertEqual(g.ui_manager.selected_inventory_slot, 1)
        self._press(pygame.K_s)
        self.assertEqual(g.ui_manager.selected_inventory_slot, 7)
        self._press(pygame.K_a)
        self.assertEqual(g.ui_manager.selected_inventory_slot, 6)
        self._press(pygame.K_ESCAPE)

    def test_pause_menu_escape_roundtrip(self) -> None:
        g = self.game
        g.game_state = STATE_PLAYING
        self._press(pygame.K_ESCAPE)
        self.assertEqual(g.game_state, STATE_PAUSED)
        self._press(pygame.K_ESCAPE)
        self.assertEqual(g.game_state, STATE_PLAYING)

    def test_dialogue_advance_and_close(self) -> None:
        from rpg.dialogue import DialogueNode
        g = self.game
        g.dialogue_manager.add_node(DialogueNode("review_node", "Tester", "Hello there.", []))
        g.dialogue_manager.start_dialogue("review_node")
        g.game_state = STATE_DIALOGUE
        self._press(pygame.K_SPACE)
        self.assertTrue(g.dialogue_manager.typing_finished)
        self._press(pygame.K_SPACE)
        self.assertIsNone(g.dialogue_manager.current_node)
        self.assertEqual(g.game_state, STATE_PLAYING)


class TestFinalReviewFixes(unittest.TestCase):
    """Closes the findings from the final whole-codebase review (F1-F6)."""

    def setUp(self) -> None:
        pygame.init()
        pygame.event.clear()
        self.screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
        self.game = Game(self.screen)
        self.game.start_new_game()

    def test_envoy_quest_reachable_and_progresses(self) -> None:
        """Assassins must spawn in the Ruins and register as shadow_assassin kills."""
        g = self.game
        quest = g.quest_manager.quests["quest_conspiracy_envoy"]
        quest.status = QUEST_ACTIVE

        g.world_manager.load_map("ruins", g.player, portal_spawn=False)
        assassins = [e for e in g.enemies if type(e).__name__ == "ShadowAssassin"]
        self.assertEqual(len(assassins), 3)

        assassin = assassins[0]
        assassin.take_damage(99999)
        for _ in range(600):
            assassin.update(0.016)
            if assassin not in g.enemies:
                break

        self.assertEqual(quest.objectives[0].current_count, 1)

    def test_main_quest_completion_triggers_victory(self) -> None:
        """Finishing the main quest must reach the Victory screen."""
        g = self.game
        quest = g.quest_manager.quests["main_quest"]
        quest.status = QUEST_ACTIVE
        g.player.inventory.add_item(create_item("Iron Ore", 3))
        for obj in quest.objectives:
            obj.set_progress(obj.required_count)

        g.update()

        self.assertEqual(g.game_state, STATE_VICTORY)

    def test_elite_and_nemesis_flags_exist(self) -> None:
        """Bosses and Nemesis captains must expose the flags their consumers read."""
        from rpg.enemy import MireLeviathanBoss, NemesisCaptainEnemy
        from rpg.boss import Boss
        self.assertTrue(Boss.is_elite)
        self.assertTrue(MireLeviathanBoss.is_elite)
        self.assertTrue(NemesisCaptainEnemy.is_elite)
        self.assertTrue(NemesisCaptainEnemy.is_nemesis)

    def test_custom_enemy_sprite_assets_are_valid(self) -> None:
        """Custom enemies must use existing sprite assets, with a safe fallback for unknown keys."""
        from rpg.animation import entity_assets
        from rpg.enemy import ShadowAssassin, ChronoDoppelganger, AeonSentinel, Enemy
        for enemy in (ShadowAssassin((0, 0), []), ChronoDoppelganger((0, 0), []), AeonSentinel((0, 0), [])):
            self.assertIn(enemy.asset_key, entity_assets, type(enemy).__name__)
        fallback = Enemy((0, 0), [], "Probe", "missing_asset_key")
        self.assertIn("idle", fallback.sprite_animation)


if __name__ == "__main__":
    unittest.main()
