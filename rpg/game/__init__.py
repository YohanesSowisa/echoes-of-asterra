"""
Echoes of Asterra - Core Game Coordination Engine
Coordinates the game loop, state machine and update/draw pipeline.
"""
import pygame
from typing import List, Any
from rpg.constants import (
    STATE_MENU, STATE_PLAYING, STATE_PAUSED, STATE_GAME_OVER, STATE_VICTORY, STATE_DIALOGUE, STATE_SHOP, STATE_TUTORIAL, MAP_VILLAGE, MAP_CRYPT, COLOR_BLACK
)
from rpg.settings import SCREEN_WIDTH, SCREEN_HEIGHT, TARGET_FPS, TILE_SIZE, GRID_WIDTH, GRID_HEIGHT
from rpg.sound import SoundManager
from rpg.input import InputHandler
from rpg.ui import UIManager
from rpg.camera import Camera
from rpg.particles import ParticleSystem
from rpg.weather import WeatherSystem
from rpg.lighting import LightingSystem
from rpg.effects import EffectsManager
from rpg.quests import QuestManager
from rpg.dialogue import DialogueManager
from rpg.world import WorldManager
from rpg.sprite import YSortedGroup
from rpg.player import Player
from rpg.minimap import Minimap
from rpg.events import EventBus
from rpg.factions import FactionManager
from rpg.npc_memory import NPCMemoryManager
from rpg.living_world import LivingWorldManager
from rpg.debug_overlay import DebugOverlay


from rpg.game.input import GameInputMixin
from rpg.game.state import GameStateMixin

