# Refactor & Remediation Plan — Echoes of Asterra

> **Tanggal audit:** 2026-12-18
> **Versi yang diaudit:** `v2.2.4` (`rpg/constants.py`)
> **Status:** FINAL (2026-12-18) — semua pertanyaan terbuka sudah dijawab; siap dieksekusi.
> **Keputusan pemilik proyek:** lihat §7. Belum ada perubahan kode; dokumen ini rencana kerja, bukan catatan rilis.
> **Bahasa:** temuan ditulis dalam Bahasa Indonesia; identifier kode tetap Inggris.

---

## 1. Ringkasan

Audit menyeluruh menemukan bahwa **baseline teknis sehat tetapi integrasi antar-sistem banyak yang putus**:

- `py_compile` bersih untuk `main.py`, `rpg/*.py`, `rpg/services/*.py`, `tests/*.py`.
- **420/420 unit test lulus** jika dijalankan dengan bootstrap async `init_assets()` + SDL dummy.
- Tidak ada nama undefined menurut pyflakes, tidak ada bare `except:`, tidak ada mutable default argument.
- Namun smoke test headless di **11 map** menemukan **2 crash blocker**, dan probe runtime mengonfirmasi banyak bug persisten/state.

Pola akar masalah: **test mem-mock antarmuka**, sehingga ketidakcocokan antara mock dan kelas asli (Player, WorldManager) menyembunyikan bug integrasi.

### Metode audit

1. `python3 -m py_compile main.py rpg/*.py rpg/services/*.py tests/*.py`
2. `pyflakes` pada seluruh kode.
3. Full unittest dengan bootstrap aset async + SDL dummy.
4. Smoke test headless: 11 map, semua panel UI, semua state layar, HUD recall, save/load roundtrip.
5. Dialogue walker: 12 NPC di 9 map.
6. Probe terarah: New Game reset, death loot, save payload, crypt depth, dead enemy save, `enemy_killed` consequences, cuaca, notification feed.
7. Benchmark headless Update+Draw.
8. Review statis AST: atribut `self` yang dipakai tapi tidak pernah di-assign, `getattr` ke atribut yang tidak pernah di-set, method yang dipanggil tapi tidak ada.

### Yang sudah baik (pertahankan)

- Arsitektur `Game` + `EventBus` + `ServiceContainer` konsisten dan mudah dipahami.
- Tidak ada file generated yang ter-commit (`.gitignore` benar).
- Test suite luas (420 test) dan dokumen pengembangan lengkap.
- Combat, inventory, equipment, dialogue, quest, dan living-world manager umumnya punya `to_dict`/`from_dict`.

---

## 2. P0 — Blocker (crash / tidak bisa dimainkan)

### [x] P0-1 · Recall `[T]` crash

- **Area:** UI / Player
- **Bukti:** `rpg/ui.py:511`, `:524`, `:535` memanggil `self._draw_recall_bar(...)`, tetapi method itu tidak pernah didefinisikan di mana pun.
- **Dampak:** begitu `player.is_channeling_recall` aktif (tekan `T`), `draw_hud` melempar `AttributeError` dan game crash di frame berikutnya.
- **Temuan tambahan:** recall selesai memanggil `load_map("overworld")` (`rpg/player.py:709`). `"overworld"` bukan map yang dikenal `MapGenerator`, sehingga pemain mendarat di map generik kosong (tanpa NPC/portal, musik dungeon), bukan Asterra Village sesuai dokumentasi.
- **Test yang mengunci perilaku salah:** `tests/test_qol_phase2.py:110` meng-assert `current_map_name == "overworld"` dengan `MockWorldManager`.
- **Perbaikan:** implementasikan `_draw_recall_bar` (progress bar channel 3 detik) dan ubah tujuan recall ke `MAP_VILLAGE`.
- **Test baru:** draw HUD saat recall aktif; recall selesai mendarat di village.

### [x] P0-2 · Sunken Mire crash, lalu merambat ke semua map

- **Area:** World / Sprites
- **Bukti:** `rpg/game.py:1127-1128` memanggil `nest.check_interaction_range(...)` untuk setiap sprite di `spore_nest_sprites`, tetapi `SporeNestSprite` (`rpg/world.py:645`) tidak punya method itu.
- **Bukti tambahan:** `game.spore_nest_sprites` tidak pernah di-empty di `load_map` (`rpg/world.py:1004-1008` hanya mengosongkan `mire_herb_sprites`), sehingga setelah sekali masuk Mire, crash yang sama terjadi di Submerged Temple, Crypt, dan map berikutnya.
- **Dampak:** Sunken Mire tidak bisa dimainkan sama sekali; setelah dikunjungi, seluruh sesi bisa rusak.
- **Verifikasi:** smoke test gagal di `sunken_mire`, `submerged_temple`, `crypt`; setelah `check_interaction_range` di-patch, semua 11 map lolos.
- **Perbaikan:** tambahkan `check_interaction_range` (atau hapus dari loop dan gunakan pola indikator yang ada), dan kosongkan `spore_nest_sprites` di `load_map`.
- **Test baru:** `load_map` semua map + satu `update()`.

---

## 3. P1 — Bug Fungsional Mayor

### [x] P1-1 · Save/Load tidak memulihkan posisi dan XP requirement

- **Bukti:** `rpg/save.py:520-523` memulihkan posisi, lalu `rpg/save.py:660` memanggil `world_manager.load_map(...)` yang menimpa posisi dengan spawn default map (`rpg/world.py:810-818`).
- **Verifikasi:** simpan di `(777, 555)` pada Forest → load → pemain di `(960, 720)`.
- **Bukti tambahan:** `xp_needed` tidak disimpan/dipulihkan. Load save level 5 ke sesi level 1 menyisakan `xp_needed = 180`, seharusnya `180 * 5^1.5 = 2012`.
- **Perbaikan:** restore posisi setelah `load_map` (atau kirim lewat `portal_coord`), dan hitung/simpan `xp_needed`.

### [x] P1-2 · Manager tidak di-reset saat load save

- **Bukti:** banyak `from_dict` langsung `return` bila data kosong, mis. `rpg/conspiracy.py:489-492`, `rpg/outpost.py:411-414`, `rpg/monopoly.py:139-141`.
- **Dampak:** loading save lama (atau payload tanpa key tertentu) meninggalkan state dari run sebelumnya di memori.
- **Perbaikan:** definisikan kontrak `reset()` untuk semua manager, panggil sebelum `from_dict` saat load; tutup panel UI dan bersihkan flag transisi.

### [x] P1-3 · New Game mewarisi state run lama

