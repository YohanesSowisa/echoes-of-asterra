"""
Echoes of Asterra - Save System
JSON-based serialization and deserialization of the game state.
"""
import os
import json
import logging
from typing import Any, Dict, List, Optional

from rpg.items import create_item

logger = logging.getLogger("SaveSystem")

from rpg.paths import get_save_file_path

SAVE_SCHEMA_VERSION = 10


def get_save_path(slot: int) -> str:
    return get_save_file_path(f"savegame_{slot}.json")


def _serialize_item(item: Any) -> Optional[Dict[str, Any]]:
    """Serializes an Item instance into a JSON-safe dictionary."""
    if not item:
        return None
    return {
        "name": item.name,
        "qty": item.quantity,
        "rarity": item.rarity,
        "stats": item.stats,
        "sockets": getattr(item, "sockets", 0),
        "socketed_runes": getattr(item, "socketed_runes", []),
        "affixes": getattr(item, "affixes", []),
    }


def _deserialize_item(info: Optional[Dict[str, Any]]) -> Any:
    """Rebuilds an Item instance from a serialized dictionary."""
    if not info:
        return None
    item_obj = create_item(info["name"], info.get("qty", 1), roll_equipment_affixes=False)
    if item_obj:
        if "rarity" in info:
            item_obj.rarity = info["rarity"]
        if "stats" in info:
            item_obj.stats = info["stats"]
        if "sockets" in info:
            item_obj.sockets = info["sockets"]
        if "socketed_runes" in info:
            item_obj.socketed_runes = info["socketed_runes"]
        if "affixes" in info:
            item_obj.affixes = info["affixes"]
    return item_obj


