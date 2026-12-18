"""
Echoes of Asterra - Full Living World 30-Day Simulation Soak & Integration Test
Simulates >= 30 consecutive in-game days with all 22 subsystems and 8 master expansion pillars
active concurrently in a headless environment (SDL_VIDEODRIVER=dummy).

Features:
1. Virtual clock step ticker (Option A time compression): Advances 10.0s per frame without altering production code.
2. Cross-pillar scheduled event triggers (Companions, Pacts, Outposts, Nemesis, Epochs, Conspiracy, Monopoly, Chrono).
3. Continuous multi-pillar invariant checks at every day tick.
4. Per-manager execution time profiling via time.perf_counter.
5. Save/Load serialization roundtrip validation (Schema v7, slot 99).
"""
import os
import time
import tempfile
import unittest
from typing import Dict, List
from unittest.mock import patch

# Configure headless Pygame environment
os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"

import pygame

from rpg.constants import (
    STATE_PLAYING,
    QUEST_ACTIVE,
    MAP_VILLAGE,
    MAP_FOREST,
    MAP_RUINS,
    MAP_CAVE,
    MAP_LAKE,
    MAP_MOUNTAIN,
    MAP_DUNGEON,
    MAP_SECRET,
    MAP_SUNKEN_MIRE,
    MAP_SUBMERGED_TEMPLE,
    MAP_CRYPT
)
from rpg.settings import SCREEN_WIDTH, SCREEN_HEIGHT, DAY_LENGTH_SECONDS
from rpg.game import Game
from rpg.save import SaveSystem, get_save_path
from rpg.pacts import PACT_VOID, PACT_TITAN, PACT_SOLAR
from rpg.epochs import EPOCH_DEFAULT, EPOCH_DELUGE, EPOCH_SCORCHED, EPOCH_GLACIAL
from rpg.chrono import MAX_ROLLING_DAYS
from rpg.items import create_item


class VirtualClock:
    """Mock clock returning fixed virtual delta-time in milliseconds."""
    def __init__(self, virtual_dt_seconds: float = 10.0) -> None:
        self.virtual_dt_seconds = virtual_dt_seconds

    def tick(self, fps: int = 0) -> int:
        return int(self.virtual_dt_seconds * 1000)