- **Bukti/verifikasi:** setelah `start_new_game()`: hari scheduler tetap `7`, waypoint `forest` tetap aktif, quick slot tetap "Asterra Sword", cooldown potion tetap `2.5`, outpost tetap ada, region tetap `UNLOCKED`.
- **Penyebab:** `rpg/game.py:360-464` hanya me-reset sebagian manager; `LivingWorldManager.reset` (`rpg/living_world.py:236-263`) tidak me-reset `scheduler`, `progression`, `director`, `schedules`; `conspiracy`, `outpost`, `epochs`, `monopoly`, `dungeon_architect`, `chrono`, `discovery` tidak di-reset sama sekali. `persistent_dropped_items` dan `activated_waypoints` juga tidak dibersihkan.
- **Perbaikan:** satu `reset_all()` terpusat atau loop atas registry manager yang punya `reset()`, dengan pengecualian sistem global (Mythos, achievements, bestiary — Q1+Q2).

### [x] P1-4 · Loot kematian bisa di-duplikasi; gold kematian tidak pernah benar-benar dipulihkan

- **Bukti:** `respawn_player` menjatuhkan `"Gold Coins"` sebagai **material** (`rpg/game.py:512-520`; definisi `rpg/items.py:372`). Saat diambil, item masuk inventory sebagai material, bukan kembali menjadi `player.gold`.
- **Keputusan Q14:** gold dan XP hilang **permanen**. Maka drop `Gold Coins` dihapus; cukup kurangi `player.gold`, perbarui docstring `respawn_player` dan teks layar Game Over agar menyatakan penalti permanen.
- **Bukti tambahan (masih berlaku untuk item inventory):** `persistent_dropped_items` tidak pernah mengurangi `despawn_timer` (`rpg/world.py:1387-1395`). Sprite hilang setelah 300s, tetapi entri dict tetap `300.0` dan **respawn kembali** saat map dimuat ulang; setelah pickup pun entri tidak dihapus → duplikasi item tanpa batas lewat transisi map.
- **Bukti tambahan:** daftar ini tidak ikut tersimpan di save file.
- **Perbaikan:** hapus drop gold; untuk item inventory, despawn timer dipersist dan dikurangi, entri dihapus saat pickup/despawn.
- **Test baru:** item tidak respawn setelah pickup; timer despawn berkurang antar load map; gold tidak bertambah dari drop.

### [x] P1-5 · Cuaca tertukar: hujan tidak muncul, kabut malah menurunkan hujan

- **Bukti:** `rpg/weather.py:284-289` cabang `WEATHER_RAIN` hanya menangani petir; `rpg/weather.py:295-319` cabang `WEATHER_FOG` men-spawn `RainStreak` dan `RainRipple`.
- **Verifikasi:** `rain` → 0 partikel; `fog` → 128 partikel (`RainStreak`, `RainRipple`).
- **Bukti tambahan:** `speed_mult` salju -15% (`rpg/weather.py:449-457`) tidak pernah diterapkan ke pergerakan pemain; hanya `vision_mult` yang dipakai AI.
- **Perbaikan:** tukar logika spawn ke cabang yang benar; terapkan `speed_mult` di `Player`/`Enemy`.

### [x] P1-6 · Enemy mati tidak pernah dibuang dari `game.enemies`

- **Bukti:** `game.enemies` adalah list biasa (`rpg/game.py:157`) dan hanya di-`clear()` saat ganti map (`rpg/world.py:790`). `Enemy.die()` memanggil `self.kill()` untuk sprite group, bukan list.
- **Verifikasi:** setelah enemy di-kill, `e in game.enemies` tetap `True`.
- **Dampak 1:** `is_save_allowed` (`rpg/game.py:338-349`) memakai `getattr(enemy, "alive", True)` yang selalu True (Enemy tidak punya atribut `alive`) dan mengecek jarak ke bangkai. Verifikasi: enemy hp 0 di dekat pemain → `(False, "Unsafe area! Slime is nearby.")`.
- **Dampak 2:** memori bocor dan loop per frame membesar selama sesi map.
- **Perbaikan:** hapus dari list saat mati (atau ubah ke `pygame.sprite.Group`), dan cek `hp > 0` di `is_save_allowed`.

### [x] P1-7 · Kedalaman Crypt tidak konsisten dan scaling lantai mati

- **Bukti:** `load_map` menaikkan `dungeon_depth` setiap kali map `crypt` dimuat berikutnya (`rpg/world.py:766-773`). Masuk crypt dua kali → depth 2; save/load di dalam crypt → depth 3.
- **Bukti tambahan:** `dungeon_depth` tidak ada di save payload, jadi load dari sesi baru kembali ke lantai 1.
- **Bukti tambahan:** `floor_d = getattr(self, "current_floor", 1)` (`rpg/world.py:1168`); `current_floor` tidak pernah di-set, sehingga `FLOOR_BASED` scaling (`rpg/balance.py:213-214`) selalu lantai 1.
- **Perbaikan:** hitung depth dari state dungeon yang tersimpan, persist di save, dan set `current_floor = dungeon_depth`.

### [x] P1-8 · Notification feed terputus

- **Bukti:** `Game.__init__` meng-assign `ui_manager.notification_manager = self.notification_manager` (`rpg/game.py:93`), tetapi `UIManager` tetap memakai `self.notifications` miliknya sendiri untuk update dan draw (`rpg/ui.py:126-127`, `:334`, `:384`).
- **Verifikasi:** push toast ke `game.notification_manager` → 3 aktif di bus game, **0** di feed yang digambar; objeknya berbeda.
- **Dampak:** sebagian besar toast dari sistem game tidak pernah tampil.
- **Perbaikan:** `ui_manager.notifications = game.notification_manager` (satu sumber kebenaran).

### [x] P1-9 · Payload `enemy_killed` tidak sesuai kontrak subscriber

- **Bukti:** `rpg/enemy.py:368` hanya mengirim `enemy_type`, `enemy_name`, `pos`.
- **Akibat terverifikasi/statis:**
  - `FactionWarManager._on_enemy_killed(map_name)` tidak pernah menambah `zone_kills` (`rpg/faction_war.py:59`). Probe: tetap 0 setelah kill → kontrol wilayah dari aktivitas pemain tidak berjalan.
  - `ProgressionManager` elite mastery mati (`is_elite` selalu False, `rpg/progression.py:534`).
  - Companion hanya menerima XP default 10 (`rpg/companion.py:419`).
  - Pact XP selalu 15; bonus boss tidak pernah aktif karena `enemy` tidak dikirim (`rpg/pacts.py:378`).
  - Achievement "Monster Slayer" dan "Overlord Slayer" praktis tidak bisa unlock (`rpg/achievements.py:99-106`); `player.kill_count` tidak pernah di-set di mana pun. "Safe Passage" tidak punya trigger sama sekali.
