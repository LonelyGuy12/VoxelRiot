# VoxelRiot 3.0 — Reference Benchmark Analysis

> **Benchmark Subject:** `references/Glow Up Dad💡.mp4`  
> **Policy Statement:** This document records technical metrics and artistic-direction principles observed from the local reference benchmark purely to guide VoxelRiot's visual, timing, subtitle, and staging standards. VoxelRiot **must not** copy any storyline, character likeness, texture file, audio recording, or video segment from the reference. All VoxelRiot assets, voices, scripts, and sounds are 100% original and procedurally generated or explicitly CC0/Apache/MIT-licensed.

---

## 1. Measured Technical & Signal Properties (FFprobe / FFmpeg / NumPy / PIL)

The following values were measured directly from `references/Glow Up Dad💡.mp4` and the 71 frames sampled at `0.5 FPS` (`ref_001.jpg`–`ref_071.jpg`) under `output/reference_analysis/`:

| Metric | Measured Value |
|---|---|
| Container / Video Codec | MP4 / H.264 Main (`avc1`), YUV420p (`bt709`) |
| Resolution & Aspect Ratio | `720 × 960` (`DAR 3:4`, `SAR 1:1`) |
| Frame Rate | `60.00 FPS` |
| Duration | `142.13 s` (~2 min 22 s) |
| File Size | `31,013,381` bytes (`~29.6 MB`) |
| Audio Stream | AAC Stereo, `44100 Hz` |
| Audio Loudness (`volumedetect`) | Mean: `-17.1 dB`, Max peak: `-3.6 dB` |
| Image Luminance (`0–255`, 71 frames) | Mean luma: `93.3` |
| Image Contrast (`luma std`, 71 frames) | Mean std: `54.8` |
| HSV Color Saturation (`0–255`, 71 frames) | Mean saturation: `113.8` |
| Detected Shot Cuts (`select='gt(scene,0.22)'` deduplicated `>= 0.45s`) | `124` cuts (`125` distinct shots) |
| Shot Duration Distribution | Min `0.45s` · **Median `1.03s`** · **Mean `1.14s`** · Max `3.28s` |

### Key Measured Takeaways for VoxelRiot 3.0
1. **Editing Velocity:** No camera framing lingers idly. The median shot duration is **~1.03 seconds** and even extended beats top out around **~3.3 seconds** before shifting angle, reaction, prop close-up, or location.
2. **Vibrant Stylized Palette:** Moderate-to-high saturation (`113.8 / 255`) with controlled luminance (`93.3`) ensures vivid costume colors, glowing props, and readable facial lines without harsh whiteout bloom or murky low-contrast corners.
3. **Clean Audio Headroom:** Peaks sit around `-3.6 dB` (no `0.0 dB` clipping), giving clear voice presence above stings and background beds.

---

## 2. Qualitative Artistic & Staging Observations (Inspected Frames)

Inspected directly across `ref_001`, `ref_002`, `ref_006`, `ref_010`, `ref_011`, `ref_016`, `ref_024`, `ref_030`, `ref_031`, `ref_036`, `ref_045`, `ref_055`, and `ref_066`:

### A. Blocky Avatar Proportions & Textured Clothing (`ref_002`, `ref_010`, `ref_011`, `ref_030`, `ref_045`)
- **Crisp R6/R15 Silhouettes:** Characters retain classic chunky blocky shoulders, hands, and shoes with subtle beveling rather than trying to become realistic humans.
- **2D Cloth Textures Carry Surface Richness:** Clothing isn't flat hex colors. Hoodies show soft folded sleeve creases (`ref_010`, `ref_045`), denim jackets have seam lines, pockets, zippers, and cuffs (`ref_011`), caps bear stylized front patch emblems (`ref_010`, `ref_030`), trousers show drawstring/seam highlights (`ref_002`, `ref_045`), and sneakers feature crisp horizontal lace stripes (`ref_011`, `ref_055`).
- **3D Layered Hair & Accessories:** Tufted multi-blade fringes (`ref_010`, `ref_030`, `ref_045`), parted messy locks + glasses + thick curved mustache (`ref_001`, `ref_002`), pigtails, buns, and fitted beanies/caps (`ref_011`, `ref_055`).

### B. Readable 2D Cartoon Faces (`ref_010`, `ref_011`, `ref_024`, `ref_030`, `ref_045`, `ref_066`)
- Rather than complex morph-target human lips, expressions use **high-contrast bold comic linework** directly on the front face plane:
  - Tall vertical oval eyes (often with a crisp upper white specular catchlight dot in intense/surprised beats as in `ref_011`, `ref_066`).
  - Simple bold mouth decals (`U` smile in `ref_045`, curved closed eyes + crisp `O` mouth in `ref_010`, tight thin line in `ref_030`, surprised oval mouth + arched brows in `ref_066`, glowing sharp toothy crescent grin inside pitch-black shadow mode in `ref_016`/`ref_024`/`ref_055`).
- Readability holds completely even at mobile thumbnail scale or wide auditorium shots.

### C. Supernatural Transformations & Layered VFX (`ref_001`, `ref_002`, `ref_016`, `ref_024`, `ref_031`, `ref_055`)
- **Two Signature Transform Archetypes:**
  1. **Shadow Silhouette:** Complete matte-black body override (`ref_016`, `ref_024`, `ref_055`) contrasted with pure unlit white eyes + wide mischievous grin so tension and comedy read instantly.
  2. **Radiant / Electric Power-Up:** Saturated glowing body emission (`ref_001`, `ref_002`) layered inside a multi-part VFX rig: vertical light pillar beams, spiky star-burst radial backdrop, thick jagged 3D lightning bolts, radiating dark ground cracks, and orbiting cuboid debris chunks.
