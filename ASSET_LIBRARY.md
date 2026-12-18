# VoxelRiot 3.0 Asset Library

All assets are 100% original, procedurally generated locally at zero additional cost (`₹0`), and indexed in [`assets/manifest.json`](assets/manifest.json) with explicit `CC0-1.0 / Original VoxelRiot Procedural` licensing.

## 1. Procedural Texture Factory (`voxelriot/assets/textures.py`)

Generated and cached under `assets/textures/`:

- **2D Transparent Cartoon Face Decals (`assets/textures/faces/`, 512×256 & 512×512 RGBA):**
  - **12 Eye Sheets:** `neutral`, `bright`, `wide`, `angry`, `squint`, `happy`, `wince`, `blink`, `exhausted`, `blank`, `stars`, `glow_white` (radiant white for shadow/powered transforms).
  - **7 Eyebrow Sheets:** `neutral`, `raised`, `furrowed`, `worried`, `skeptical`, `shocked`, `none`.
  - **23 Mouth & Viseme Sheets:** `neutral`, `happy`, `laughing`, `angry`, `shocked`, `scared`, `confused`, `embarrassed`, `sad`, `crying`, `suspicious`, `smug`, `exhausted`, `blank`, `exaggerated_comedy`, `shadow_grin` (for `shadow_silhouette`), plus speech-only `viseme_AA`, `viseme_EE`, `viseme_OO`, `viseme_FV`, `viseme_L`, `viseme_M`, `viseme_rest`.
  - **7 Face FX Overlays:** `none`, `blush`, `tears`, `sweatdrop`, `gloom`, `blush_tears`, `mustache`.
- **Modular Clothing, Pants & Sneakers (`assets/textures/outfits/`):**
  - **31 Outfit Presets** spanning `hoodie`, `jacket`, `suit`, `tshirt`, `apron`, `lab_coat`, `glitch_tech`, `police`, `chef`, and `wifi_tee` (each pairing a front chest decal panel with seamless woven cloth tiles).
  - **6 Trouser Skins:** `denim_blue`, `denim_slate`, `formal_black`, `jeans_dark`, `khaki_tan`, `plum_skirt`.
  - **5 Striped Sneaker Skins:** `red`, `brown`, `slate`, `blue`, `white`.
- **Environment & Set Textures (`assets/textures/env/`):**
  - `wood_planks_warm`, `wallpaper_diamond_tan`, `wallpaper_classroom_mint`, `tile_subway_white`, `carpet_auditorium_red`, `siding_suburban_tan`, `brick_storefront_red`, `asphalt_road`, `grass_stylized`, `blackboard_chalk`, `poster_science`, `poster_wifi_warning`, `poster_comedy_show`, `cap_patch_vr`.

## 2. Modular Character Assets (`config/characters.yaml`, `godot/scripts/character_rig.gd`)

- **10 Persistent Named Characters:** `benny`, `bob`, `mia`, `mr_block`, `glitch`, `maya`, `leo`, `coach_brick`, `principal_cube`, `ms_pixel`.
- **15 Procedural Hairstyles:** `messy_tuft`, `spiky_crop`, `sleek_bob`, `flat_top_gray`, `voxel_crown`, `side_part_dad`, `pigtails`, `high_bun`, `curly_fro`, `emo_bangs`, `ponytail`, `buzz_fade`, `wavy_surfer`, `twin_braids`, `bald_gleam`.
- **20 Modular Accessories:** `backpack_strap`, `red_tie`, `red_sneakers`, `round_glasses`, `sunglasses`, `neon_visor`, `mustache`, `backward_cap`, `forward_cap`, `beanie`, `top_hat`, `wizard_hat`, `wifi_antenna`, `cape`, `headphones`, `bowtie`, `lab_goggles`, `gold_chain`, `shoulder_badge`, `halo_ring`.
- **14 Character Transformations (`godot/scripts/transformation_controller.gd`):** `shadow_silhouette`, `glowing_body`, `electrified`, `giant`, `miniature`, `ghost`, `robot`, `fire_powered`, `ice_powered`, `energy_powered`, `costume_swap`, `dirt_damage`, `invisible`, `magic_sparkle`.

## 3. Props, Vehicles, Animals & Environments

- **18 Interactive Props (`PROP_CATALOG`):** `phone`, `book`, `homework_paper`, `microphone`, `sandwich`, `pizza_box`, `lasagna_tray`, `cardboard_box`, `wifi_router`, `tablet`, `popcorn_bucket`, `glow_card`, `trophy`, `flashlight`, `soda_can`, `notebook`, `lawnmower`, `backpack_prop`.
- **6 Blocky Vehicles:** `car`, `van`, `truck`, `bus`, `police_car`, `emergency_ambulance`.
- **3 Blocky Animals:** `cat`, `dog`, `bird`.
- **29+ Seeded Environments:** Residential (7), Education (6), Commercial (5), Outdoor (5), Special (6+), plus legacy aliases.

## 4. Optional Blender Asset Integration (`voxelriot/assets/blender_export.py`)

When Blender is installed on the host, `export_optional_blender_assets()` exports beveled glTF `.glb` geometry procedurally; on systems without Blender (such as the current macOS build host), VoxelRiot automatically uses `MeshDataTool` beveled meshes + `ProceduralTextureFactory` with zero feature loss.