- **Perbaikan (Q7 = A):** kirim payload lengkap (`map_name`, `is_elite`, `xp_yield`, `game`, `enemy`, `is_boss`, `player`) sambil mempertahankan scalar lama untuk kompatibilitas. Tambahkan `kill_count` di `Player` dan dokumentasikan kontrak event di `rpg/events.py`.

### [x] P1-10 · Fast travel via minimap tidak bisa ditemukan

- **Bukti:** minimap hanya menggambar marker waypoint untuk map saat ini (`rpg/minimap.py:156-167`), tetapi klik justru melewati map saat ini (`rpg/minimap.py:185-186`). Marker yang bisa diklik tidak pernah tergambar.
- **Bukti tambahan:** interaksi obelisk aktif hanya menampilkan pesan (`rpg/world.py:198-207`), tidak membuka fast travel.
- **Bukti tambahan:** `can_fast_travel` mengecek `game.enemies_in_combat` (`rpg/world.py:744`), atribut yang tidak pernah di-set.
- **Perbaikan:** menu fast travel dari obelisk, atau gambar marker semua region aktif di minimap dan izinkan klik; set flag combat.

### [x] P1-11 · Chrono rewind tidak berfungsi (snapshot tidak pernah dibuat, restore salah)

- **Keputusan Q9 = B':** rewind penuh untuk **state simulasi** dengan memakai ulang SaveSystem; state global (achievements/bestiary/mythos, Q2=A) dan state ephemeral (particle, projectile, panel UI) dikecualikan.
- **Bukti blocker:** `ChronoManager` hanya mencatat snapshot dari `_on_day_changed` bila menerima `game_state` (`rpg/chrono.py:172-174`), tetapi event `day_changed` hanya mengirim `day` dan `season` (`rpg/scheduler.py:167`, `rpg/world_state.py:195`). `record_snapshot` tidak dipanggil di tempat lain → history kosong dan rewind tidak bisa dipakai di game nyata; test mengisinya manual.
- **Bukti restore salah:** snapshot XP diambil dari `player.exp` (`rpg/chrono.py:199`) padahal Player memakai `player.xp`; restore juga menulis `player.exp` (`:381`) → XP tidak pernah dipulihkan.
- **Bukti tambahan:** `player.equipment.from_dict(...)` (`:401-403`) dipanggil, tetapi `Equipment` tidak punya `from_dict` → restore equipment tidak terjadi.
- **Bukti tambahan:** `game.defeated_bosses` dan `game.world_flags` (`:410-414`) tidak ada di `Game` → no-op.
- **Bukti tambahan:** posisi hanya mengubah `rect`, tidak `pos`/`hitbox` → state pemain desync.
- **Bukti tambahan:** `player_map` diambil dari `game.current_map_name` (`:207`) yang tidak ada di `Game` (ada di `world_manager`), sehingga selalu "village".
- **Catatan test:** `tests/test_chrono_phase2.py:37-38` memakai `MockPlayer` yang punya `exp`, sehingga bug ini tidak terdeteksi.
- **Rencana implementasi B':**
  1. Refactor `SaveSystem` menjadi `build_save_payload(game)` dan `apply_save_payload(payload, game)` tanpa file I/O.
  2. Chrono menyimpan payload yang sama per hari dalam ring buffer in-memory (mis. 10–30 hari).
  3. Rewind = `apply_save_payload` + `load_map` ke map snapshot + restore posisi + spawn doppelganger dari state sebelum rewind.
  4. Kecualikan achievements, bestiary, dan Mythos (global) serta particle/projectile/panel (ephemeral).
- **Prasyarat:** P1-1 dan P1-2 harus selesai lebih dulu agar jalur load sudah benar.
- **Estimasi:** 10–16 jam. **Test baru:** round-trip payload (snapshot → ubah state → restore → bandingkan payload), rewind ke hari lebih lama, doppelganger.

### [x] P1-12 · Summon Mire Leviathan tidak bisa diserang

- **Bukti:** `rpg/enemy.py:1138-1139` membuat `BogLeech(..., [self.game.visible_sprites, self.game.enemies])`. `game.enemies` adalah list, bukan Group; pygame-ce diam-diam mengabaikannya (diverifikasi: list tetap kosong).
- **Dampak:** melee dan projectile menargetkan `game.enemies` (`rpg/player.py:367`, `rpg/combat.py:428`), jadi leech hasil summon tidak bisa dikenai serangan.
- **Perbaikan:** append ke `game.enemies` secara eksplisit, seperti pola `GrandUsurperBoss`.

### [x] P1-13 · Cache map bisa basi tanpa batas

- **Bukti:** `rpg/map_loader.py:34-48` hanya memvalidasi dua portal (Mire & Temple). Perubahan generator lain tidak memicu regenerasi.
- **Verifikasi:** `assets/maps/village.json` hanya berisi 3 NPC, padahal kode saat ini men-generate 6 (dua villager + guard).
- **Catatan tambahan:** NPC generik (`villager`, `guard`) `interact()`-nya no-op (`rpg/npc.py:61-63`), jadi tidak ada dialog meskipun sprite-nya muncul.
- **Perbaikan:** tulis `generator_version`/hash ke JSON dan regenerasi bila berbeda.

### [x] P1-14 · Bestiary tersimpan tapi tidak pernah dimuat

- **Keputusan Q2 = A:** achievements dan bestiary bersifat **global lintas-run**, bukan per-save.
- **Bukti:** `BestiaryManager.__init__` (`rpg/bestiary.py:109-127`) tidak memanggil `load_bestiary()`; method itu hanya dipakai di test. Save payload juga tidak berisi bestiary, meski `load_game` mencoba membacanya (`rpg/save.py:628-629`).
- **Dampak:** progres bestiary hilang setiap launch.
- **Perbaikan:** panggil `load_bestiary()` saat init, hapus restore bestiary/achievements dari `load_game`, dan jangan reset keduanya saat New Game. File side-channel tetap sumber kebenaran global.

---

## 4. P2 — Fitur yang Tersambung Setengah / Mati

### [x] P2-1 · Alliance quests & conspiracy envoy quest tidak bisa diambil in-game

- `knight_path_quest`, `shadow_path_quest` (`rpg/quests.py:220-245`) dan `quest_conspiracy_envoy` hanya bisa di-accept dari test; tidak ada NPC/dialogue/UI yang memanggil `accept_quest`.
- README mengklaim "mutually exclusive alliance quests" sebagai fitur utama.
- **Keputusan Q8: disambungkan** — alliance quests ditawarkan lewat NPC faksi terkait (atau board) dan envoy quest lewat jalur conspiracy yang sudah ada; tambahkan test jalur in-game, bukan hanya `accept_quest` langsung.