- **Small Punctuation VFX:** 4-pointed comic star sparkle highlights (`ref_031`) and flying props (e.g., striped popcorn bucket `ref_011`, yellow glow cards `ref_045`, red/teal lawnmowers `ref_066`, toy prop plane `ref_006`).

### D. Inhabited Environments & Crowd Depth (`ref_006`, `ref_016`, `ref_030`, `ref_036`, `ref_055`, `ref_066`)
- **Complete Story Sets:**
  - *Suburban Exterior / Night (`ref_006`, `ref_016`, `ref_066`):* Siding lines, window mullion grids illuminated warm amber inside, gable circular vents, porch columns, picket fences, curb + paved street, parked SUVs/vans with wheel rims, storefront brick (`PIZZ...`), carved pumpkins, streetlights, blocky foliage, moon + subtle starfield.
  - *Kitchen Interior (`ref_030`, `ref_031`):* Vertical wood-toned wallpaper + diamond border trim, ceiling beams with recessed lights, tiled floor runner rug, shaker cabinets with brass pulls, subway-tile backsplash, red wall clock, hanging window curtains, lasagna tray, and readable kid-drawn poster props on the island.
  - *Auditorium & Stage (`ref_011`, `ref_036`, `ref_055`):* Steel overhead ceiling trusses, rear booth windows, stud-trimmed theater curtains, red diamond-patterned stage carpet, giant star stage backdrop, and **dozens of seated background NPCs** sharing stylized outfits/accessories to create real scale.

### E. Narration-Synced Subtitle Grammar (All Inspected Frames)
- **Centered Lower-Mid Zone:** Virtually every inspected frame places subtitles right at **`~57–63%` from top** horizontally centered (`x = 50%`), leaving character heads in the top third (`~22–45%`) completely unobstructed while staying safely clear of bottom mobile UI overlays.
- **Chunk Size:** `1` to `3` short words at a time (`"to"`, `"halloween"`, `"he"`, `"night"`, `"you"`, `"by"`, `"glowed"`, `"the"`), advancing rapidly in tight lockstep with spoken narration.
- **Styling:** Heavy rounded bold sans-serif white fill with a thick black border stroke (`outline >= 4px`) plus optional accent highlight boxes for comedic punchwords or numbers.

---

## 3. Technical Gap Mapping: VoxelRiot 2.0 → VoxelRiot 3.0

| Area | VoxelRiot 2.0 State | VoxelRiot 3.0 Target Architecture |
|---|---|---|
| **Characters & Rigs** | Beveled primitives with vertex colors (`character_rig.gd`), 3D box mouths/eyebrows | **Procedural R15-articulated rig** + Pillow-generated clothing albedo/fold/seam textures (`textures.py`), modular hoodies/jackets/tees/caps/glasses/shoes, and crisp **transparent 2D comic decal `FaceRig`** (`15+` expressions + visemes, disabled during external narration) |
| **Transformations** | None (only simple tint/flash) | Full **`TransformationController`** supporting `14` states (`shadow_silhouette`, `glowing_body`, `electrified`, `giant`, `miniature`, `ghost`, `robot`, `fire`, `ice`, `energy`, `costume`, `dirt_damage`, `invisible`, `magic`) preserving character hair/identity when needed |
| **Assets & Textures** | Only runtime GDScript meshes, empty `assets/` texture sets | **`voxelriot/assets/` Procedural Asset Factory** + `assets/manifest.json` caching 2D clothing, wood/wallpaper/tile skins, face decals, props, and license registry |
| **Environments** | 2 hero rooms + 13 basic stubs | **29+ deterministic inhabited environments** (`suburban_exterior`, `kitchen`, `school_auditorium`, `theater_stage`, `neighborhood_street`, `classroom`, `bedroom`, etc.) with persistent room seeds + prop interaction anchors |
| **Background Crowds, Vehicles, Animals** | None | **GPU-friendly Crowd Simulator** (seated/standing/cheering/clapping/shocked NPCs), **5 blocky vehicles**, **3 blocky animals** |
| **VFX** | 5 basic particle bursts | **20+ VFX registry** (vertical light beam, spiky comic radial burst, jagged lightning arcs, ground cracks, flying debris, energy aura, 4-point star sparkles, shockwave rings, speed lines, safe strobing blackouts/flashes) |
| **Story & Timeline** | 15–45s flat dialogue timelines | **90–150s Narration + Visual Reenactment Pipeline** (`StoryBible` continuity + hierarchical `Episode -> Scene -> Shot -> Tracks` Schema `3.0` + Asset-Gap Resolver) |
| **Pacing & Rendering** | Single monolithic `main.gd` render per episode | **Shot-Level Compiler & Cache (`shot_renderer.py`)** targeting ~1.5–4s expressive cuts, **3:4 (`720x960@60`) Reference preset & 9:16 Shorts framing adaptation** without stretching, and single-shot targeted re-rendering |
| **Subtitles** | Bottom/upper-third colored speaker labels | **Reference-Style Centered Mid-Lower ASS Captions** (heavy sans-serif white + thick stroke, 1–3 word bursts, optional yellow emphasis box) |
| **Quality Assurance** | Whole-episode score check | **Reference-Aware Shot Visual Supervisor** validating character visibility, composition, VFX alignment, lighting, continuity, and per-shot targeted repairs |