class TestIntegrationFullSimulation(unittest.TestCase):
    """
    Soak and integration test executing the complete Game loop across 30+ in-game days.
    """

    def setUp(self) -> None:
        pygame.init()
        self.screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
        self.game = Game(self.screen)
        self.game.start_new_game()

        # Option A: Virtual Clock Step Ticker (10.0 seconds virtual dt per frame)
        # 1 day (1440.0s) = 144 ticks. 30 days = 4,320 ticks.
        self.virtual_dt_seconds = 10.0
        self.game.clock = VirtualClock(self.virtual_dt_seconds)

        # Performance profiling accumulators
        self.timings: Dict[str, List[float]] = {}
        self._install_subsystem_profilers()

    def _install_subsystem_profilers(self) -> None:
        """Dynamically wraps subsystems to capture granular execution metrics."""
        targets = [
            ("game_update", self.game, "update"),
            ("living_world_orchestrator", self.game.living_world, "update"),
            ("world_scheduler_tick", self.game.living_world.scheduler, "update"),
            ("ai_director", self.game.living_world.director, "update"),
            ("npc_schedules_pathfinding", self.game.living_world.schedules, "update"),
            ("trade_caravans", self.game.living_world.caravans, "update"),
            ("faction_warfare", self.game.living_world.faction_war, "update"),
            ("mire_tide_engine", self.game.mire_manager, "update"),
            ("leyline_overcharge", self.game.leyline_manager, "update_overcharge"),
            ("weather_particles", self.game.weather, "update"),
            ("ambient_lighting", self.game.lighting, "update"),
            ("sprites_update_loop", self.game.visible_sprites, "update"),
            ("effects_visual_flash", self.game.effects_manager, "update"),
            ("dungeon_daily_invasion", getattr(self.game, "dungeon_architect", None), "trigger_daily_invasion")
        ]

        for key, obj, method_name in targets:
            if obj and hasattr(obj, method_name):
                self.timings[key] = []
                orig_method = getattr(obj, method_name)
                def make_wrapper(orig, k):
                    def wrapped(*args, **kwargs):
                        t0 = time.perf_counter()
                        res = orig(*args, **kwargs)
                        self.timings[k].append((time.perf_counter() - t0) * 1000.0)
                        return res
                    return wrapped
                setattr(obj, method_name, make_wrapper(orig_method, key))

        # Dynamically wrap all day_changed EventBus subscribers
        if hasattr(self.game, "event_bus") and "day_changed" in self.game.event_bus._listeners:
            wrapped_list = []
            for cb in self.game.event_bus._listeners["day_changed"]:
                owner = getattr(cb, "__self__", None)
                class_name = owner.__class__.__name__ if owner else getattr(cb, "__name__", "callback")
                tag = f"day_tick_{class_name.lower()}"
                self.timings[tag] = []
                def wrap_eb(orig, t_tag):
                    def wrapped(**kw):
                        t0 = time.perf_counter()
                        res = orig(**kw)
                        self.timings[t_tag].append((time.perf_counter() - t0) * 1000.0)
                        return res
                    return wrapped
                wrapped_list.append(wrap_eb(cb, tag))
            self.game.event_bus._listeners["day_changed"] = wrapped_list

    def tearDown(self) -> None:
        # Clean up temporary save slot 99 if created
        save_file = get_save_path(99)
        if os.path.exists(save_file):
            try:
                os.remove(save_file)
            except Exception:
                pass

    def _assert_invariants(self, current_day: int) -> None:
        """
        Enforces strict multi-pillar sanity invariants across world state, player,
        and all active expansion managers.
        """
        ws = self.game.world_state
        player = self.game.player

        # 1. World State Bounded Invariants
        self.assertGreaterEqual(ws.prosperity, 0.0, f"Day {current_day}: Prosperity underflow {ws.prosperity}")
        self.assertLessEqual(ws.prosperity, 100.0, f"Day {current_day}: Prosperity overflow {ws.prosperity}")
        self.assertGreaterEqual(ws.danger_level, 0.0, f"Day {current_day}: Danger underflow {ws.danger_level}")
        self.assertLessEqual(ws.danger_level, 100.0, f"Day {current_day}: Danger overflow {ws.danger_level}")
        self.assertGreaterEqual(ws.road_safety, 0.0, f"Day {current_day}: Road safety underflow {ws.road_safety}")
        self.assertLessEqual(ws.road_safety, 100.0, f"Day {current_day}: Road safety overflow {ws.road_safety}")
        self.assertGreaterEqual(ws.guard_strength, 0.0, f"Day {current_day}: Guard strength underflow {ws.guard_strength}")
        self.assertLessEqual(ws.guard_strength, 100.0, f"Day {current_day}: Guard strength overflow {ws.guard_strength}")
        self.assertGreaterEqual(ws.bandit_strength, 0.0, f"Day {current_day}: Bandit strength underflow {ws.bandit_strength}")
        self.assertLessEqual(ws.bandit_strength, 100.0, f"Day {current_day}: Bandit strength overflow {ws.bandit_strength}")
        self.assertGreaterEqual(ws.monster_density, 0.0, f"Day {current_day}: Monster density underflow {ws.monster_density}")
        self.assertLessEqual(ws.monster_density, 100.0, f"Day {current_day}: Monster density overflow {ws.monster_density}")

        # 2. Player & Inventory Invariants
        self.assertGreaterEqual(player.gold, 0, f"Day {current_day}: Player gold negative: {player.gold}")
        self.assertEqual(len(player.inventory.slots), player.inventory.size, f"Day {current_day}: Inventory slot count corrupted")
        
        seen_item_ids = set()
        for idx, item in enumerate(player.inventory.slots):
            if item is not None:
                self.assertGreaterEqual(getattr(item, "quantity", 1), 1, f"Day {current_day}: Item {item.name} in slot {idx} has invalid qty")
                item_obj_id = id(item)
                self.assertNotIn(item_obj_id, seen_item_ids, f"Day {current_day}: Duplicate item instance reference detected in inventory slot {idx}")
                seen_item_ids.add(item_obj_id)

        # 3. Pillar Subsystem Invariants
        # Pillar #2: Doomsday Conspiracy
        cm = self.game.conspiracy_manager
        self.assertGreaterEqual(cm.days_until_coup, 0, f"Day {current_day}: Coup days underflow: {cm.days_until_coup}")
        self.assertGreaterEqual(cm.syndicate_influence, 0.0, f"Day {current_day}: Syndicate influence underflow")
        self.assertLessEqual(cm.syndicate_influence, 100.0, f"Day {current_day}: Syndicate influence overflow")

        # Pillar #3: Frontier Outposts
        for cp_id, outpost in self.game.outpost_manager.outposts.items():
            self.assertGreaterEqual(outpost.unclaimed_toll_gold, 0, f"Day {current_day}: Outpost {cp_id} toll negative")

        # Pillar #5: Continental Monopoly
        self.assertGreaterEqual(self.game.monopoly_manager.vault_gold, 0, f"Day {current_day}: Vault gold negative")

        # Pillar #6: Ancestral Soul Pacts
        self.assertIn(
            self.game.pact_manager.state.active_pact_id,
            [None, PACT_VOID, PACT_TITAN, PACT_SOLAR],
            f"Day {current_day}: Invalid active pact id {self.game.pact_manager.state.active_pact_id}"
        )

        # Pillar #4: Cataclysm Epochs
        self.assertIn(
            self.game.epoch_manager.current_epoch,
            [EPOCH_DEFAULT, EPOCH_DELUGE, EPOCH_SCORCHED, EPOCH_GLACIAL],
            f"Day {current_day}: Invalid current epoch {self.game.epoch_manager.current_epoch}"
        )

        # Pillar #8: Chrono History Buffer
        self.assertLessEqual(
            len(self.game.chrono_manager.history),
            MAX_ROLLING_DAYS,
            f"Day {current_day}: Chrono history exceeded MAX_ROLLING_DAYS ({MAX_ROLLING_DAYS})"
        )

        # Pillar #7: Nemesis Vendetta Siege
        if self.game.nemesis_manager.active_siege is not None:
            self.assertGreaterEqual(
                self.game.nemesis_manager.active_siege.days_remaining,
                0,
                f"Day {current_day}: Active siege days remaining underflow"
            )

    def test_preliminary_short_boot_and_time_compression(self) -> None:
        """
        Sanity test running 2 in-game days to verify headless boot, virtual ticker,
        and continuous Game.update loop execution.
        """
        ticks_per_day = int(DAY_LENGTH_SECONDS / self.virtual_dt_seconds)  # 144
        initial_day = self.game.world_state.day

        for _ in range(ticks_per_day * 2):
            self.game.update()

        final_day = self.game.world_state.day
        self.assertGreaterEqual(final_day, initial_day + 2)
        self._assert_invariants(final_day)

    def test_full_30_day_soak_simulation_with_all_pillars(self) -> None:
        """
        Main soak test executing 30 consecutive in-game days with all 8 pillars actively triggered.
        Profiles manager execution time and validates save/load integrity at conclusion.
        """
        ticks_per_day = int(DAY_LENGTH_SECONDS / self.virtual_dt_seconds)  # 144 ticks / day
        total_days_target = 30
        last_evaluated_day = self.game.world_state.day

        # Milestone tracking flags
        events_triggered = {
            "companion_recruited": False,
            "expedition_dispatched": False,
            "pact_bound": False,
            "outpost_built": False,
            "siege_triggered": False,
            "siege_resolved": False,
            "epoch_shifted": False,
            "suspect_defeated": False,
            "deeds_purchased": False,
            "vault_deposited": False,
            "chrono_rewind": False
        }

        active_siege_id = None

        print(f"\n[Soak Test] Starting 30-Day Full Living World Simulation ({ticks_per_day * total_days_target} iterations)...")

        for current_tick in range(ticks_per_day * total_days_target):
            self.game.update()
            cur_day = self.game.world_state.day

            # Execute scheduled pillar actions upon reaching specific in-game days
            # Day 2: Recruit Companion & Dispatch Expedition
            if cur_day >= 2 and not events_triggered["companion_recruited"]:
                rec_ok = self.game.companion_manager.recruit_companion("faye")
                self.assertTrue(rec_ok, "Failed to recruit companion Ranger Faye")
                self.assertTrue(self.game.companion_manager.companions["faye"].is_recruited)
                events_triggered["companion_recruited"] = True

                # Dispatch on 2-day forest expedition
                disp_ok = self.game.companion_manager.dispatch_expedition("faye", "forest", 2)
                self.assertTrue(disp_ok, "Failed to dispatch Ranger Faye on forest expedition")
                events_triggered["expedition_dispatched"] = True

            # Day 5: Bind Ancestral Soul Pact (Void Pact)
            if cur_day >= 5 and not events_triggered["pact_bound"]:
                self.game.player.level = max(3, self.game.player.level)
                self.game.player.gold += 200
                relic_item = create_item("ancient_relic", 1) or create_item("Ancient Relic", 1)
                if relic_item:
                    self.game.player.inventory.add_item(relic_item)

                bind_ok, reason = self.game.pact_manager.bind_pact(PACT_VOID, self.game.player, current_day=cur_day)
                self.assertTrue(bind_ok, f"Failed to bind Void Pact on Day {cur_day}: {reason}")
                self.assertEqual(self.game.pact_manager.state.active_pact_id, PACT_VOID)
                events_triggered["pact_bound"] = True

            # Day 8: Construct Frontier Outpost at forest_crossroads
            if cur_day >= 8 and not events_triggered["outpost_built"]:
                self.game.player.gold += 300
                fw = self.game.living_world.faction_war
                if "forest_crossroads" in fw.control_points:
                    fw.control_points["forest_crossroads"].stability = 100.0
                    fw.control_points["forest_crossroads"].contested = False

                built_ok, reason = self.game.outpost_manager.build_outpost("forest_crossroads", self.game.player, fw)
                self.assertTrue(built_ok, f"Failed to build outpost on Day {cur_day}: {reason}")
                self.assertTrue(self.game.outpost_manager.has_outpost("forest_crossroads"))
                events_triggered["outpost_built"] = True

            # Day 12: Trigger Nemesis Vendetta Siege
            if cur_day >= 12 and not events_triggered["siege_triggered"]:
                captain = self.game.nemesis_manager.create_nemesis(level=4, map_name="forest", starting_traits=["Bloodthirsty"])
                self.assertIsNotNone(captain, "Failed to spawn nemesis captain for siege")
                siege = self.game.nemesis_manager.trigger_vendetta_siege(captain.captain_id, "forest", current_day=cur_day)
                self.assertIsNotNone(siege, "Failed to trigger nemesis vendetta siege")
                self.assertIsNotNone(self.game.nemesis_manager.active_siege)
                active_siege_id = siege.siege_id
                events_triggered["siege_triggered"] = True

            # Day 14: Resolve Nemesis Vendetta Siege (Victory defense before 3-day timeout)
            if cur_day >= 14 and not events_triggered["siege_resolved"] and active_siege_id:
                res_ok = self.game.nemesis_manager.resolve_vendetta_siege(
                    active_siege_id,
                    outcome="victory",
                    player=self.game.player,
                    current_day=cur_day
                )
                self.assertTrue(res_ok, "Failed to resolve nemesis vendetta siege")
                self.assertIsNone(self.game.nemesis_manager.active_siege)
                events_triggered["siege_resolved"] = True

            # Day 16: Trigger Cataclysm Epoch Shift (The Deluge Epoch)
            if cur_day >= 16 and not events_triggered["epoch_shifted"]:
                shift_ok = self.game.epoch_manager.set_epoch(EPOCH_DELUGE)
                self.assertTrue(shift_ok, "Failed to set epoch to Deluge")
                self.assertEqual(self.game.epoch_manager.current_epoch, EPOCH_DELUGE)
                events_triggered["epoch_shifted"] = True

            # Day 20: Investigate & Neutralize Conspiracy Suspect Bran
            if cur_day >= 20 and not events_triggered["suspect_defeated"]:
                cm = self.game.conspiracy_manager
                self.assertIn("bran", cm.suspects)
                neut_ok, _ = cm.neutralize_suspect("bran", self.game.player)
                self.assertTrue(neut_ok, "Failed to neutralize suspect Bran")
                self.assertTrue(cm.suspects["bran"].is_defeated)
                events_triggered["suspect_defeated"] = True

            # Day 24: Continental Monopoly Deeds, HQ, and Vault Banking
            if cur_day >= 24 and not events_triggered["deeds_purchased"]:
                self.game.player.gold += 1000
                d1_ok, _ = self.game.monopoly_manager.purchase_deed("mining_concession", self.game.player)
                d2_ok, _ = self.game.monopoly_manager.purchase_deed("herbal_rights", self.game.player)
                self.assertTrue(d1_ok, "Failed to purchase mining concession deed")
                self.assertTrue(d2_ok, "Failed to purchase herbal rights deed")
                events_triggered["deeds_purchased"] = True

                hq_ok, hq_msg = self.game.monopoly_manager.build_syndicate_hq(self.game.player)
                self.assertTrue(hq_ok, f"Failed to build Syndicate HQ: {hq_msg}")

                dep_ok, dep_msg = self.game.monopoly_manager.deposit_vault(150, self.game.player)
                self.assertTrue(dep_ok, f"Failed to deposit gold in vault: {dep_msg}")
                self.assertGreaterEqual(self.game.monopoly_manager.vault_gold, 150)
                events_triggered["vault_deposited"] = True

            # Day 27: Chrono Spacetime Rewind
            if cur_day >= 27 and not events_triggered["chrono_rewind"]:
                # Ensure Chrono-Weaver Hourglass is in inventory
                hourglass = create_item("chrono_weaver_hourglass", 1) or create_item("Chrono-Weaver Hourglass", 1)
                if hourglass:
                    self.game.player.inventory.add_item(hourglass)

                # Record current snapshot before rewind
                self.game.chrono_manager.record_snapshot(self.game)

                # Pre-check can_rewind
                can_r, reason = self.game.chrono_manager.can_rewind(self.game.player, days_to_rewind=2)
                self.assertTrue(can_r, f"Chrono pre-check failed: {reason}")

                # Execute atomic rewind
                rewind_success, rewind_msg, snap = self.game.chrono_manager.execute_temporal_rewind(
                    self.game,
                    days_to_rewind=2
                )
                self.assertTrue(rewind_success, f"Temporal rewind failed: {rewind_msg}")
                self.assertIsNotNone(snap)
                self.assertGreater(self.game.chrono_manager.total_rewinds_performed, 0)
                events_triggered["chrono_rewind"] = True

            # Check invariants at every day transition
            if cur_day != last_evaluated_day:
                self._assert_invariants(cur_day)
                last_evaluated_day = cur_day

        # Assert all 8 pillar events fired
        for event_name, triggered in events_triggered.items():
            self.assertTrue(triggered, f"Pillar event '{event_name}' was not triggered during simulation!")

        final_day = self.game.world_state.day
        # The deliberate Chrono rewind at Day 27 rolls the calendar back 2 days
        min_expected_day = total_days_target - (2 if events_triggered["chrono_rewind"] else 0)
        self.assertGreaterEqual(final_day, min_expected_day, f"Simulation reached day {final_day} (expected >= {min_expected_day})")

        # Invariants check on completion
        self._assert_invariants(final_day)

        # -------------------------------------------------------------
        # Save / Load Persistence Integrity Roundtrip (Schema v7, Slot 99)
        # -------------------------------------------------------------
        pre_save_gold = self.game.player.gold
        pre_save_level = self.game.player.level
        pre_save_pact = self.game.pact_manager.state.active_pact_id
        pre_save_vault = self.game.monopoly_manager.vault_gold
        pre_save_epoch = self.game.epoch_manager.current_epoch
        pre_save_outpost = self.game.outpost_manager.has_outpost("forest_crossroads")

        # Save to slot 99
        save_success = SaveSystem.save_game(
            self.game.player,
            self.game.quest_manager,
            self.game.world_manager,
            slot=99,
            slot_name="SoakHero"
        )
        self.assertTrue(save_success, "SaveSystem.save_game returned False on Day 30")

        # Boot fresh instance and load
        new_game = Game(self.screen)
        load_success = SaveSystem.load_game(
            new_game.player,
            new_game.quest_manager,
            new_game.world_manager,
            slot=99
        )
        self.assertTrue(load_success, "SaveSystem.load_game returned False on deserializing slot 99")

        # Assert zero state loss or data corruption
        self.assertEqual(new_game.player.level, pre_save_level)
        self.assertEqual(new_game.player.gold, pre_save_gold)
        self.assertEqual(new_game.pact_manager.state.active_pact_id, pre_save_pact)
        self.assertEqual(new_game.monopoly_manager.vault_gold, pre_save_vault)
        self.assertEqual(new_game.epoch_manager.current_epoch, pre_save_epoch)
        self.assertEqual(new_game.outpost_manager.has_outpost("forest_crossroads"), pre_save_outpost)

        # -------------------------------------------------------------
        # Performance Profiling Report Output
        # -------------------------------------------------------------
        total_frames = len(self.timings.get("game_update", []))
        total_time_ms = sum(self.timings.get("game_update", []))
        avg_frame_ms = total_time_ms / max(1, total_frames)
        max_frame_ms = max(self.timings.get("game_update", [0.0])) if self.timings.get("game_update") else 0.0

        print("\n" + "=" * 80)
        print("          SOAK TEST PERFORMANCE PROFILING BENCHMARK (30 DAYS)          ")
        print("=" * 80)
        print(f"Total Simulation Frames : {total_frames:,} frames")
        print(f"Total Wall-Clock Time   : {total_time_ms / 1000.0:.3f} seconds")
        print(f"Average Game.update()   : {avg_frame_ms:.4f} ms / frame")
        print(f"Maximum Peak Frame      : {max_frame_ms:.4f} ms / frame")
        print(f"Effective FPS Rate      : {total_frames / (total_time_ms / 1000.0):.1f} updates/sec")
        print("-" * 80)
        print(f"{'Subsystem / Manager':<30} | {'Calls':<8} | {'Total (ms)':<12} | {'Avg (ms/call)':<14} | {'% Frame'}")
        print("-" * 80)

        # Sort subsystems by total accumulated execution time
        subsystem_stats = []
        for name, t_list in self.timings.items():
            if name == "game_update":
                continue
            calls = len(t_list)
            tot_ms = sum(t_list)
            avg_ms = tot_ms / max(1, calls)
            pct = (tot_ms / max(0.001, total_time_ms)) * 100.0
            subsystem_stats.append((name, calls, tot_ms, avg_ms, pct))

        subsystem_stats.sort(key=lambda x: x[2], reverse=True)
        for name, calls, tot_ms, avg_ms, pct in subsystem_stats:
            print(f"{name:<30} | {calls:<8} | {tot_ms:<12.3f} | {avg_ms:<14.5f} | {pct:>6.2f}%")
        print("=" * 80)

    def test_every_map_loads_updates_and_draws(self) -> None:
        """Regression: all maps (including Sunken Mire) must survive a full update/draw frame."""
        for map_name in [
            MAP_VILLAGE, MAP_FOREST, MAP_RUINS, MAP_CAVE, MAP_LAKE,
            MAP_MOUNTAIN, MAP_DUNGEON, MAP_SECRET, MAP_SUNKEN_MIRE,
            MAP_SUBMERGED_TEMPLE, MAP_CRYPT
        ]:
            with self.subTest(map_name=map_name):
                self.game.game_state = STATE_PLAYING
                self.game.world_manager.load_map(map_name, self.game.player, portal_spawn=False)
                self.game.update()
                self.game.draw()

    def test_recall_hud_renders_while_channeling(self) -> None:
        """Regression: pressing [T] must not crash the HUD draw path."""
        self.game.player.start_recall()
        self.assertTrue(self.game.player.is_channeling_recall)
        try:
            self.game.draw()
        finally:
            self.game.player.is_channeling_recall = False
            self.game.player.recall_channel_timer = 0.0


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


if __name__ == "__main__":
    unittest.main()