### [x] P2-2 · Dungeon hazards di-generate tetapi tidak pernah di-spawn

- `HazardTile` dibuat di `rpg/dungeon_gen.py:210-240`, tetapi tidak ada konsumen `"hazards"` di `rpg/world.py`. `game.hazard_tiles` yang dibaca lighting juga tidak pernah di-set (`rpg/lighting.py:117`).
- **Keputusan Q8: disambungkan** — spawn `HazardTile` di `load_map` untuk map yang punya data `"hazards"`, dan set `game.hazard_tiles` untuk lighting.

### [x] P2-3 · Contested chest Valen tidak dipakai

- Field `contested_by` dibuat (`rpg/dungeon_gen.py:202-208`) tetapi `ChestSprite` tidak membacanya.
- **Keputusan Q8: disambungkan minimal** — tampilkan notifikasi "Valen was here first" saat chest dibuka, dan pastikan loot pengganti yang sudah di-generate benar-benar dipakai.

### [x] P2-4 · `npc_attacked` tidak pernah di-emit

- Listener ada (`rpg/npc_memory.py:85`, `:204`), tetapi tidak ada emitter → memori serangan/saksi kriminal mati.
- **Keputusan Q8: dihapus** — NPC tidak bisa diserang di game ini, jadi tidak ada sandingan gameplay. Hapus listener, handler, field `times_attacked`/`crimes_witnessed` yang hanya bergantung pada event itu, dan test terkait.

### [x] P2-5 · `EconomyManager.game_reference` tidak pernah di-assign

- Dibaca di `rpg/economy.py:100-101` untuk harga monopoly, tetapi tidak ada yang mengisi atribut itu.
- Terkait: `_on_director_recommendation` untuk `price_mult` hanya `pass` (`rpg/living_world.py:103-105`).
- **Keputusan Q8: disambungkan** — assign `game_reference` saat `LivingWorldManager` dibuat/di-reset, dan terapkan `price_mult` ke `EconomyManager`.

### [x] P2-6 · Efek slow es tidak berlaku ke Player

- `rpg/player.py:270-271` dan `rpg/hazards.py:130` memanggil `apply_slow_effect` dengan guard `hasattr`, tetapi Player tidak punya method itu (Enemy punya, `rpg/enemy.py:236`).

### [x] P2-7 · Key F5/F9 dan debug cheat

- `KEY_SAVE`/`KEY_LOAD` didefinisikan (`rpg/settings.py:65-66`) dan dipetakan (`rpg/input.py:86-87`), tetapi action `save`/`load` tidak pernah dikonsumsi.
- Debug cheat `L` (instant XP) masih aktif di build rilis (`rpg/game.py:747-749`).
- **Keputusan Q10 = A:** hapus binding F5/F9 dari settings/input dan hapus cheat `L` (atau pindahkan ke debug overlay jika nanti dibutuhkan).

### [x] P2-8 · Settings tidak persisten

- Volume, FPS target, difficulty, fullscreen, dan dialogue speed hanya hidup di sesi; tidak ada file settings.

### [x] P2-9 · WASM: file side-channel tidak persisten

- Achievements, bestiary, dan mythos memakai `open()` biasa (`rpg/achievements.py:147`, `rpg/bestiary.py:186`, `rpg/mythos.py:162`). Di Pygbag itu MEMFS yang hilang saat reload.
- Hanya save slot yang memakai localStorage (`rpg/save.py:253-265`).
- **Keputusan Q5 = A:** route ketiganya ke localStorage lewat helper storage yang sama dengan save. **Q12:** desktop prioritas, item ini dikerjakan setelah target desktop stabil.

### [x] P2-10 · WASM: `toggle_fullscreen` memakai `pygame.SCALED`

- `rpg/game.py:280-286`, melanggar constraint WASM yang tertulis di `AGENTS.md`.
- **Q12:** tetap diperbaiki, tetapi masuk backlog WASM setelah desktop.

### [x] P2-11 · WASM: save bisa melaporkan sukses padahal gagal

- `_write_save_json` menangkap exception localStorage dan hanya return (`rpg/save.py:253-265`), lalu `save_game` tetap return True (`rpg/save.py:475-478`).
- **Q12:** jalur ini khusus WASM; masuk backlog setelah desktop. Perbaikan: kembalikan status sukses/gagal dari `_write_save_json`.

### [x] P2-12 · Persistensi di samping executable

- `rpg/paths.py:25-27`: di macOS executable berada di dalam `.app` (`Contents/MacOS`) yang bisa read-only/DMG → save gagal.
- **Keputusan Q6 = B:** pindah ke direktori user-data platform (`~/Library/Application Support/...`, `%APPDATA%`, `$XDG_DATA_HOME`), dengan dev mode tetap di root repo.

### [x] P2-13 · Map generator menulis ke folder assets saat runtime

- `rpg/map_loader.py:790`. Di build PyInstaller tulisan masuk `_MEIPASS` yang ephemeral → layout map berubah setiap launch, cache tidak konsisten antara dev dan build.

### [x] P2-14 · Save non-atomik dan payload duplikat

- `json.dump` langsung ke file tujuan (`rpg/save.py:264-265`) → crash saat menulis bisa merusak save.
- `world_state` dan `progression` disimpan dua kali (`rpg/save.py:428-432`) → dua sumber kebenaran.

---

## 5. P3 — Kualitas Kode, Performa, Tests

### 5.1 Struktur & maintainability

