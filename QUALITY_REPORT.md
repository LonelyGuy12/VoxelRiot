# VoxelRiot 2.0 Quality Inspection Report

## Baseline Episode Audit (`output/baseline/`)
- Artifact: `output/baseline/baseline_classroom.mp4`
- Reference Frame: `output/baseline/baseline_frame.png`
- Visual Evaluation Summary:
  - Characters render cleanly without missing geometry, but rely on sharp primitive boxes and minimal facial complexity (no visemes, eyebrows, pupils, or outfit layering).
  - Classroom scene has desks and blackboard props, but lacks window light shafts, posters, ceiling fixtures, SSAO depth grounding, and rim lighting contrast.
  - Camera composition and transitions work deterministically, but lack comedic push-ins, whip pans, rule-of-thirds offsets, and animated listener reaction tracks.

## Scoring Rubric (100 Points)
- Story Quality: 20 pts
- Comedy & Dialogue: 15 pts
- Character Animation: 15 pts
- Facial Expressions & Lip-Sync: 10 pts
- Environment Quality: 10 pts
- Lighting & Rendering: 10 pts
- Camera Direction: 10 pts
- Audio & Editing: 10 pts
- Thresholds: `< 70` Reject | `70-84` Targeted Revision | `>= 85` Eligible for Publication (subject to mandatory safety, technical, and policy gates).

## VoxelRiot 3.0 Showcase Episode QA (`output/demos/wifi_router_v3_demo.mp4`)

- **Episode:** *"The Kid Who Accidentally Became a Human Wi-Fi Router"* (`wifi_router_v3`)
- **Automated Verdict (`output/demos/wifi_router_v3_report.json`):** **`approve`** — Heuristic Score: **`98.0 / 100`** (`54 / 54` shots passed mid-frame and end-boundary checks, `0` flagged shots after selective repair)
- **Media Spec (`ffprobe`):** `720 × 960` (`DAR 3:4` unstretched crop from native `1080×1920` Metal Movie Maker), `30 FPS`, H.264 / AAC `44100 Hz` Stereo, `133.60s` duration, `14,981,013` bytes (`~14.3 MB`)

### Measured Reference Benchmark vs. VoxelRiot 3.0 Comparison

| Metric | Reference (`Glow Up Dad💡.mp4`) | VoxelRiot 3.0 (`wifi_router_v3_demo.mp4`) | Assessment |
|---|---|---|---|
| Duration / Scenes / Shots | `142.13s` / Multi-location / `125` detected shots | `133.60s` / `5` scenes / `54` compiled shots (`62` detected cuts) | Strong narrative pacing across 5 locations |
| Shot Duration (Median / Mean / Max) | `1.03s` / `1.14s` / `3.28s` | `2.30s` / `2.12s` / `4.67s` | ~2x slower than 60 FPS reference; eliminates stale 10s+ static holds |
| Frame Rate / Resolution | `60 FPS` / `720 × 960` (`3:4`) | `30 FPS` / `720 × 960` (`3:4`) | Preset supports `reference_60` (`60 FPS`) when longer render time is desired |
| Image Mean Luma / Contrast Std | `93.3` / `54.8` | `137.4` / `78.8` (`mean_luma=137.96` per QA mid-frames) | Brighter daytime kitchen/auditorium exposure; clear foreground separation |
| HSV Color Saturation | `113.8` | `131.3` | Vibrant stylized cartoon palette matching Roblox-inspired craft |
| Audio Loudness (`volumedetect`) | Mean `-17.1 dB` / Max `-3.6 dB` | Mean `-18.4 dB` / Max `-2.9 dB` | Clean broadcast headroom without clipping |

### Inspected Frame Evaluation & Resolved Defects
1. ** Kitchen Opener (`v3_wifi_router_v3_frame_01.png`–`03.png`):** Crisp green shaker cabinets with brass pulls, red curtains, wood-slat backsplash, textured hoodie seams/straps/laces, curved eyes/mouths, `Wi-Fi` yellow highlight badge (`RefBadge`), and Mia close-up with asymmetric skeptical brows and slim half-frame glasses (`starts`, `airplane`).
2. **Resolved Inter-Shot Black Fade Pulse:** Movie Maker runs previously applied `0.24s`/`0.28s` edge black fades on every single `2.4s` isolated shot render. Setting `skip_edge_fades: true` on hard-cut shots eliminated boundary darkening (`0` black-frame flags across all `54` shots).
3. **Resolved Corridor Camera Blowout (`v3_wifi_router_v3_frame_04.png`):** Initial inspection at `t=42.0s` (`shot_006_b`, `push_in` two-shot in `school_corridor`) caught white ceiling/back-wall camera clipping behind the characters. Adding an open-stage `+Z` corridor camera guard in `camera_director.gd` and selectively re-rendering only the `12` affected `two_shot` / `push_in` shots (`81.44s` total, reusing `42` cached shots) restored clean two-character framing with visible locker/ceiling depth and `lagging!` highlight box.
4. **Power-Up & Auditorium Climax (`v3_wifi_router_v3_frame_05.png`–`07.png`):** Verified glowing translucent cyber transformation (`unlock`), filled school auditorium stage with seated GPU crowd NPCs, confetti, diamond rug, 8-point star backdrop, and closing suburban street beat (`v3_wifi_router_v3_frame_suburb.png`) showing expressive exhausted half-lidded eyes (`shuffled`).
5. **Known Subtle Remaining Tradeoff:** In aggressive tight `push_in` shots (`v3_wifi_router_v3_frame_04.png`), the fixed `MarginV=0.355 * h` caption band sits slightly higher across Benny's mouth/lower face compared to standard medium/close shots (`v3_wifi_router_v3_frame_suburb.png`, `frame_01`), an acceptable trade-off under locked mid-lower safe coordinates documented for dynamic vertical offset tuning in V3.1.