class Game(GameInputMixin, GameStateMixin):
    """Main engine orchestrator connecting graphics, audio, inputs, and states."""

    def __init__(self, screen: pygame.Surface) -> None:
        self.screen = screen
        self.clock = pygame.time.Clock()
        self.dt = 0.0
        self.is_fullscreen = False
        self.target_fps = TARGET_FPS

        # Ensure entity assets are initialized asynchronously before booting the engine
        from rpg.animation import entity_assets
        if not entity_assets:
            raise RuntimeError("Assets not initialized! You must 'await init_assets()' before instantiating Game().")

        # State machine
        self.game_state = STATE_MENU

        # Initialize Core Subsystems
        self.event_bus = EventBus()
        from rpg.config import game_config
        from rpg.services import ServiceContainer
        self.services = ServiceContainer(game_config, self.event_bus)

        self.living_world = LivingWorldManager(self.event_bus)
        self.living_world.game_reference = self
        self.living_world.economy.game_reference = self
        self.debug_overlay = DebugOverlay()


        # Accessor aliases for backward compatibility
        self.world_state = self.living_world.world_state
        self.ecology = self.living_world.ecology

        self.factions = FactionManager()
        self.factions.register_event_listeners(self.event_bus)
        self.living_world.faction_war.faction_manager = self.factions
        self.living_world.faction_war.game_reference = self
        self.living_world.caravans.game_reference = self
        self.caravans = self.living_world.caravans
        self.caravan_manager = self.caravans

        self.npc_memory = NPCMemoryManager()
        self.npc_memory.register_event_listeners(self.event_bus)

        from rpg.memory import MemoryManager
        self.memory_manager = MemoryManager(self.event_bus)

        from rpg.social import ReputationManager
        self.reputation_manager = ReputationManager(self.event_bus, self.memory_manager)

        from rpg.notification import NotificationManager
        self.notification_manager = NotificationManager()
        self.sound_manager = SoundManager()
        self.input_handler = InputHandler()
        self.ui_manager = UIManager()
        self.ui_manager.notification_manager = self.notification_manager
        self.ui_manager.notifications = self.notification_manager
        self.particles = ParticleSystem()

        self.weather = WeatherSystem()
        self.weather.sound_manager = self.sound_manager
        self.lighting = LightingSystem()
        from rpg.bestiary import BestiaryManager

        self.effects_manager = EffectsManager()
        self.quest_manager = QuestManager()
        self.quest_manager.event_bus = self.event_bus
        self.dialogue_manager = DialogueManager()

        from rpg.bounty import BountyManager
        self.bounty_manager = BountyManager()

        self.dialogue_manager.game = self
        self.world_manager = WorldManager()
        self.bestiary_manager = BestiaryManager(self.event_bus)
        self.nemesis_manager = self.living_world.nemesis
        self.nemesis_manager.game_reference = self
        self.companion_manager = self.living_world.companions
        self.companion_manager.game_reference = self
        self.festival_manager = self.living_world.festival
        self.festival_manager.game_reference = self
        from rpg.pacts import PactManager
        self.pact_manager = PactManager(self.event_bus)
        self.pact_manager.game_reference = self
        from rpg.sunken_mire import MireManager
        from rpg.leylines import LeylineManager
        self.mire_manager = MireManager(self.event_bus)
        self.mire_manager.game_reference = self
        self.leyline_manager = LeylineManager(self.event_bus)
        from rpg.conspiracy import ConspiracyManager
        self.conspiracy_manager = ConspiracyManager(self.event_bus)
        self.conspiracy_manager.game_reference = self
        from rpg.outpost import OutpostManager
        self.outpost_manager = OutpostManager(self.event_bus)
        self.outpost_manager.game_reference = self
        from rpg.epochs import EpochManager
        self.epoch_manager = EpochManager(self.event_bus)
        self.epoch_manager.game_reference = self
        from rpg.monopoly import MonopolyManager
        self.monopoly_manager = MonopolyManager(self.event_bus)
        from rpg.dungeon_architect import DungeonArchitectManager
        self.dungeon_architect = DungeonArchitectManager(self.event_bus)
        from rpg.chrono import ChronoManager
        self.chrono_manager = ChronoManager(self.event_bus)
        self.chrono_manager.game_reference = self
        from rpg.discovery import DiscoveryManager
        self.discovery_manager = DiscoveryManager(self.event_bus, game_reference=self)
        self.outpost_sprites = pygame.sprite.Group()
        self.leyline_sprites = pygame.sprite.Group()
        self.mire_herb_sprites = pygame.sprite.Group()
        self.spore_nest_sprites = pygame.sprite.Group()
        self.companion_sprite = None

        # Sprite groups
        self.visible_sprites = YSortedGroup()
        self.projectiles = pygame.sprite.Group()
        self.dropped_items = pygame.sprite.Group()
        self.chests = pygame.sprite.Group()
        self.npcs = pygame.sprite.Group()
        self.waypoint_obelisks = pygame.sprite.Group()
        self.ui_sprites = YSortedGroup()  # Renders floating combat texts
        self.enemies = []
        self._enemies_list = self.enemies
        self.enemies_in_combat = False
        self.fast_travel_destinations: List[str] = []
        self.fast_travel_index = 0


        # Initialize Player (Spawned at center of Village)
        self.player = Player((SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2), [self.visible_sprites], self.sound_manager, self.particles)
        self.player.game = self

        # Minimap & Camera
        self.minimap = Minimap()
        self.camera = Camera(GRID_WIDTH * TILE_SIZE, GRID_HEIGHT * TILE_SIZE)
        self.minimap_enabled = True

        # Mythos Inheritance Engine (Warisan Mitos & Legacy)
        from rpg.mythos import MythosManager
        from rpg.mythos_reader import MythosReader
        from rpg.telemetry import EventTelemetry
        from rpg.achievements import AchievementManager
        self.mythos_manager = MythosManager()
        self.mythos_manager.register_event_listeners(self.event_bus)
        self.mythos_reader = MythosReader(self)
        self.mythos_reader.apply_historical_world_buffs()
        if hasattr(self, "dialogue_manager"):
            self.mythos_reader.inject_legend_into_dialogue_manager(self.dialogue_manager)
        if hasattr(self, "epoch_manager"):
            self.epoch_manager.determine_starting_epoch_from_mythos(self.mythos_manager)

        self.telemetry = EventTelemetry()
        self.telemetry.register_event_bus(self.event_bus)
        self.achievement_manager = AchievementManager(self.event_bus)
        self.difficulty_profile = "normal"
        self.dialogue_speed = "normal"
        self.tutorial_flags = set()

        # Restore persisted user settings (audio, FPS, difficulty, dialogue speed, HUD)
        from rpg.settings_store import load_settings
        user_settings = load_settings()
        self.sound_manager.set_music_volume(user_settings["music_volume"])
        self.sound_manager.set_sfx_volume(user_settings["sfx_volume"])
        self.target_fps = user_settings["target_fps"]
        self.dialogue_speed = user_settings["dialogue_speed"]
        self.dialogue_manager.set_type_speed(self.dialogue_speed)
        self.difficulty_profile = user_settings["difficulty_profile"]
        self.ui_manager.hud_mode = user_settings["hud_mode"]

        from rpg.style_scoring import StyleScoring
        self.style_scoring = StyleScoring()

        # Subscribe onboarding tips and living world feedback to EventBus
        self.event_bus.subscribe("first_inventory_open", self._show_inventory_tip)
        self.event_bus.subscribe("first_combat", self._show_combat_tip)
        self.event_bus.subscribe("first_levelup", self._show_levelup_tip)
        self.event_bus.subscribe("first_quest_accepted", self._show_quest_tip)
        self.event_bus.subscribe("town_invested", self._on_town_invested)
        self.event_bus.subscribe("boss_defeated", self._on_boss_defeated)

        # Load initial village map for menu background and start Main Menu BGM
        self.world_manager.load_map(MAP_VILLAGE, self.player, portal_spawn=False)
        self.sound_manager.play_music("menu_music")

        from rpg.notification import NotificationPriority
        self.notification_manager.push_toast(
            f"Difficulty Mode: {self.difficulty_profile.upper()} (Adjust in Settings [ESC])",
            priority=NotificationPriority.HIGH
        )

    def update(self) -> None:
        """Ticks recovery pools, triggers camera positioning, and checks portal collisions."""
        self.services.profiling.start_sample("update")
        # Limit frame rate
        self.dt = self.clock.tick(self.target_fps) / 1000.0

        # Process inputs
        self.process_events()

        # Play main menu music when in main menu or tutorial opened from title menu
        if self.game_state == STATE_MENU or (self.game_state == STATE_TUTORIAL and not getattr(self, "_from_pause_menu", False)):
            self.sound_manager.play_music("menu_music")

        # Skip updates if in menu, paused, or victory splash
        if self.game_state in [STATE_MENU, STATE_PAUSED, STATE_GAME_OVER, STATE_VICTORY]:
            self.services.profiling.end_sample("update")
            return

        # Track active combat for sprint stamina and fast-travel safety checks
        self.enemies_in_combat = any(
            getattr(enemy, "hp", 0) > 0 and getattr(enemy, "state", "") in ("chase", "attack")
            for enemy in self.enemies
        )



        # Visual Flash overlays updates
        self.effects_manager.update(self.dt)

        # Hit-Stop freeze frames (suspends movement updating)
        if self.effects_manager.hit_stop_timer > 0:
            self.services.profiling.end_sample("update")
            return

        # Update NPCs, Waypoints, Pact Altars, and Mire Herbs range indicators
        for npc in self.npcs:
            npc.check_interaction_range(self.player.pos)
        for obelisk in self.waypoint_obelisks:
            obelisk.check_interaction_range(self.player.pos)
        for altar in getattr(self, "pact_altars", []):
            altar.check_interaction_range(self.player.pos)
        for herb in getattr(self, "mire_herb_sprites", []):
            herb.check_interaction_range(self.player.pos)
        for nest in getattr(self, "spore_nest_sprites", []):
            nest.check_interaction_range(self.player.pos)

        # Update Mire and Leyline Managers
        if hasattr(self, "mire_manager") and self.mire_manager:
            time_of_day = getattr(self.world_state, "time_of_day", 12.0) if hasattr(self, "world_state") else 12.0
            self.mire_manager.update(self.dt, time_of_day)
        if hasattr(self, "leyline_manager") and self.leyline_manager:
            # 1 in-game hour per 20 seconds (dt_hours = dt / 20.0)
            dt_hours = self.dt / 20.0
            self.leyline_manager.update_overcharge(dt_hours)

        # 1. Update Game dialogue
        if self.game_state == STATE_DIALOGUE:
            self.dialogue_manager.update(self.dt)
            # Freeze player movements during conversation
            self.player.velocity.x = 0
            self.player.velocity.y = 0
            self.player.animate(self.dt)
            self.services.profiling.end_sample("update")
            return

        # 2. Update player casting
        self.player.handle_skill_casts(self.input_handler)

        # 3. Update all level sprites
        self.visible_sprites.update(self.dt)
        self.projectiles.update(self.dt)
        self.ui_sprites.update(self.dt)

        # 3b. Check quest completions and grant rewards
        completed_quests = self.quest_manager.check_completable_quests(self.player)
        for cq in completed_quests:
            from rpg.celebration import CelebrationTier
            self.ui_manager.celebration.trigger_celebration(
                CelebrationTier.MEDIUM,
                f"QUEST COMPLETED: {cq.title.upper()}!",
                "Earned Gold, XP, and NPC Trust!",
                event_bus=self.event_bus
            )
            self.event_bus.emit("quest_completed", quest_id=cq.id)
            if cq.id == "main_quest":
                self.game_state = STATE_VICTORY

        # 3c. Update central Living World simulation orchestrator
        self.living_world.update(self.dt, self.player, self.world_manager, self.visible_sprites)

        # 4. Update weather particles
        self.weather.update(self.particles, self.camera.get_offset(), self.dt, self.world_state)
        self.particles.update(self.dt)

        # 5. Update ambient cycle
        self.lighting.update(self.dt, self.world_state)

        # 6. Check Portal level transitions with Centralized ProgressionManager
        player_hb = self.player.hitbox
        for portal in self.world_manager.current_map_data.get("portals", []):
            if player_hb.colliderect(portal["rect"]):
                target = portal["target_map"]
                spawn_coords = portal["target_spawn"]

                # Evaluate regional access via ProgressionManager (Rule 1)
                prog_mgr = self.living_world.progression
                can_access, clue, reg_state = prog_mgr.can_access_region(target, self)

                if not can_access:
                    # Push back player slightly to prevent stuck collision loop
                    push_dir = pygame.math.Vector2(self.player.pos - portal["rect"].center)
                    if push_dir.length_squared() > 0:
                        push_dir = push_dir.normalize()
                        self.player.pos += push_dir * 22.0
                        self.player.hitbox.center = (int(self.player.pos.x), int(self.player.pos.y))
                        self.player.rect.center = self.player.hitbox.center

                    target_prof = prog_mgr.regions.get(target)
                    reg_name = target_prof.name if target_prof else target.upper()

                    # Trigger Screen-Centered Banner Notification (100% visible on any screen location)
                    self.ui_manager.show_banner(
                        title=f"REGION LOCKED: {reg_name.upper()}",
                        subtitle=clue,
                        color=(240, 140, 30),
                        duration=4.5
                    )
                    self.sound_manager.play_sound("click")
                    break

                # If state was AVAILABLE, unlock region & trigger living celebration!
                if reg_state.value == "available":
                    prog_mgr.unlock_region(target, self, self.event_bus)
                    target_prof = prog_mgr.regions.get(target)
                    reg_name = target_prof.name if target_prof else target.upper()

                    from rpg.celebration import CelebrationTier
                    self.ui_manager.celebration.trigger_celebration(
                        CelebrationTier.LARGE,
                        f"REGION UNLOCKED: {reg_name.upper()}!",
                        f"The path to {reg_name} is now open and accessible.",
                        event_bus=self.event_bus
                    )

                # Fade transition flash
                self.effects_manager.trigger_flash((255, 255, 255), 300)
                self.sound_manager.play_sound("magic")

                # Descending deeper into the endless crypt
                if target == MAP_CRYPT and self.world_manager.current_map_name == MAP_CRYPT:
                    self.world_manager.dungeon_depth += 1

                # Load Map
                self.world_manager.load_map(target, self.player, portal_spawn=True, portal_coord=spawn_coords)
                self.services.reset_services()
                if hasattr(self, "discovery_manager") and self.discovery_manager:
                    self.discovery_manager.evaluate_leads(self)
                break


        # 7. Check Boss Defeat condition to sync registry
        for enemy in self.enemies:
            if enemy.name == "Shadow Overlord" and enemy.hp <= 0:
                self.world_manager.boss_defeated = True

        # 8. Focus camera tracking on player
        self.camera.update(self.player.pos, self.dt)
        self.services.profiling.end_sample("update")

    def draw(self) -> None:
        """Draws background tiles, sorted sprites, dynamic lights and interfaces overlays."""
        self.services.profiling.start_sample("draw")
        # 1. Clear display
        self.screen.fill(COLOR_BLACK)


        # Draw game world when playing, paused, dialogue, shop, menu or tutorial
        if self.game_state in [STATE_PLAYING, STATE_PAUSED, STATE_DIALOGUE, STATE_SHOP, STATE_MENU, STATE_TUTORIAL]:
            from rpg.animation import tile_assets
            grid = self.world_manager.current_map_grid

            if grid and len(grid) > 0:
                map_h = len(grid)
                map_w = len(grid[0]) if map_h > 0 else 0

                if self.game_state in [STATE_MENU, STATE_TUTORIAL]:
                    # Slowly pan camera horizontally for cinematic menu background
                    menu_time = pygame.time.get_ticks() / 80.0
                    pan_max = max(1, map_w * TILE_SIZE - SCREEN_WIDTH)
                    camera_offset = pygame.math.Vector2(menu_time % pan_max, 160)
                else:
                    camera_offset = self.camera.get_offset()

                # Draw only tiles visible in view boundary (Camera Culling Optimization)
                start_col = max(0, int(camera_offset.x // TILE_SIZE))
                end_col = min(map_w - 1, int((camera_offset.x + SCREEN_WIDTH) // TILE_SIZE))
                start_row = max(0, int(camera_offset.y // TILE_SIZE))
                end_row = min(map_h - 1, int((camera_offset.y + SCREEN_HEIGHT) // TILE_SIZE))

                for r in range(start_row, min(end_row + 1, map_h)):
                    for c in range(start_col, min(end_col + 1, map_w)):
                        tile_type = grid[r][c]
                        # Map tree trunks to grass underneath, since tree is a separate layered sprite
                        if tile_type in ["tree", "chest_closed", "chest_open"]:
                            tile_surf = tile_assets.get("grass")
                        else:
                            tile_surf = tile_assets.get(tile_type, tile_assets["grass"])

                        sx = int(c * TILE_SIZE - camera_offset.x)
                        sy = int(r * TILE_SIZE - camera_offset.y)
                        self.screen.blit(tile_surf, (sx, sy))

            # 2. Draw YSorted Sprites (Player, enemies, chests, NPCs, projectiles)
            self.visible_sprites.draw_sorted(self.screen, camera_offset)

            # Render NPCs indicators above heads
            for sprite in self.visible_sprites.sprites():
                if hasattr(sprite, "draw_indicator"):
                    sprite.draw_indicator(self.screen, camera_offset)

            # 3. Draw particles
            self.particles.draw(self.screen, camera_offset)

            # 4. Draw night light mask overlays
            self.lighting.draw_lighting(self.screen, camera_offset, self)

            # 5. Draw weather overlay (sky tints, raindrops, ripples, snowflakes, leaves, fog)
            self.weather.draw_weather_overlay(self.screen, camera_offset)

            # 6. Draw floating combat damage indicators
            self.ui_sprites.draw_sorted(self.screen, camera_offset)

            # Draw cinematic dark menu overlay for main menu & tutorial screens
            if self.game_state in [STATE_MENU, STATE_TUTORIAL]:
                menu_overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
                menu_overlay.fill((12, 14, 24, 185))  # Smooth deep dark translucent tint
                self.screen.blit(menu_overlay, (0, 0))

        # 7. UI Overlay Panel layer
        self.ui_manager.draw(self.screen, self)

        # 8. Render damage flashes on top of UI
        self.effects_manager.draw_flash(self.screen)

        # 9. Render Developer Debug Overlay (F9, F10, F11)
        self.debug_overlay.draw(self.screen, self)

        self.services.profiling.end_sample("draw")
        # Flip display buffer
        pygame.display.flip()

    @property
    def enemies(self) -> List[Any]:
        """Provides references to active list of map enemies."""
        return self._enemies_list

    @enemies.setter
    def enemies(self, val: List[Any]) -> None:
        self._enemies_list = val

    @property
    def day(self) -> int:
        """Single source of truth for in-game day."""
        return getattr(self.world_state, "day", 1)

    @day.setter
    def day(self, val: int) -> None:
        if hasattr(self, "world_state") and self.world_state:
            self.world_state.day = val
        if hasattr(self, "living_world") and hasattr(self.living_world, "scheduler") and self.living_world.scheduler:
            self.living_world.scheduler.day = val

    @property
    def time_of_day(self) -> float:
        """Returns in-game hour (0.0 to 24.0)."""
        if hasattr(self, "living_world") and hasattr(self.living_world, "scheduler") and self.living_world.scheduler:
            return self.living_world.scheduler.time_of_day
        return getattr(self.world_state, "time_of_day", 8.0)

    @time_of_day.setter
    def time_of_day(self, val: float) -> None:
        from rpg.settings import DAY_LENGTH_SECONDS
        if hasattr(self, "living_world") and hasattr(self.living_world, "scheduler") and self.living_world.scheduler:
            self.living_world.scheduler.time_accumulator = (val / 24.0) * DAY_LENGTH_SECONDS
        if hasattr(self, "world_state") and self.world_state:
            self.world_state.time_accumulator = (val / 24.0) * DAY_LENGTH_SECONDS

    def trigger_hit_stop(self, duration: float) -> None:
        """Trigger update freezes (e.g. from hit stops)."""
        self.effects_manager.trigger_hit_stop(duration * 1000.0)