- [x] **P3-1** File raksasa: `rpg/ui.py` 4085 baris, `rpg/enemy.py` 1555, `rpg/world.py` 1414, `rpg/game.py` 1367. Pecah per tanggung jawab. **Keputusan Q13 = A:** dikerjakan setelah P0–P2 selesai, satu modul per batch. **Status v2.2.17:** `ui.py` → `rpg/ui/`, `world.py` → `rpg/world/`, `enemy.py` → `rpg/enemy/`, dan `game.py` → `rpg/game/` semuanya sudah dipecah.
- [x] **P3-2** 159 temuan pyflakes (mayoritas unused import). Contoh produksi: `rpg/save.py:14`, `rpg/companion.py:13`, `rpg/festival.py:15`, `rpg/epochs.py:15`. **Status v2.2.18:** seluruh repo (`rpg`, `tests`, `main.py`) bersih - 0 temuan.
- [x] **P3-3** Key duplikat di `ITEM_DATABASE`: `"Luminescent Spore"`/`"luminescent_spore"` didefinisikan dua kali dengan rarity/stats berbeda; definisi kedua menimpa yang pertama (`rpg/items.py`).
- [x] **P3-4** Dua implementasi sorting inventory: `auto_sort` (`rpg/inventory.py:89`) dan `sort_inventory` (`:168`) dengan urutan berbeda.
- [x] **P3-5** 59 `except Exception` di `rpg/`; 3 di antaranya `pass` tanpa log (`rpg/pacts.py:658`, `rpg/companion.py:384`, `rpg/festival.py:277`).
- [x] **P3-6** `EventBus.emit` menelan exception dan hanya `print` (`rpg/events.py:28-35`) → bug listener tidak terlihat oleh test/telemetry. Tambahkan logging + opsi strict mode untuk test.
- [x] **P3-7** `Inventory.add_item` bisa partial-add lalu return False (`rpg/inventory.py:62-87`); caller seperti chest bisa kehilangan sisa stack.
- [x] **P3-8** Atribut yang dibaca tapi tidak pernah di-set: `enemies_in_combat`, `current_floor`, `kill_count`, `hazard_tiles`, `is_nemesis`.
- [x] **P3-9** Helper mati `math_sin` (`rpg/map_loader.py:813`).
- [x] **P3-10** Tidak ada konfigurasi lint/format/typecheck/coverage. **v2.2.13:** `pyproject.toml` (pytest, coverage, ruff) + tooling di `requirements-dev.txt`.

### 5.2 Performa

Benchmark headless (Update+Draw, 180 frame): Village 2.62 ms, Forest 2.29 ms, Dungeon 2.16 ms, Rain 3.07 ms, Fog 3.30 ms. Desktop aman, tetapi pemborosan berikut berdampak besar di WASM:

- [x] **P3-11** Partikel cuaca mengalokasikan `pygame.Surface` baru setiap frame per partikel (`rpg/weather.py:48`, `:82`, `:113`, `:148`); overlay fog di-copy tiap frame (`:428`). Pre-render/cache.
- [x] **P3-12** Sprite world membangun ulang seluruh permukaan setiap frame di `update()`: obelisk (`rpg/world.py:131-133`), altar (`:313-314`), leyline (`:485-486`), herb (`:590-591`). Cache berdasarkan state.
- [x] **P3-13** `DamageNumber` meng-copy surface setiap frame untuk fade (`rpg/combat.py:68-70`); cache per alpha bucket.
- [x] **P3-14** Font dibuat per frame di indicator (`rpg/world.py:217`, `:378`; `rpg/npc.py:244`, `:258`).
- [x] **P3-15** `init_assets()` hanya yield di jalur load cache; fase generation blocking penuh (`rpg/animation.py:94-154`). Tambahkan `await asyncio.sleep(0)` di loop generation.
- [x] **P3-16** Profiling bocor: `Game.update` return lebih awal tanpa `end_sample("update")` pada hit-stop (`rpg/game.py:1115-1116`) dan dialogue (`:1140-1146`).
- [x] **P3-17** Enemy list tidak dipangkas (lihat P1-6) → loop per frame membesar seiring sesi.

### 5.3 Tests & CI

- [x] **P3-18** **CI merah:** `.github/workflows/build.yml:46-48` menjalankan `python -m unittest discover -s tests`, padahal `init_assets()` sudah async (`rpg/animation.py:94`) dan beberapa test memanggilnya sinkron (mis. `tests/test_engagement_systems.py:29`). Job test gagal → build executable tidak pernah berjalan. Tambahkan bootstrap async + SDL dummy. **Fixed in v2.2.5:** CI memakai `tests/run_suite.py`.
- [x] **P3-19** Test tidak terisolasi: `tests.test_save_migration` dan `tests.test_paths_and_persistence` gagal bila dijalankan sendiri tanpa modul lain yang lebih dulu menginisialisasi aset.
- [x] **P3-20** Mock menyimpang dari kelas asli: `MockPlayer.exp` (chrono), `MockWorldManager` (recall), dll. Tambahkan test integrasi memakai kelas asli.
- [x] **P3-21** Tidak ada smoke test `load_map` semua map; soak test hanya Village/Forest/Lake (`tests/test_integration_full_simulation.py:27-29`) sehingga crash Mire lolos. **Fixed in v2.2.5:** `test_every_map_loads_updates_and_draws` ditambahkan.
- [x] **P3-22** Tidak ada coverage measurement; tidak ada test untuk kelengkapan save payload, reset New Game, atau lifecycle death loot.

### 5.4 Dokumentasi

- [x] **P3-23** `handover.md:385` menyebut v2.2.3, sedangkan `rpg/constants.py:9` dan README menyebut v2.2.4.
- [x] **P3-24** `build/version.txt` berisi `0.9.3` (stale). **Catatan:** artefak Pygbag yang di-.gitignore dan diregenerasi saat build, bukan source; tidak ada aksi repo.
- [x] **P3-25** Versi Python tidak konsisten: README intro "3.10+", instruksi install "3.12+", CI 3.11, AGENTS.md "3.10+".
- [x] **P3-26** Klaim README yang belum sesuai implementasi: "snow slows movement", "fast travel via waypoints", "mutually exclusive alliance quests" (tidak bisa diakses in-game), "depth-scaling dungeon difficulty", "any town NPC spreads rumors" (NPC generik tidak punya dialog).
- [x] **P3-27** Klaim "420/420 tests passing" hanya benar dengan bootstrap aset; perintah standar gagal.

---

## 6. Rekomendasi Urutan Pengerjaan (Batch)

| Batch | Isi | Estimasi | Risiko |
|---|---|---|---|
| **Batch 1** | P0-1, P0-2, P3-18 (CI) | 15–30 menit | Rendah |
| **Batch 2** | P1-1 s/d P1-7 (save, reset, loot, cuaca, enemy lifecycle, crypt) | 2–3 jam | Sedang |
| **Batch 3** | P1-8, P1-9, P1-10, P1-12, P1-13, P1-14 + P2-2 s/d P2-5, P2-7, P2-6 (wiring event, notification, fast travel, map cache) | 3–5 jam | Sedang |
| **Batch 3b** | P1-11 Chrono rewind **B'** — wajib setelah Batch 2 | 10–16 jam | Tinggi |
| **Batch 4** | P2-1, P2-8, P2-12 + backlog WASM P2-9 s/d P2-11 | 4–8 jam | Sedang–Tinggi |
| **Batch 5** | P3 refactor besar (pecah file, coverage, lint, performa) | 1–3 hari | Tinggi |