def migrate_save(data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Upgrades older save game payloads to the latest schema version.
    Ensures missing fields, legacy item representations, and manager dictionaries
    are safely normalized without crashing or losing data.
    """
    if not isinstance(data, dict):
        logger.warning("migrate_save received non-dict payload: %s", type(data))
        data = {}

    version = data.get("save_schema_version", 1)

    if version < 2:
        logger.info("Migrating save file from schema version %s to %s", version, SAVE_SCHEMA_VERSION)

        # 1. Normalize Player Data
        if "player" not in data or not isinstance(data["player"], dict):
            data["player"] = {}

        p = data["player"]
        p.setdefault("slot_name", "Hero")
        p.setdefault("save_date", "N/A")
        p.setdefault("level", 1)
        p.setdefault("xp", 0)
        p.setdefault("gold", 0)
        p.setdefault("base_max_hp", 100)
        p.setdefault("base_max_mana", 50)
        p.setdefault("base_atk", 10)
        p.setdefault("base_def", 5)
        p.setdefault("base_magic", 10)
        p.setdefault("base_speed", 4.0)
        p.setdefault("base_crit", 5)
        p.setdefault("hp", p.get("base_max_hp", 100))
        p.setdefault("mana", p.get("base_max_mana", 50))
        p.setdefault("stamina", 100)
        p.setdefault("pos_x", 100.0)
        p.setdefault("pos_y", 100.0)
        p.setdefault("current_map", "village")
        p.setdefault("skills_unlocked", [])

        # Normalize Inventory
        raw_inventory = p.get("inventory", [])
        if not isinstance(raw_inventory, list):
            raw_inventory = []
        normalized_inventory: List[Optional[Dict[str, Any]]] = []
        for item in raw_inventory:
            if not item:
                normalized_inventory.append(None)
            elif isinstance(item, str):
                normalized_inventory.append({
                    "name": item,
                    "qty": 1,
                    "rarity": "Common",
                    "stats": {},
                    "sockets": 0,
                    "socketed_runes": [],
                    "affixes": []
                })
            elif isinstance(item, dict):
                item.setdefault("qty", 1)
                item.setdefault("rarity", "Common")
                item.setdefault("stats", {})
                item.setdefault("sockets", 0)
                item.setdefault("socketed_runes", [])
                item.setdefault("affixes", [])
                normalized_inventory.append(item)
            else:
                normalized_inventory.append(None)
        
        # Ensure standard inventory size (at least 20 slots)
        while len(normalized_inventory) < 20:
            normalized_inventory.append(None)
        p["inventory"] = normalized_inventory

        # Normalize Equipment
        raw_equipment = p.get("equipment", {})
        if not isinstance(raw_equipment, dict):
            raw_equipment = {}
        normalized_equipment: Dict[str, Optional[Dict[str, Any]]] = {}
        for slot in ["weapon", "armor", "shield", "accessory"]:
            item = raw_equipment.get(slot)
            if not item:
                normalized_equipment[slot] = None
            elif isinstance(item, str):
                normalized_equipment[slot] = {
                    "name": item,
                    "qty": 1,
                    "rarity": "Common",
                    "stats": {},
                    "sockets": 0,
                    "socketed_runes": [],
                    "affixes": []
                }
            elif isinstance(item, dict):
                item.setdefault("qty", 1)
                item.setdefault("rarity", "Common")
                item.setdefault("stats", {})
                item.setdefault("sockets", 0)
                item.setdefault("socketed_runes", [])
                item.setdefault("affixes", [])
                normalized_equipment[slot] = item
            else:
                normalized_equipment[slot] = None
        p["equipment"] = normalized_equipment

        # 2. Normalize Quest Data
        if "quests" not in data or not isinstance(data["quests"], dict):
            data["quests"] = {}
        for q_id, q_val in list(data["quests"].items()):
            if isinstance(q_val, int):
                data["quests"][q_id] = {"status": q_val, "progress": []}
            elif isinstance(q_val, dict):
                q_val.setdefault("status", 0)
                q_val.setdefault("progress", [])

        # 3. Normalize World Data
        if "world" not in data or not isinstance(data["world"], dict):
            data["world"] = {}
        w = data["world"]
        w.setdefault("chests_opened", {})
        w.setdefault("boss_defeated", False)
        w.setdefault("activated_waypoints", [])

        # 4. Normalize Managers & Living World Subsystems
        if "living_world" not in data or not isinstance(data["living_world"], dict):
            data["living_world"] = {}
        lw = data["living_world"]
        lw.setdefault("faction_war", {})
        lw.setdefault("consequences", {})
        lw.setdefault("rumors", {})
        lw.setdefault("rival", {})
        lw.setdefault("settlement", {})
        lw.setdefault("ecology", {})
        lw.setdefault("economy", {})
        lw.setdefault("caravans", {})
        lw.setdefault("director", {})
        lw.setdefault("progression", {})
        lw.setdefault("scheduler", {})
        lw.setdefault("world_state", {})

        data.setdefault("factions", {})
        data.setdefault("npc_memories", {})
        data.setdefault("social_reputation", {})
        data.setdefault("decay_memories", {})
        data.setdefault("ecology", {})
        data.setdefault("tutorial_flags", [])
        data.setdefault("difficulty_profile", "Normal")
        data.setdefault("mythos", {})

    if version < 3:
        # Schema v3: Nemesis System persistence normalization
        data.setdefault("nemesis", {})
        if "living_world" in data and isinstance(data["living_world"], dict):
            data["living_world"].setdefault("nemesis", {})

    if version < 4:
        # Schema v4: Companions & Seasonal Festival Minigames persistence normalization
        data.setdefault("companions", {})
        data.setdefault("festival", {})
        if "living_world" in data and isinstance(data["living_world"], dict):
            data["living_world"].setdefault("companions", {})
            data["living_world"].setdefault("festival", {})

    if version < 5:
        # Schema v5: Nemesis Vendetta Sieges persistence normalization
        nem = data.get("nemesis", {})
        if isinstance(nem, dict):
            nem.setdefault("active_siege", None)
            nem.setdefault("siege_history", [])
            nem.setdefault("last_siege_resolved_day", -999)
            nem.setdefault("siege_counter", 1)
        if "living_world" in data and isinstance(data["living_world"], dict):
            lw_nem = data["living_world"].get("nemesis", {})
            if isinstance(lw_nem, dict):
                lw_nem.setdefault("active_siege", None)
                lw_nem.setdefault("siege_history", [])
                lw_nem.setdefault("last_siege_resolved_day", -999)
                lw_nem.setdefault("siege_counter", 1)

    if version < 6:
        # Schema v6: Ancestral Soul Pacts persistence normalization
        data.setdefault("pacts", {})

    if version < 7:
        # Schema v7: Sunken Mire & Ancient Leylines persistence normalization
        data.setdefault("sunken_mire", {"tide_phase": "low", "water_level": 0.0, "unlocked_sunken_chests": []})
        data.setdefault("leylines", {"nodes": {}})

    if version < 8:
        # Schema v8: Master Pillars & Subsystems persistence normalization
        data.setdefault("conspiracy", {})
        data.setdefault("outposts", {})
        data.setdefault("epochs", {})
        data.setdefault("monopoly", {})
        data.setdefault("dungeon_architect", {})
        data.setdefault("chrono", {})
        data.setdefault("discovery", {})
        if "living_world" in data and isinstance(data["living_world"], dict):
            data["living_world"].setdefault("outposts", {})

    if version < 9:
        # Schema v9: XP requirement and quick-slot hotbar bindings
        p = data.get("player")
        if isinstance(p, dict):
            p.setdefault("xp_needed", int(180 * max(1, p.get("level", 1)) ** 1.5))
            p.setdefault("quick_slots", {})

    if version < 10:
        # Schema v10: Bounty board state
        data.setdefault("bounties", {})

    # Upgrade schema version
    data["save_schema_version"] = SAVE_SCHEMA_VERSION

    return data


class SaveSystem:
    """
    Handles saving and loading of game states with schema versioning and auto-migration.
    """
    migrate_save = staticmethod(migrate_save)

    @staticmethod
    def _read_save_json(slot: int, filename: str) -> Optional[Dict[str, Any]]:
        import sys
        if sys.platform == "emscripten":
            try:
                import platform
                raw = platform.window.localStorage.getItem(f"savegame_{slot}")
                if raw:
                    return json.loads(raw)
            except Exception as e:
                logger.warning("WASM: Failed to read from localStorage: %s", e)
            return None
            
        if os.path.exists(filename):
            with open(filename, 'r') as f:
                return json.load(f)
        return None

    @staticmethod
    def _write_save_json(slot: int, filename: str, data: Dict[str, Any]) -> bool:
        """Writes a save payload. Returns False only for recoverable WASM storage failures."""
        import sys
        if sys.platform == "emscripten":
            try:
                import platform
                platform.window.localStorage.setItem(f"savegame_{slot}", json.dumps(data))
                return True
            except Exception as e:
                logger.warning("WASM: Failed to write to localStorage: %s", e)
                return False

        tmp_path = f"{filename}.tmp"
        try:
            with open(tmp_path, 'w') as f:
                json.dump(data, f, indent=4)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp_path, filename)
        except Exception:
            if os.path.exists(tmp_path):
                try:
                    os.remove(tmp_path)
                except OSError:
                    pass
            raise
        return True

    @staticmethod
    def _delete_save(slot: int, filename: str) -> bool:
        import sys
        if sys.platform == "emscripten":
            try:
                import platform
                platform.window.localStorage.removeItem(f"savegame_{slot}")
                return True
            except Exception as e:
                logger.warning("WASM: Failed to delete from localStorage: %s", e)
                return False
                
        if os.path.exists(filename):
            os.remove(filename)
            return True
        return False

    @staticmethod
    def get_slot_meta(slot: int) -> Dict[str, Any]:
        """Reads basic slot metadata from savegame JSON without loading full state."""
        filename = get_save_path(slot)
        raw_data = SaveSystem._read_save_json(slot, filename)
        if not raw_data:
            return {"exists": False}
        try:
            data = migrate_save(raw_data)
            player_data = data["player"]
            return {
                "exists": True,
                "slot_name": player_data.get("slot_name", f"Hero {slot}"),
                "level": player_data.get("level", 1),
                "gold": player_data.get("gold", 0),
                "map": player_data.get("current_map", "Village").replace("_", " ").title(),
                "date": player_data.get("save_date", "N/A"),
                "schema_version": data.get("save_schema_version", 1)
            }
        except Exception as e:
            logger.warning("Failed reading slot metadata for slot %s: %s", slot, e, exc_info=True)
            return {"exists": False}

    @staticmethod
    def rename_slot(slot: int, new_name: str) -> bool:
        """Modifies the slot name in an existing save file."""
        filename = get_save_path(slot)
        raw_data = SaveSystem._read_save_json(slot, filename)
        if not raw_data:
            return False
        try:
            data = migrate_save(raw_data)
            data["player"]["slot_name"] = new_name
            SaveSystem._write_save_json(slot, filename, data)
            return True
        except Exception as e:
            logger.warning("Failed renaming save slot %s: %s", slot, e, exc_info=True)
            return False

    @staticmethod
    def delete_slot(slot: int) -> bool:
        """Deletes the save file associated with a slot."""
        filename = get_save_path(slot)
        try:
            return SaveSystem._delete_save(slot, filename)
        except Exception as e:
                logger.warning("Failed deleting save slot %s: %s", slot, e, exc_info=True)
                return False
        return False

    @staticmethod
    @staticmethod
    def build_save_payload(player: Any, quest_manager: Any, world_manager: Any, slot_name: str = "Hero", include_chrono: bool = True) -> Dict[str, Any]:
        """
        Builds the complete serialized game state payload without touching disk.
        Used by save_game and by the Chrono timeline snapshot engine.
        """
        import datetime
        now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
        final_slot_name = slot_name

        # 1. Player Info
        inventory_list = [_serialize_item(item) for item in player.inventory.slots]
        equipment_dict = {slot: _serialize_item(item) for slot, item in player.equipment.slots.items()}

        player_data = {
            "slot_name": final_slot_name,
            "save_date": now,
            "level": player.level,
            "xp": player.xp,
            "xp_needed": player.xp_needed,
            "gold": player.gold,
            "hp": player.hp,
            "mana": player.mana,
            "stamina": player.stamina,
            "base_max_hp": player.base_max_hp,
            "base_max_mana": player.base_max_mana,
            "base_atk": player.base_atk,
            "base_def": player.base_def,
            "base_magic": player.base_magic,
            "base_speed": player.base_speed,
            "base_crit": player.base_crit,
            "pos_x": player.pos.x,
            "pos_y": player.pos.y,
            "current_map": world_manager.current_map_name,
            "inventory": inventory_list,
            "equipment": equipment_dict,
            "skills_unlocked": [name for name, s in player.skill_manager.skills.items() if s.unlocked],
            "titles": sorted(getattr(player, "titles", set())),
            "waterstrider_timer": getattr(player, "waterstrider_timer", 0.0),
            "cleansing_draught_timer": getattr(player, "cleansing_draught_timer", 0.0),
            "leyline_surge_timer": getattr(player, "leyline_surge_timer", 0.0),
            "quick_slots": {str(k): v for k, v in player.inventory.quick_slots.items()},
        }

        # 2. Quest Progress (includes tracked quest and dynamic quest definitions)
        quest_data = quest_manager.to_dict()

        # 3. World State
        world_data = {
            "chests_opened": world_manager.chests_opened,
            "boss_defeated": world_manager.boss_defeated,
            "leviathan_defeated": getattr(world_manager, "leviathan_defeated", False),
            "activated_waypoints": list(world_manager.activated_waypoints),
            "dungeon_depth": world_manager.dungeon_depth,
            "persistent_dropped_items": {
                map_name: [
                    {
                        "pos": list(entry["pos"]),
                        "item": _serialize_item(entry["item"]),
                        "despawn_timer": entry.get("despawn_timer", 0.0),
                    }
                    for entry in entries
                ]
                for map_name, entries in world_manager.persistent_dropped_items.items()
            }
        }

        # Combine
        save_payload = {
            "save_schema_version": SAVE_SCHEMA_VERSION,
            "player": player_data,
            "quests": quest_data,
            "world": world_data
        }

        if hasattr(player, "game"):
            if hasattr(player.game, "living_world"):
                # living_world already contains progression and world_state
                save_payload["living_world"] = player.game.living_world.to_dict()
            if hasattr(player.game, "bounty_manager"):
                save_payload["bounties"] = player.game.bounty_manager.to_dict()
            if hasattr(player.game, "factions"):
                save_payload["factions"] = player.game.factions.to_dict()
            if hasattr(player.game, "npc_memory"):
                save_payload["npc_memories"] = player.game.npc_memory.to_dict()
            if hasattr(player.game, "reputation_manager"):
                save_payload["social_reputation"] = player.game.reputation_manager.to_dict()
            if hasattr(player.game, "memory_manager"):
                save_payload["decay_memories"] = player.game.memory_manager.to_dict()
            if hasattr(player.game, "ecology"):
                save_payload["ecology"] = player.game.ecology.to_dict()
            if hasattr(player.game, "tutorial_flags"):
                save_payload["tutorial_flags"] = list(player.game.tutorial_flags)
            if hasattr(player.game, "difficulty_profile"):
                save_payload["difficulty_profile"] = player.game.difficulty_profile
            if hasattr(player.game, "nemesis_manager"):
                save_payload["nemesis"] = player.game.nemesis_manager.to_dict()
            if hasattr(player.game, "companion_manager"):
                save_payload["companions"] = player.game.companion_manager.to_dict()
            if hasattr(player.game, "festival_manager"):
                save_payload["festival"] = player.game.festival_manager.to_dict()
            if hasattr(player.game, "pact_manager"):
                save_payload["pacts"] = player.game.pact_manager.to_dict()
            if hasattr(player.game, "mire_manager"):
                save_payload["sunken_mire"] = player.game.mire_manager.to_dict()
            if hasattr(player.game, "leyline_manager"):
                save_payload["leylines"] = player.game.leyline_manager.to_dict()
            if hasattr(player.game, "conspiracy_manager"):
                save_payload["conspiracy"] = player.game.conspiracy_manager.to_dict()
            if hasattr(player.game, "outpost_manager"):
                save_payload["outposts"] = player.game.outpost_manager.to_dict()
            if hasattr(player.game, "epoch_manager"):
                save_payload["epochs"] = player.game.epoch_manager.to_dict()
            if hasattr(player.game, "monopoly_manager"):
                save_payload["monopoly"] = player.game.monopoly_manager.to_dict()
            if hasattr(player.game, "dungeon_architect"):
                save_payload["dungeon_architect"] = player.game.dungeon_architect.to_dict()
            if include_chrono and hasattr(player.game, "chrono_manager"):
                save_payload["chrono"] = player.game.chrono_manager.to_dict()
            if hasattr(player.game, "discovery_manager"):
                save_payload["discovery"] = player.game.discovery_manager.to_dict()



        return save_payload

    @staticmethod
    def save_game(player: Any, quest_manager: Any, world_manager: Any, slot: int = 1, slot_name: str = None) -> bool:

        """
        Gathers player, quest, and world state, serializes them to JSON,
        and writes them to the save file. Returns True if successful.
        """
        filename = get_save_path(slot)

        existing_name = f"Hero {slot}"
        old_data = SaveSystem._read_save_json(slot, filename)
        if old_data:
            try:
                existing_name = old_data.get("player", {}).get("slot_name", existing_name)
            except Exception as e:
                logger.warning("Failed reading existing slot name from %s: %s", filename, e, exc_info=True)

        final_slot_name = slot_name if slot_name is not None else existing_name

        try:
            save_payload = SaveSystem.build_save_payload(player, quest_manager, world_manager, slot_name=final_slot_name)
            if not SaveSystem._write_save_json(slot, filename, save_payload):
                print("Save Error: Failed to write save file.")
                return False

            print(f"Save: Successfully saved game state to {filename}.")
            return True

        except Exception as e:
            logger.error("Failed to write save file %s: %s", filename, e, exc_info=True)
            print(f"Save Error: Failed to write save file. Details: {e}")
            return False

    @staticmethod
    def apply_save_payload(save_payload: Dict[str, Any], player: Any, quest_manager: Any, world_manager: Any) -> bool:
        """
        Applies an already-migrated save payload to the live game objects.
        Returns True on success. Used by load_game and Chrono rewind.
        """
        try:
            # Reset all run-scoped systems before applying the save (global systems are preserved)
            game = getattr(player, "game", None)
            if game is not None and hasattr(game, "reset_run_state"):
                game.reset_run_state()

            player_data = save_payload["player"]
            quest_data = save_payload["quests"]
            world_data = save_payload["world"]

            # --- Restore Player Properties ---
            player.level = player_data["level"]
            player.xp = player_data["xp"]
            player.xp_needed = player_data.get("xp_needed", int(180 * max(1, player.level) ** 1.5))
            player.gold = player_data["gold"]
            player.base_max_hp = player_data["base_max_hp"]
            player.base_max_mana = player_data["base_max_mana"]
            player.base_atk = player_data["base_atk"]
            player.base_def = player_data["base_def"]
            player.base_magic = player_data["base_magic"]
            player.base_speed = player_data["base_speed"]
            player.base_crit = player_data["base_crit"]

            # --- Rebuild Inventory Slots ---
            player.inventory.slots = [None] * player.inventory.size
            for idx, item_info in enumerate(player_data["inventory"]):
                if item_info:
                    # Support legacy string/simple dict or new full dict format
                    if isinstance(item_info, str):
                        item_obj = create_item(item_info, 1)
                    else:
                        item_obj = _deserialize_item(item_info)
                    if item_obj:
                        player.inventory.slots[idx] = item_obj

            # --- Restore Quick-Slot Hotbar Bindings ---
            for slot_key, item_name in player_data.get("quick_slots", {}).items():
                try:
                    player.inventory.quick_slots[int(slot_key)] = item_name
                except (TypeError, ValueError):
                    continue

            # --- Rebuild Equipment Slots ---
            player.equipment.slots = {k: None for k in player.equipment.slots}
            for slot, item_info in player_data["equipment"].items():
                if item_info:
                    if isinstance(item_info, str):
                        item_obj = create_item(item_info, 1)
                    else:
                        item_obj = _deserialize_item(item_info)
                    if item_obj:
                        player.equipment.slots[slot] = item_obj

            # Recalculate stats dynamically based on equipment
            player.equipment.recalculate_player_stats(player)
            
            # Clamp HP, Mana and Stamina to loaded amounts (restore HP if saved while dead)
            loaded_hp = player_data.get("hp", player.max_hp)
            player.hp = player.max_hp if loaded_hp <= 0 else min(player.max_hp, loaded_hp)
            player.mana = min(player.max_mana, player_data.get("mana", player.max_mana))
            player.stamina = min(player.max_stamina, player_data.get("stamina", player.max_stamina))

            # Reset animation state machine back to living idle state
            player.state = "idle"
            player.action_timer = 0.0
            player.frame_index = 0.0
            player.is_invincible = False
            player.waterstrider_timer = float(player_data.get("waterstrider_timer", 0.0))
            player.cleansing_draught_timer = float(player_data.get("cleansing_draught_timer", 0.0))
            player.leyline_surge_timer = float(player_data.get("leyline_surge_timer", 0.0))


            # --- Unlock Skills ---
            for name, skill in player.skill_manager.skills.items():
                skill.unlocked = (name in player_data["skills_unlocked"])

            player.titles = set(player_data.get("titles", []))

            # --- Restore Quest Progress (including dynamic quest definitions) ---
            quest_manager.from_dict(quest_data)

            # --- Restore World Progress ---
            world_manager.chests_opened = world_data.get("chests_opened", {})
            world_manager.boss_defeated = world_data.get("boss_defeated", False)
            world_manager.leviathan_defeated = world_data.get("leviathan_defeated", False)
            if "activated_waypoints" in world_data:
                world_manager.activated_waypoints = set(world_data["activated_waypoints"])

            if hasattr(player, "game"):
                if "living_world" in save_payload and hasattr(player.game, "living_world"):
                    # living_world restores progression and world_state internally
                    player.game.living_world.from_dict(save_payload["living_world"])
                if "bounties" in save_payload and hasattr(player.game, "bounty_manager"):
                    player.game.bounty_manager.from_dict(save_payload["bounties"])
                if "factions" in save_payload and hasattr(player.game, "factions"):
                    player.game.factions.from_dict(save_payload["factions"])
                if "npc_memories" in save_payload and hasattr(player.game, "npc_memory"):
                    player.game.npc_memory.from_dict(save_payload["npc_memories"])
                if "social_reputation" in save_payload and hasattr(player.game, "reputation_manager"):
                    player.game.reputation_manager.from_dict(save_payload["social_reputation"])
                if "decay_memories" in save_payload and hasattr(player.game, "memory_manager"):
                    player.game.memory_manager.from_dict(save_payload["decay_memories"])
                if "ecology" in save_payload and hasattr(player.game, "ecology"):
                    player.game.ecology.from_dict(save_payload["ecology"])
                if "tutorial_flags" in save_payload and hasattr(player.game, "tutorial_flags"):
                    player.game.tutorial_flags = set(save_payload["tutorial_flags"])
                if "difficulty_profile" in save_payload and hasattr(player.game, "difficulty_profile"):
                    player.game.difficulty_profile = save_payload["difficulty_profile"]
                if "nemesis" in save_payload and hasattr(player.game, "nemesis_manager"):
                    player.game.nemesis_manager.from_dict(save_payload["nemesis"])
                if "companions" in save_payload and hasattr(player.game, "companion_manager"):
                    player.game.companion_manager.from_dict(save_payload["companions"])
                if "festival" in save_payload and hasattr(player.game, "festival_manager"):
                    player.game.festival_manager.from_dict(save_payload["festival"])
                if "pacts" in save_payload and hasattr(player.game, "pact_manager"):
                    player.game.pact_manager.from_dict(save_payload["pacts"])
                if "sunken_mire" in save_payload and hasattr(player.game, "mire_manager"):
                    player.game.mire_manager.from_dict(save_payload["sunken_mire"])
                if "leylines" in save_payload and hasattr(player.game, "leyline_manager"):
                    player.game.leyline_manager.from_dict(save_payload["leylines"])
                if "conspiracy" in save_payload and hasattr(player.game, "conspiracy_manager"):
                    player.game.conspiracy_manager.from_dict(save_payload["conspiracy"])
                if "outposts" in save_payload and hasattr(player.game, "outpost_manager"):
                    player.game.outpost_manager.from_dict(save_payload["outposts"])
                if "epochs" in save_payload and hasattr(player.game, "epoch_manager"):
                    player.game.epoch_manager.from_dict(save_payload["epochs"])
                if "monopoly" in save_payload and hasattr(player.game, "monopoly_manager"):
                    player.game.monopoly_manager.from_dict(save_payload["monopoly"])
                if "dungeon_architect" in save_payload and hasattr(player.game, "dungeon_architect"):
                    player.game.dungeon_architect.from_dict(save_payload["dungeon_architect"])
                if "chrono" in save_payload and hasattr(player.game, "chrono_manager"):
                    player.game.chrono_manager.from_dict(save_payload["chrono"])
                if "discovery" in save_payload and hasattr(player.game, "discovery_manager"):
                    player.game.discovery_manager.from_dict(save_payload["discovery"])


            # --- Restore persistent death loot before the map spawns it ---
            world_manager.persistent_dropped_items = {}
            for map_name, entries in world_data.get("persistent_dropped_items", {}).items():
                restored_entries = []
                for entry in entries:
                    item_obj = _deserialize_item(entry.get("item"))
                    if item_obj is None:
                        continue
                    restored_entries.append({
                        "pos": tuple(entry.get("pos", (0.0, 0.0))),
                        "item": item_obj,
                        "despawn_timer": float(entry.get("despawn_timer", 0.0)),
                    })
                world_manager.persistent_dropped_items[map_name] = restored_entries

            # --- Map Transition ---
            target_map = player_data["current_map"]
            from rpg.constants import MAP_CRYPT
            saved_depth = max(1, int(world_data.get("dungeon_depth", 1)))
            world_manager.load_map(
                target_map, player, portal_spawn=False,
                dungeon_depth=saved_depth if target_map == MAP_CRYPT else None
            )

            # Restore the exact saved position unless it now lands inside a solid tile
            saved_x = float(player_data.get("pos_x", player.pos.x))
            saved_y = float(player_data.get("pos_y", player.pos.y))
            probe = player.hitbox.copy()
            probe.center = (int(saved_x), int(saved_y))
            from rpg.collision import CollisionSystem
            solids = CollisionSystem.get_nearby_solids(probe, world_manager.current_map_grid, 48)
            if not CollisionSystem.check_tile_collision(probe, solids):
                player.pos.x = saved_x
                player.pos.y = saved_y
                player.hitbox.center = (int(saved_x), int(saved_y))
                player.rect.center = player.hitbox.center

            print("Save: Successfully applied save payload.")
            return True

        except Exception as e:
            logger.error("Failed to apply save payload: %s", e, exc_info=True)
            print(f"Load Error: Failed to restore save state. Details: {e}")
            return False

    @staticmethod
    def load_game(player: Any, quest_manager: Any, world_manager: Any, slot: int = 1) -> bool:
        """
        Reads save file from disk, auto-migrates older schemas, and applies it.
        Returns True if successful.
        """
        filename = get_save_path(slot)
        raw_payload = SaveSystem._read_save_json(slot, filename)

        if not raw_payload:
            print(f"Save: No save game file found for slot {slot}.")
            return False

        try:
            save_payload = migrate_save(raw_payload)
        except Exception as e:
            logger.error("Failed to migrate save %s: %s", filename, e, exc_info=True)
            print(f"Load Error: Failed to migrate save file. Details: {e}")
            return False

        return SaveSystem.apply_save_payload(save_payload, player, quest_manager, world_manager)