Total realistis untuk "semua": **3–5 hari kerja** yang dipecah menjadi beberapa sesi. Setiap batch wajib menjalankan full test suite + smoke map sebelum lanjut. Chrono **B'** adalah item paling mahal dan paling berisiko; jangan digabung dengan batch lain.

---

## 7. Keputusan Final atas Pertanyaan Terbuka

> Semua pertanyaan dijawab pada 2026-12-18. "Default" berarti mengikuti rekomendasi yang tertulis di opsi pertanyaan. Detail opsi di bawah dipertahankan sebagai arsip.

| ID | Keputusan | Sumber | Item terkait |
|---|---|---|---|
| Q1 | **A** + pengecualian global Q2 — reset total kecuali Mythos, achievements, bestiary | default | P1-3 |
| Q2 | **A** — Achievements & bestiary global lintas-run | user | P1-14 |
| Q3 | **A** — Recall ke `MAP_VILLAGE` | default | P0-1 |
| Q4 | **A** — Tambah `check_interaction_range` + indikator untuk Spore Nest | default | P0-2 |
| Q5 | **A** — Data side-channel di localStorage (WASM) | default | P2-9 |
| Q6 | **B** — Direktori user-data platform untuk build packaged | default | P2-12 |
| Q7 | **A** — Payload EventBus berisi scalar + referensi objek | default | P1-9 |
| Q8 | Ikut rekomendasi: sambungkan yang punya sandingan, hapus yang tidak | user | P2-1 s/d P2-5 |
| Q9 | **B'** — Rewind penuh state simulasi via SaveSystem; global & ephemeral dikecualikan | user | P1-11 |
| Q10 | **A** — Hapus cheat `L` dan key F5/F9 | default | P2-7 |
| Q11 | **A** — `generator_version` di JSON map | default | P1-13 |
| Q12 | Desktop native via `python main.py` prioritas; WASM menyusul | user | P2-9 s/d P2-11 |
| Q13 | **A** — Refactor besar setelah P0–P2 | default | P3-1 |
| Q14 | Gold dan XP hilang permanen (tidak ada recovery) | user | P1-4 |

**Rincian Q8:** disambungkan → dungeon hazards (P2-2), contested chest Valen (P2-3, minimal), `EconomyManager.game_reference` + director `price_mult` (P2-5), alliance quests (P2-1). Dihapus → `npc_attacked` (P2-4), karena NPC tidak bisa diserang.

---

### Arsip opsi: Q1 · Apa yang harus di-reset saat "New Game"?

- **Konteks:** saat ini `start_new_game` me-reset sebagian manager, tetapi meninggalkan scheduler, progression, outpost, conspiracy, epoch, monopoly, dungeon architect, chrono, discovery, waypoint, dan quick slot.
- **Opsi:**
  - A. Reset total kecuali `MythosManager` (warisan lintas-run tetap). *(Rekomendasi)*
  - B. Reset total termasuk Mythos.
  - C. Pertahankan juga achievements/bestiary lintas-run.
- **Rekomendasi:** A, dengan pengecualian global sesuai Q2 (`Mythos`, achievements, bestiary). Sisanya harus bersih.

### Q2 · Apakah achievement & bestiary global lintas slot/run, atau per-save?

- **Konteks:** keduanya punya file side-channel global, tetapi `load_game` mencoba memuatnya dari save slot, dan `start_new_game` me-reset di memori tanpa menghapus file.
- **Opsi:**
  - A. Global lintas-run: hapus dari save payload, jangan reset saat New Game, muat file di startup. *(Rekomendasi)*
  - B. Per-save: simpan di payload, reset saat New Game, hapus file side-channel.
  - C. Hibrida: achievements global, bestiary per-save.
- **Rekomendasi:** satu kebijakan konsisten; jangan campuran seperti sekarang.

### Q3 · Recall `[T]` seharusnya ke mana?

- **Konteks:** kode saat ini ke `"overworld"` (map generik kosong) dan test mengassert itu; README bilang ke Asterra Village.
- **Opsi:** A. `MAP_VILLAGE` pada spawn/waypoint. *(Rekomendasi)* B. Map "overworld" sungguhan yang didesain.
- **Rekomendasi:** A, dan perbaiki test-nya.

### Q4 · `SporeNestSprite`: beri method atau hapus dari loop?

- **Opsi:** A. Tambahkan `check_interaction_range` + indikator prompt seperti altar/leyline. *(Rekomendasi)* B. Hapus dari loop update dan andalkan jarak saat `handle_interaction`.
- **Rekomendasi:** A agar konsisten dengan sprite interaktif lain.

### Q5 · WASM persistence untuk achievements/bestiary/mythos?

- **Opsi:** A. Simpan di localStorage seperti save slot. *(Rekomendasi, data kecil)* B. IndexedDB. C. Biarkan tidak persisten di web.
- **Rekomendasi:** A; bungkus dalam helper storage yang sama dengan save.

### Q6 · Lokasi save di build packaged?

- **Opsi:** A. Tetap di samping executable (sekarang). B. Direktori user-data platform (`~/Library/Application Support/...`, `%APPDATA%`, `$XDG_DATA_HOME`). *(Rekomendasi)*
- **Alasan:** satufile macOS/PyInstaller bisa read-only; user-data lebih aman dan konvensional.

### Q7 · Kontrak payload EventBus: scalar saja atau objek juga?

- **Konteks:** `enemy_killed` sekarang hanya scalar, sementara subscriber butuh `enemy`, `game`, `player`, `is_boss`.
- **Opsi:**
  - A. Kirim keduanya: scalar fields + referensi objek. *(Rekomendasi)*
  - B. Hanya scalar; setiap subscriber yang butuh objek mencari sendiri.
- **Catatan:** opsi A lebih simpel tetapi membuat event membawa state mutable; dokumentasikan kontraknya di `rpg/events.py`.

### Q8 · Fitur mati: dihapus atau disambungkan?

Daftar: dungeon hazards, contested chest Valen, alliance quests, `npc_attacked`, director `price_mult`, F5/F9 quick save/load.

- **Opsi per item:** A. Sambungkan. B. Hapus kode + data + test terkait.
- **Rekomendasi:** sambungkan yang sudah diiklankan di README (alliance quests, hazards jika diklaim), hapus sisanya yang tidak punya jalur desain.

### Q9 · Chrono rewind harus memulihkan apa saja?

- **Konteks:** saat ini XP tidak terpulihkan, equipment gagal, world flags no-op.
- **Opsi:** A. XP, equipment, posisi (`pos`/`hitbox`/`rect`). *(Rekomendasi)* B. A + seluruh manager (inventory, quests, world flags). C. Batasi ke posisi + HP saja.
- **Keputusan: B'** — rewind penuh state simulasi via SaveSystem, mengecualikan state global (achievements/bestiary/mythos) dan ephemeral (particle/projectile/panel UI). Implementasi detail ada di P1-11.

### Q10 · Debug cheat `[L]` dan key F5/F9?

- **Opsi:** A. Hapus `[L]`, hapus F5/F9 dari settings/input. *(Rekomendasi)* B. Gate `[L]` di balik debug overlay (F9–F11), implementasikan quick save/load. C. Biarkan.

### Q11 · Cache map: regenerasi otomatis atau commit map hasil generate?

- **Opsi:** A. Tulis `generator_version`/hash di JSON dan regenerasi otomatis saat beda. *(Rekomendasi)* B. Commit map final ke repo dan jadikan data yang bisa dimodifikasi.
- **Rekomendasi:** A untuk konsistensi dev/build/WASM; B jika map ingin dijadikan konten statis.

### Q12 · Target platform prioritas?

- **Opsi:** A. Desktop native. B. WASM/browser. C. Keduanya sama penting. *(Rekomendasi)*
- **Alasan:** beberapa perbaikan (SCALED fullscreen, file persistence, storage location) bergantung pada prioritas ini.

### Q13 · Apakah refactor besar `ui.py`/`world.py`/`enemy.py`/`game.py` masuk scope?

- **Opsi:** A. Ya, setelah semua bug P0–P2. B. Hanya jika ada fitur baru. C. Tidak, cukup tambah test.
- **Rekomendasi:** A dipecah per modul dengan test yang sudah ada sebagai jaring pengaman; jangan digabung dengan perbaikan bug.

### Q14 · Gold saat mati: bisa dipulihkan atau hilang permanen?

- **Konteks:** docstring mengatakan gold dijatuhkan di lokasi mati, tetapi implementasinya menjatuhkan material "Gold Coins" yang tidak menambah gold.
- **Opsi:** A. Gold pile yang benar-benar menambah `player.gold` saat diambil. *(Rekomendasi)* B. Hilang permanen dan perbarui docstring/UI.
- **Keputusan:** gold dan XP hilang **permanen** (B untuk gold, dan XP tidak dipulihkan). Drop `Gold Coins` dihapus, docstring/UI diperbarui. Detail di P1-4.

---

## 8. Definition of Done

- [x] Semua P0 dan P1 ditutup dengan test regresi baru.
- [x] Smoke test `load_map` semua map + `update()` + `draw()` ada di suite.
- [x] Full test suite lulus dengan perintah standar (tanpa bootstrap manual) atau CI menjalankan bootstrap resmi.
- [x] Save/load roundtrip memulihkan posisi, XP, dan seluruh manager.
- [x] Chrono snapshot/rewind **B'** lulus round-trip payload test dan tidak merusak state global.
- [x] New Game bersih dari state run sebelumnya, tetapi achievements/bestiary/Mythos global tetap utuh.
- [x] Bestiary dan achievements dimuat saat startup dari sumber globalnya.
- [x] Penalti kematian (gold & XP) permanen dan konsisten antara docstring, UI, dan implementasi.
- [x] Tidak ada toast yang hilang karena dua NotificationManager.
- [x] Target desktop terverifikasi dengan `python main.py`; backlog WASM dicatat terpisah.
- [x] Setiap batch memperbarui `GAME_VERSION`, `update_logs.md`, `README.md`, dan `handover.md` sesuai protokol rilis di `AGENTS.md`.

---

## 9. Batch 5 (P3) — Pemecahan per Modul

Batch 5 dikerjakan satu modul per commit, berurutan dari risiko terendah. Setiap modul wajib lulus full test suite + smoke map sebelum lanjut.

| Modul | Isi | Risiko | Status |
|---|---|---|---|
| **5.1 Hygiene & Data Integrity** | P3-2 unused imports, P3-3 key duplikat `ITEM_DATABASE`, P3-4 satu implementasi sorting, P3-9 helper mati `math_sin`, P3-23..27 sinkronisasi dokumentasi | Rendah | [x] v2.2.10 |
| **5.2 Error Handling & EventBus** | P3-5 audit 59 `except Exception` (log, bukan `pass`), P3-6 EventBus logging + strict mode untuk test, P3-7 `Inventory.add_item` atomik, P3-8 atribut `getattr` yang tidak pernah di-set | Sedang | [x] v2.2.11 |
| **5.3 Performance: Render & Particles** | P3-11 cache surface partikel cuaca, P3-12 cache surface sprite world, P3-13 cache fade `DamageNumber`, P3-14 cache font indicator, P3-15 yield saat generation `init_assets`, P3-16 `end_sample` profiling; benchmark sebelum/sesudah | Sedang | [x] v2.2.12 |
| **5.4 Test Infrastructure & Tooling** | P3-10 konfigurasi lint/format/coverage, P3-19 isolasi test per modul, P3-20 kurangi mock divergence, P3-22 ukur coverage | Sedang | [x] v2.2.13 |
| **5.5 Pecah `ui.py`** | P3-1 untuk `ui.py` (4153 baris) | Tinggi | [x] v2.2.14 |
| **5.6 Pecah `world.py`** | P3-1 untuk `world.py` (1487 baris) | Tinggi | [x] v2.2.15 |
| **5.7 Pecah `enemy.py`** | P3-1 untuk `enemy.py` (1598 baris) | Tinggi | [x] v2.2.16 |
| **5.8 Pecah `game.py`** | P3-1 untuk `game.py` (1414 baris) | Tinggi | [x] v2.2.17 |

**Entry criteria Modul 5.1:** `pyflakes rpg main.py` = 55 temuan; `sort_inventory` tanpa pemakai; `math_sin` terdefinisi 3x dan hanya dipakai di `ai.py`; key `Luminescent Spore` didefinisikan 2x.

---

## 10. Backlog Verifikasi WASM (Belum Bisa Diverifikasi Headless)

Target utama tetap desktop (`python main.py`, terverifikasi boot dan exit bersih). Item berikut sudah diimplementasikan tetapi wajib diuji manual di browser pada sesi WASM berikutnya:

1. Build: `python -m pygbag --disable-sound-format-error .`, buka `http://localhost:8000/`.
2. Persistensi localStorage setelah reload: save slot, achievements, bestiary, Mythos history, dan settings.
3. Toggle fullscreen tanpa `pygame.SCALED`.
4. Pelaporan gagal save saat localStorage penuh atau private mode.
5. First-run asset generation tidak membekukan halaman (yield di `init_assets`).
6. Regenerasi cache map di virtual filesystem.
7. Input mouse/keyboard dan audio di canvas browser.

---

## 11. Tindak Lanjut Review Mandiri (R1–R10)

| ID | Temuan review | Status |
|---|---|---|
| R1 | `BountyManager` tidak di-reset dan tidak dipersist | [x] `reset()` + save schema v10 + test |
| R2 | Emergent quest hilang saat load | [x] definisi quest dinamis dipersist + state generator + test |
| R3 | Path dokumentasi basi setelah pemecahan file | [x] `handover.md` dan `AGENTS.md` diperbarui |
| R4 | Audit P3-5/P3-20 dangkal | [x] lihat lampiran audit di bawah |
| R5 | Coverage tanpa ambang minimum | [x] `fail_under = 55` di `pyproject.toml` |
| R6 | Perintah test resmi belum didokumentasikan | [x] bagian "Testing" di README |
| R7 | Verifikasi interaktif/WASM/PyInstaller | [~] PyInstaller diverifikasi; WASM & interaktif tetap backlog §10 |
| R8 | File test integrasi monolit | [x] dipecah: `test_integration_full_simulation.py` (496) + `test_regression_batches.py` (605) |
| R9 | Ukuran save membesar karena snapshot Chrono | [x] test batas 512 KB |
| R10 | Perubahan settings hilang saat QUIT | [x] persist di event QUIT + `finally` `main.py` + test |

### Lampiran Audit R4

**Audit `except Exception` (`rpg/`):** 61 handler setelah pemecahan paket. Setelah `rpg/fonts.py` diberi log, tidak ada handler yang benar-benar silent: semuanya berisi log, `raise`, `return` eksplisit, atau fallback yang terdokumentasi. Tiga `except: pass` lama sudah diganti log pada v2.2.11.

**Audit `hasattr` terhadap API yang tidak pernah didefinisikan:** ditemukan 7 nama. Yang diperbaiki:
- `add_exp` → `gain_xp` (`rpg/dungeon_architect.py:450`) — XP capture beast sebelumnya tidak pernah diberikan.
- `gain_gold` → `add_gold` (`rpg/outpost.py`) — cabang event mati; gold tetap diterima lewat fallback `player.gold +=`, tetapi event `gold_gained` tidak ter-emit. **Koreksi:** klaim awal "tidak pernah masuk ke player" keliru.
- `apply_stagger` → `take_poise_damage` (`rpg/pacts.py:577`) — stagger Earthshatter Quake tidak pernah terjadi.
- `titles` → ditambahkan ke `Player` (`rpg/player.py`) — gelar "Crypt Sovereign" sebelumnya tidak pernah diberikan.
- `heal` → cabang mati dihapus; fallback HP restore sudah benar (`rpg/pacts.py`).
- `kill` dan `__class__` → valid (warisan pygame/builtin).
- `status_effects` → dibiarkan sebagai guard defensif; Player memakai `elemental_statuses`.

**Drift mock yang tersisa:** beberapa `MockGame`/`MockPlayer` memang double yang disederhanakan (mis. `MockGame` tidak meniru seluruh API `Game`, `MockWorldManager` punya state minimal). Ini tidak dihapus karena test tersebut menguji unit terisolasi, tetapi mock baru sebaiknya menyalin API kelas asli, bukan mengarang API fiktif.

### Tindak Lanjut Review #2 (RR1–RR8)

| ID | Temuan | Status |
|---|---|---|
| RR1 | `player.titles` ditulis tetapi tidak dibaca/dipersist | [x] ditampilkan di Character panel + disimpan di save |
| RR2 | Test tidak hermetic terhadap file global di `saves/` | [x] path side-channel dialihkan ke direktori sementara saat import `tests` |
| RR3 | Coverage rendah di area hasil refactor (`ui/panels`, `game/input`) | [x] 6 test input-driven untuk `process_events` |
| RR4 | `fail_under` belum diverifikasi | [x] `coverage` terpasang; branch coverage terukur **57%**, floor 55 valid |
| RR5 | `AGENTS.md` untracked | [x] di-commit bersama batch ini |
| RR6 | Spec standalone membuka console dan tanpa icon | [x] `console=False` + `assets/icon.png`; CI memakai `--windowed --icon`. Build sukses; boot headless hanya terverifikasi untuk varian console karena windowed binary menunggu window server |
| RR7 | R7 parsial | [~] jalur input interaktif kini dites otomatis; verifikasi browser WASM tetap backlog §10 |
| RR8 | Catatan kecil (double persist, guard mati) | [x] persist ganda di QUIT dihapus; cabang `status_effects` mati dihapus |

### Review #3 (T1–T8)

| ID | Temuan | Status |
|---|---|---|
| T1 | Proses windowed binary tertinggal berjalan | [x] dihentikan |
| T2 | Pillow tidak ada di dev dependencies padahal icon PNG dipakai | [x] `pillow>=10.0` |
| T3 | `AGENTS.md` basi (test bootstrap, pytest, syntax check, aturan commit) | [x] diperbarui |
| T4 | Boot binary windowed belum terverifikasi | [~] build sukses; butuh desktop nyata |
| T5 | Event queue tidak dibersihkan antar input test | [x] `pygame.event.clear()` di `setUp` |
| T6 | Slot save masih menulis ke `saves/` repo saat test | [x] `get_save_file_path` dialihkan ke direktori temp |
| T7 | Baris gelar bisa overflow di Character panel | [x] dipotong dengan ellipsis |
| T8 | Verifikasi WASM di browser | [~] backlog manual §10 |

### Review #4 (F1–F7, final whole-codebase sweep)

| ID | Temuan | Status |
|---|---|---|
| F1 | Quest Envoy tidak bisa diselesaikan (kill target salah + tidak ada spawn di Ruins) | [x] kill_type `shadow_assassin`, target quest diselaraskan, 3 assassin spawn saat quest aktif + test |
| F2 | `STATE_VICTORY` tidak pernah di-set | [x] penyelesaian main quest memicu Victory + test |
| F3 | `is_elite` tidak pernah di-set | [x] class attribute pada boss/mini-boss/Nemesis + test |
| F4 | `is_nemesis` tidak pernah di-set | [x] class attribute pada `NemesisCaptainEnemy` + test |
| F5 | Cabang `gain_gold` mati di caravan | [x] memakai `add_gold` (fallback gold tetap ada) |
| F6 | `is_alive` no-op di pacts | [x] memakai `hp` |
| F7 | Asset sprite fiktif (`bandit`, `aeon_sentinel`, `chrono_doppelganger`) → `KeyError` saat enemy langka di-spawn | [x] asset valid + fallback aman + test |
