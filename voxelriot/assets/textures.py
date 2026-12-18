"""Procedural high-resolution 2D texture factory using Pillow + NumPy.

Generates commercially original, crisp stylized clothing panels, woven fabrics,
beveled sneaker patterns, environment materials, classroom/bedroom posters, and
transparent layered 2D cartoon face decal sheets (eyes, brows, mouths, visemes,
and comic FX) cached locally in `assets/textures/`.
"""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Iterable

import numpy as np
from PIL import Image, ImageDraw, ImageFont


def _hex_rgb(hex_color: str) -> tuple[int, int, int]:
    cleaned = hex_color.strip().lstrip("#")
    if len(cleaned) != 6:
        return (59, 130, 246)
    return (int(cleaned[0:2], 16), int(cleaned[2:4], 16), int(cleaned[4:6], 16))


def _shade(rgb: tuple[int, int, int], factor: float) -> tuple[int, int, int]:
    return tuple(max(0, min(255, int(round(c * factor)))) for c in rgb)  # type: ignore[return-value]


def _blend(c1: tuple[int, int, int], c2: tuple[int, int, int], t: float) -> tuple[int, int, int]:
    return tuple(int(round(a + (b - a) * t)) for a, b in zip(c1, c2))  # type: ignore[return-value]


OUTFIT_PRESETS: dict[str, dict[str, str]] = {
    "hoodie_blue": {"style": "hoodie", "base": "#2563EB", "accent": "#60A5FA"},
    "hoodie_lime": {"style": "hoodie", "base": "#16A34A", "accent": "#4ADE80"},
    "hoodie_lavender": {"style": "hoodie", "base": "#9333EA", "accent": "#E879F9"},
    "hoodie_red": {"style": "hoodie", "base": "#DC2626", "accent": "#FCA5A5"},
    "hoodie_charcoal": {"style": "hoodie", "base": "#334155", "accent": "#94A3B8"},
    "hoodie_teal": {"style": "hoodie", "base": "#0D9488", "accent": "#5EEAD4"},
    "hoodie_amber": {"style": "hoodie", "base": "#D97706", "accent": "#FCD34D"},
    "hoodie_coral": {"style": "hoodie", "base": "#EA580C", "accent": "#FDBA74"},
    "jacket_yellow": {"style": "jacket", "base": "#EAB308", "accent": "#F8FAFC"},
    "jacket_navy": {"style": "jacket", "base": "#1E3A8A", "accent": "#FBBF24"},
    "jacket_olive": {"style": "jacket", "base": "#4D7C0F", "accent": "#FEF08A"},
    "jacket_crimson": {"style": "jacket", "base": "#B91C1C", "accent": "#F8FAFC"},
    "jacket_orange": {"style": "jacket", "base": "#EA580C", "accent": "#FFEDD5"},
    "jacket_teal": {"style": "jacket", "base": "#0F766E", "accent": "#CCFBF1"},
    "suit_charcoal": {"style": "suit", "base": "#334155", "accent": "#DC2626"},
    "suit_navy": {"style": "suit", "base": "#1E293B", "accent": "#2563EB"},
    "suit_burgundy": {"style": "suit", "base": "#7F1D1D", "accent": "#FBBF24"},
    "suit_plum": {"style": "suit", "base": "#581C87", "accent": "#F472B6"},
    "tshirt_blue": {"style": "tshirt", "base": "#2563EB", "accent": "#F8FAFC"},
    "tshirt_mint": {"style": "tshirt", "base": "#10B981", "accent": "#ECFDF5"},
    "tshirt_pink": {"style": "tshirt", "base": "#EC4899", "accent": "#FDF2F8"},
    "tshirt_gold": {"style": "tshirt", "base": "#F59E0B", "accent": "#1E293B"},
    "tshirt_sky": {"style": "tshirt", "base": "#0284C7", "accent": "#E0F2FE"},
    "apron_teal": {"style": "apron", "base": "#0D9488", "accent": "#F8FAFC"},
    "apron_rose": {"style": "apron", "base": "#E11D48", "accent": "#FFF1F2"},
    "lab_white": {"style": "lab_coat", "base": "#E2E8F0", "accent": "#0284C7"},
    "cyber_cyan": {"style": "glitch_tech", "base": "#0F172A", "accent": "#22D3EE"},
    "cyber_magenta": {"style": "glitch_tech", "base": "#1E1B4B", "accent": "#E879F9"},
    "police_navy": {"style": "police", "base": "#172554", "accent": "#FACC15"},
    "chef_white": {"style": "chef", "base": "#F8FAFC", "accent": "#EF4444"},
    "wifi_spark": {"style": "wifi_tee", "base": "#2563EB", "accent": "#38BDF8"},
}

EYE_VARIANTS = (
    "neutral",
    "bright",
    "wide",
    "angry",
    "squint",
    "happy",
    "wince",
    "blink",
    "exhausted",
    "blank",
    "stars",
    "glow_white",
)

BROW_VARIANTS = (
    "neutral",
    "raised",
    "furrowed",
    "worried",
    "skeptical",
    "shocked",
    "none",
)

MOUTH_VARIANTS = (
    "neutral",
    "happy",
    "laughing",
    "angry",
    "shocked",
    "scared",
    "confused",
    "embarrassed",
    "sad",
    "crying",
    "suspicious",
    "smug",
    "exhausted",
    "blank",
    "exaggerated_comedy",
    "shadow_grin",
    "viseme_AA",
    "viseme_EE",
    "viseme_OO",
    "viseme_FV",
    "viseme_L",
    "viseme_M",
    "viseme_rest",
)

FACE_FX_VARIANTS = (
    "none",
    "blush",
    "tears",
    "sweatdrop",
    "gloom",
    "blush_tears",
    "mustache",
)


class ProceduralTextureFactory:
    """Generates and caches all stylized PNG textures locally at ₹0 cost."""

    def __init__(self, textures_dir: Path) -> None:
        self.root = textures_dir
        self.faces_dir = self.root / "faces"
        self.outfits_dir = self.root / "outfits"
        self.env_dir = self.root / "env"
        for d in (self.root, self.faces_dir, self.outfits_dir, self.env_dir):
            d.mkdir(parents=True, exist_ok=True)

    def ensure_all(self, overwrite: bool = False) -> dict[str, Path]:
        """Generate any missing face, clothing, and environment textures."""
        generated: dict[str, Path] = {}
        generated.update(self._ensure_faces(overwrite=overwrite))
        generated.update(self._ensure_outfits(overwrite=overwrite))
        generated.update(self._ensure_environment_textures(overwrite=overwrite))
        return generated

    # ------------------------------------------------------------------
    # Dynamic Outfit Helper (usable for custom character colors too)
    # ------------------------------------------------------------------
    def ensure_custom_chest(
        self, style: str, base_hex: str, accent_hex: str, overwrite: bool = False
    ) -> Path:
        tag = hashlib.sha1(f"{style}:{base_hex}:{accent_hex}".encode("utf-8")).hexdigest()[:8]
        out_path = self.outfits_dir / f"chest_{style}_{tag}.png"
        if out_path.exists() and not overwrite:
            return out_path
        self._render_chest_panel(style, base_hex, accent_hex).save(out_path, "PNG")
        return out_path

    # ------------------------------------------------------------------
    # 1. Cartoon Face Decal Layers (Transparent RGBA)
    # ------------------------------------------------------------------
    def _ensure_faces(self, overwrite: bool = False) -> dict[str, Path]:
        paths: dict[str, Path] = {}
        for variant in EYE_VARIANTS:
            p = self.faces_dir / f"eyes_{variant}.png"
            if overwrite or not p.exists():
                self._draw_eyes(variant).save(p, "PNG")
            paths[f"face_eyes_{variant}"] = p
        for variant in BROW_VARIANTS:
            p = self.faces_dir / f"brows_{variant}.png"
            if overwrite or not p.exists():
                self._draw_brows(variant).save(p, "PNG")
            paths[f"face_brows_{variant}"] = p
        for variant in MOUTH_VARIANTS:
            p = self.faces_dir / f"mouth_{variant}.png"
            if overwrite or not p.exists():
                self._draw_mouth(variant).save(p, "PNG")
            paths[f"face_mouth_{variant}"] = p
        for variant in FACE_FX_VARIANTS:
            p = self.faces_dir / f"fx_{variant}.png"
            if overwrite or not p.exists():
                self._draw_face_fx(variant).save(p, "PNG")
            paths[f"face_fx_{variant}"] = p
        return paths

    def _draw_eyes(self, variant: str) -> Image.Image:
        # Supersampled 1024x512 -> 512x256 RGBA (mapped onto eyes_quad 0.42 x 0.21)
        w, h = 1024, 512
        img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        ink = (15, 20, 32, 255)
        white = (255, 255, 255, 255)
        gold = (250, 204, 21, 255)
        lx, rx = 310, 714
        cy = 256

        if variant == "glow_white":
            for cx in (lx, rx):
                d.ellipse((cx - 56, cy - 86, cx + 56, cy + 86), fill=white)
        elif variant in ("neutral", "bright"):
            for cx in (lx, rx):
                d.ellipse((cx - 56, cy - 92, cx + 56, cy + 92), fill=ink)
                if variant == "bright":
                    d.ellipse((cx - 28, cy - 60, cx + 8, cy - 22), fill=white)
                    d.ellipse((cx + 8, cy + 28, cx + 28, cy + 48), fill=(255, 255, 255, 190))
        elif variant == "wide":
            for cx in (lx, rx):
                d.ellipse((cx - 86, cy - 110, cx + 86, cy + 110), fill=white, outline=ink, width=16)
                d.ellipse((cx - 32, cy - 42, cx + 32, cy + 42), fill=ink)
                d.ellipse((cx - 18, cy - 28, cx + 2, cy - 8), fill=white)
        elif variant == "angry":
            # Sharp inward-slanted heavy comic ovals
            for idx, cx in enumerate((lx, rx)):
                d.ellipse((cx - 60, cy - 86, cx + 60, cy + 86), fill=ink)
                d.ellipse((cx - 24, cy - 44, cx + 6, cy - 12), fill=white)
                # Diagonal cut across top via transparent mask polygon
                if idx == 0:
                    cut = [(cx - 75, cy - 105), (cx + 75, cy - 105), (cx + 75, cy - 16)]
                else:
                    cut = [(cx - 75, cy - 105), (cx + 75, cy - 105), (cx - 75, cy - 16)]
                d.polygon(cut, fill=(0, 0, 0, 0))
                # Slant eyelid line
                if idx == 0:
                    d.line([(cx - 66, cy - 82), (cx + 68, cy - 16)], fill=ink, width=18)
                else:
                    d.line([(cx - 68, cy - 16), (cx + 66, cy - 82)], fill=ink, width=18)
        elif variant == "squint":
            for cx in (lx, rx):
                d.chord((cx - 66, cy - 64, cx + 66, cy + 78), start=0, end=180, fill=ink)
                d.line([(cx - 72, cy + 6), (cx + 72, cy + 6)], fill=ink, width=18)
                d.ellipse((cx + 8, cy + 16, cx + 30, cy + 38), fill=white)
        elif variant == "happy":
            for cx in (lx, rx):
                d.arc((cx - 68, cy - 52, cx + 68, cy + 76), start=195, end=345, fill=ink, width=22)
        elif variant == "blink":
            for cx in (lx, rx):
                d.arc((cx - 68, cy - 48, cx + 68, cy + 56), start=15, end=165, fill=ink, width=20)
        elif variant == "wince":
            # Left > , Right <
            d.line([(lx - 58, cy - 54), (lx + 52, cy), (lx - 58, cy + 54)], fill=ink, width=22, joint="curve")
            d.line([(rx + 58, cy - 54), (rx - 52, cy), (rx + 58, cy + 54)], fill=ink, width=22, joint="curve")
        elif variant == "exhausted":
            for cx in (lx, rx):
                d.chord((cx - 62, cy - 58, cx + 62, cy + 72), start=0, end=180, fill=ink)
                d.line([(cx - 68, cy + 6), (cx + 68, cy + 6)], fill=ink, width=16)
                d.arc((cx - 56, cy + 36, cx + 56, cy + 110), start=15, end=165, fill=(71, 85, 105, 190), width=12)
        elif variant == "blank":
            for cx in (lx, rx):
                d.ellipse((cx - 28, cy - 28, cx + 28, cy + 28), fill=ink)
        elif variant == "stars":
            for cx in (lx, rx):
                pts = []
                for i in range(10):
                    ang = np.deg2rad(i * 36 - 90)
                    rad = 94 if i % 2 == 0 else 42
                    pts.append((cx + float(np.cos(ang)) * rad, cy + float(np.sin(ang)) * rad))
                d.polygon(pts, fill=gold, outline=ink)
                d.line(pts + [pts[0]], fill=ink, width=14, joint="curve")

        return img.resize((512, 256), Image.Resampling.LANCZOS)

    def _draw_brows(self, variant: str) -> Image.Image:
        w, h = 1024, 320
        img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        ink = (30, 24, 22, 255)
        lx, rx = 310, 714
        cy = 175
        if variant == "none":
            pass
        elif variant == "neutral":
            for cx in (lx, rx):
                d.rounded_rectangle((cx - 72, cy - 16, cx + 72, cy + 16), radius=14, fill=ink)
        elif variant in ("raised", "shocked"):
            lift = 36 if variant == "shocked" else 20
            for cx in (lx, rx):
                d.arc((cx - 80, cy - lift - 45, cx + 80, cy - lift + 75), start=205, end=335, fill=ink, width=26)
        elif variant == "furrowed":
            d.line([(lx - 76, cy - 42), (lx + 68, cy + 28)], fill=ink, width=28)
            d.line([(rx - 68, cy + 28), (rx + 76, cy - 42)], fill=ink, width=28)
        elif variant == "worried":
            d.line([(lx - 76, cy + 24), (lx + 68, cy - 36)], fill=ink, width=24)
            d.line([(rx - 68, cy - 36), (rx + 76, cy + 24)], fill=ink, width=24)
        elif variant == "skeptical":
            # One arched, one flat low
            d.arc((lx - 78, cy - 70, lx + 78, cy + 40), start=205, end=335, fill=ink, width=24)
            d.line([(rx - 74, cy + 14), (rx + 74, cy - 10)], fill=ink, width=24)
        return img.resize((512, 160), Image.Resampling.LANCZOS)

    def _draw_mouth(self, variant: str) -> Image.Image:
        w, h = 1024, 512
        img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        ink = (15, 20, 32, 255)
        cavity = (68, 12, 24, 255)
        white = (255, 255, 255, 255)
        tongue = (244, 114, 182, 255)
        cx, cy = 512, 256

        if variant in ("neutral", "viseme_rest", "viseme_M"):
            d.rounded_rectangle((cx - 105, cy - 13, cx + 105, cy + 13), radius=12, fill=ink)
        elif variant == "happy":
            d.arc((cx - 120, cy - 88, cx + 120, cy + 92), start=20, end=160, fill=ink, width=26)
        elif variant in ("laughing", "exaggerated_comedy"):
            rad_x = 185 if variant == "exaggerated_comedy" else 155
            rad_y = 148 if variant == "exaggerated_comedy" else 118
            d.chord((cx - rad_x, cy - 75, cx + rad_x, cy + rad_y), start=0, end=180, fill=cavity, outline=ink, width=22)
            d.line([(cx - rad_x, cy + int((rad_y - 75) / 2)), (cx + rad_x, cy + int((rad_y - 75) / 2))], fill=ink, width=22)
            # Upper teeth strip
            d.chord((cx - rad_x + 24, cy - 58, cx + rad_x - 24, cy + 28), start=0, end=180, fill=white)
            # Tongue bump
            d.ellipse((cx - int(rad_x * 0.55), cy + int(rad_y * 0.28), cx + int(rad_x * 0.55), cy + rad_y - 12), fill=tongue)
            d.arc((cx - rad_x, cy - 75, cx + rad_x, cy + rad_y), start=0, end=180, fill=ink, width=22)
        elif variant == "angry":
            d.rounded_rectangle((cx - 165, cy - 68, cx + 165, cy + 68), radius=34, fill=white, outline=ink, width=22)
            d.line([(cx - 165, cy), (cx + 165, cy)], fill=ink, width=12)
            for tx in (-90, -30, 30, 90):
                d.line([(cx + tx, cy - 64), (cx + tx, cy + 64)], fill=ink, width=10)
        elif variant in ("shocked", "viseme_OO"):
            rx_o = 92 if variant == "viseme_OO" else 108
            ry_o = 112 if variant == "viseme_OO" else 128
            d.ellipse((cx - rx_o, cy - ry_o, cx + rx_o, cy + ry_o), fill=cavity, outline=ink, width=22)
            if variant == "shocked":
                d.ellipse((cx - 48, cy - ry_o + 16, cx + 48, cy - ry_o + 54), fill=white)
                d.ellipse((cx - 56, cy + ry_o - 62, cx + 56, cy + ry_o - 14), fill=tongue)
                d.ellipse((cx - rx_o, cy - ry_o, cx + rx_o, cy + ry_o), outline=ink, width=22)
        elif variant in ("scared", "confused"):
            pts = [
                (cx - 130, cy + 18),
                (cx - 65, cy - 26),
                (cx, cy + 20),
                (cx + 65, cy - 24),
                (cx + 130, cy + 16),
            ]
            d.line(pts, fill=ink, width=22, joint="curve")
        elif variant == "embarrassed":
            d.line([(cx - 88, cy + 8), (cx - 28, cy - 16), (cx + 28, cy + 14), (cx + 88, cy - 8)], fill=ink, width=20, joint="curve")
        elif variant == "sad":
            d.arc((cx - 115, cy + 6, cx + 115, cy + 150), start=200, end=340, fill=ink, width=24)
        elif variant == "crying":
            d.chord((cx - 145, cy - 25, cx + 145, cy + 155), start=180, end=360, fill=cavity, outline=ink, width=22)
            d.ellipse((cx - 85, cy + 28, cx + 85, cy + 92), fill=tongue)
            d.arc((cx - 145, cy - 25, cx + 145, cy + 155), start=180, end=360, fill=ink, width=22)
        elif variant in ("suspicious", "blank"):
            span = 90 if variant == "suspicious" else 42
            d.rounded_rectangle((cx - span, cy - 12, cx + span, cy + 12), radius=10, fill=ink)
        elif variant == "smug":
            d.arc((cx - 110, cy - 75, cx + 130, cy + 72), start=25, end=142, fill=ink, width=24)
        elif variant == "exhausted":
            d.rounded_rectangle((cx - 120, cy - 34, cx + 120, cy + 48), radius=34, fill=cavity, outline=ink, width=20)
        elif variant == "shadow_grin":
            # Radiant pure white crescent grin with bold crisp teeth look (for shadow_silhouette)
            d.chord((cx - 210, cy - 125, cx + 210, cy + 165), start=12, end=168, fill=white)
            for tx in (-120, -60, 0, 60, 120):
                d.line([(cx + tx, cy + 14), (cx + tx, cy + 145)], fill=(12, 12, 16, 230), width=8)
        elif variant == "viseme_AA":
            d.ellipse((cx - 122, cy - 98, cx + 122, cy + 110), fill=cavity, outline=ink, width=22)
            d.chord((cx - 90, cy - 86, cx + 90, cy - 16), start=0, end=180, fill=white)
            d.ellipse((cx - 66, cy + 20, cx + 66, cy + 92), fill=tongue)
            d.ellipse((cx - 122, cy - 98, cx + 122, cy + 110), outline=ink, width=22)
        elif variant == "viseme_EE":
            d.rounded_rectangle((cx - 150, cy - 52, cx + 150, cy + 52), radius=38, fill=white, outline=ink, width=20)
            d.line([(cx - 135, cy), (cx + 135, cy)], fill=(203, 213, 225, 255), width=8)
        elif variant in ("viseme_FV", "viseme_L"):
            d.rounded_rectangle((cx - 115, cy - 42, cx + 115, cy + 42), radius=28, fill=cavity, outline=ink, width=20)
            d.rounded_rectangle((cx - 90, cy - 28, cx + 90, cy + 4), radius=10, fill=white)

        return img.resize((512, 256), Image.Resampling.LANCZOS)

    def _draw_face_fx(self, variant: str) -> Image.Image:
        w, h = 1024, 1024
        img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        if variant in ("blush", "blush_tears"):
            pink = (251, 113, 133, 165)
            d.ellipse((125, 520, 315, 620), fill=pink)
            d.ellipse((709, 520, 899, 620), fill=pink)
            hatch = (244, 63, 94, 190)
            for dx in (0, 42, 84):
                d.line([(170 + dx, 540), (145 + dx, 600)], fill=hatch, width=10)
                d.line([(750 + dx, 540), (725 + dx, 600)], fill=hatch, width=10)
        if variant in ("tears", "blush_tears"):
            aqua = (56, 189, 248, 220)
            gloss = (224, 242, 254, 235)
            for cx in (295, 729):
                d.rounded_rectangle((cx - 38, 490, cx + 38, 860), radius=34, fill=aqua)
                d.rounded_rectangle((cx - 18, 520, cx - 2, 810), radius=8, fill=gloss)
        if variant == "sweatdrop":
            d.polygon([(835, 165), (785, 310), (885, 310)], fill=(56, 189, 248, 240))
            d.ellipse((780, 255, 890, 365), fill=(56, 189, 248, 240), outline=(15, 23, 42, 255), width=10)
            d.ellipse((805, 285, 835, 325), fill=(255, 255, 255, 220))
        if variant == "gloom":
            for i in range(6):
                x = 160 + i * 130
                d.line([(x, 40), (x, 260)], fill=(15, 23, 42, 165), width=18)
        if variant == "mustache":
            brown = (82, 46, 26, 255)
            d.pieslice((230, 560, 535, 735), start=0, end=180, fill=brown)
            d.pieslice((489, 560, 794, 735), start=0, end=180, fill=brown)
            d.ellipse((425, 585, 599, 680), fill=brown)
        return img.resize((512, 512), Image.Resampling.LANCZOS)

    # ------------------------------------------------------------------
    # 2. Modular Clothing & Sneaker Textures
    # ------------------------------------------------------------------
    def _ensure_outfits(self, overwrite: bool = False) -> dict[str, Path]:
        paths: dict[str, Path] = {}
        for oid, spec in OUTFIT_PRESETS.items():
            chest_p = self.outfits_dir / f"chest_{oid}.png"
            fabric_p = self.outfits_dir / f"fabric_{oid}.png"
            if overwrite or not chest_p.exists():
                self._render_chest_panel(spec["style"], spec["base"], spec["accent"]).save(chest_p, "PNG")
            if overwrite or not fabric_p.exists():
                self._render_fabric_tile(spec["base"]).save(fabric_p, "PNG")
            paths[f"outfit_chest_{oid}"] = chest_p
            paths[f"outfit_fabric_{oid}"] = fabric_p

        # Denim / formal / khaki / dark trousers
        pants_colors = {
            "denim_blue": "#1E3A8A",
            "denim_slate": "#334155",
            "formal_black": "#0F172A",
            "jeans_dark": "#1E293B",
            "khaki_tan": "#92400E",
            "plum_skirt": "#4C1D95",
        }
        for pid, hex_c in pants_colors.items():
            p = self.outfits_dir / f"pants_{pid}.png"
            if overwrite or not p.exists():
                self._render_pants(hex_c).save(p, "PNG")
            paths[f"pants_{pid}"] = p

        # Striped stylized sneakers
        shoe_colors = {
            "red": "#DC2626",
            "brown": "#78350F",
            "slate": "#1E293B",
            "blue": "#2563EB",
            "white": "#E2E8F0",
        }
        for sid, hex_c in shoe_colors.items():
            p = self.outfits_dir / f"shoe_{sid}.png"
            if overwrite or not p.exists():
                self._render_shoe(hex_c).save(p, "PNG")
            paths[f"shoe_{sid}"] = p

        return paths

    def _render_fabric_tile(self, base_hex: str) -> Image.Image:
        rgb = _hex_rgb(base_hex)
        rng = np.random.default_rng(sum(rgb))
        arr = np.zeros((256, 256, 3), dtype=np.float32)
        arr[:, :] = np.array(rgb, dtype=np.float32)
        # Subtle woven diagonal/vertical grain + gentle soft fold wave
        xs = np.linspace(0.0, np.pi * 4.0, 256)[None, :]
        ys = np.linspace(0.0, np.pi * 2.0, 256)[:, None]
        fold = np.sin(xs + np.sin(ys) * 0.4) * 5.5
        grain = rng.normal(0.0, 2.5, size=(256, 256))
        for ch in range(3):
            arr[:, :, ch] = np.clip(arr[:, :, ch] + fold + grain, 0, 255)
        return Image.fromarray(arr.astype(np.uint8), mode="RGB")

    def _render_chest_panel(self, style: str, base_hex: str, accent_hex: str) -> Image.Image:
        w, h = 512, 512
        base = _hex_rgb(base_hex)
        accent = _hex_rgb(accent_hex)
        dark = _shade(base, 0.72)
        light = _blend(base, (255, 255, 255), 0.16)
        ink = (15, 23, 42)
        img = Image.new("RGB", (w, h), base)
        d = ImageDraw.Draw(img)

        # Soft vertical shading folds along lower ribs & sides
        for x in range(0, w, 4):
            rel = (x / float(w)) * 2.0 - 1.0
            vign = max(0.84, 1.0 - 0.14 * (rel * rel))
            col = _shade(base, vign)
            d.line([(x, 0), (x, h)], fill=col, width=4)
        # Gentle U cloth wrinkle arcs near waist (matches ref hoodie folds!)
        d.arc((60, 250, 452, 460), start=12, end=168, fill=dark, width=6)
        d.arc((95, 290, 417, 470), start=15, end=165, fill=light, width=5)

        if style == "hoodie":
            # Neck opening + drawstrings + front kangaroo pocket + hem band
            d.chord((148, -50, 364, 96), start=0, end=180, fill=dark, outline=ink, width=4)
            d.line([(208, 72), (204, 210)], fill=(248, 250, 252), width=10)
            d.line([(304, 72), (308, 210)], fill=(248, 250, 252), width=10)
            d.ellipse((196, 204, 212, 224), fill=accent)
            d.ellipse((300, 204, 316, 224), fill=accent)
            # Kangaroo pocket
            d.polygon([(115, 315), (397, 315), (425, 445), (87, 445)], fill=_shade(base, 0.88), outline=dark)
            d.line([(115, 315), (397, 315)], fill=light, width=5)
            d.rectangle((0, 468, w, h), fill=_shade(base, 0.80))
        elif style == "jacket":
            # White tee triangle at neck + center zipper + two flap pockets with buttons + badge
            d.polygon([(165, 0), (347, 0), (256, 130)], fill=(248, 250, 252))
            d.polygon([(145, 0), (185, 0), (256, 128), (225, 138)], fill=dark)
            d.polygon([(367, 0), (327, 0), (256, 128), (287, 138)], fill=dark)
            d.line([(256, 124), (256, h)], fill=(226, 232, 240), width=7)
            for px in (68, 304):
                d.rounded_rectangle((px, 235, px + 140, 355), radius=10, fill=_shade(base, 0.90), outline=dark, width=4)
                d.line([(px, 272), (px + 140, 272)], fill=dark, width=4)
                d.ellipse((px + 60, 248, px + 80, 268), fill=accent)
        elif style == "suit":
            d.polygon([(170, 0), (342, 0), (256, 235)], fill=(248, 250, 252))
            d.polygon([(140, 0), (180, 0), (248, 230), (190, 210)], fill=dark)
            d.polygon([(372, 0), (332, 0), (264, 230), (322, 210)], fill=dark)
            # Crisp tie down center
            d.polygon([(242, 0), (270, 0), (284, 215), (256, 252), (228, 215)], fill=accent)
            # Breast pocket square
            d.polygon([(325, 150), (395, 150), (378, 118), (342, 128)], fill=accent)
            d.rectangle((322, 150, 400, 168), fill=dark)
            for by in (285, 365, 445):
                d.ellipse((242, by - 12, 270, by + 12), fill=ink, outline=(203, 213, 225), width=3)
        elif style == "apron":
            # Sweater trim + crisp white bib apron
            d.chord((150, -40, 362, 80), start=0, end=180, fill=(248, 250, 252), outline=dark, width=4)
            d.rectangle((108, 130, 404, h), fill=(248, 250, 252), outline=(203, 213, 225), width=4)
            d.rectangle((116, 0, 154, 140), fill=(248, 250, 252), outline=(203, 213, 225), width=3)
            d.rectangle((358, 0, 396, 140), fill=(248, 250, 252), outline=(203, 213, 225), width=3)
            d.rectangle((65, 315, 447, 350), fill=(241, 245, 249), outline=(148, 163, 184), width=3)
            d.rounded_rectangle((175, 225, 337, 310), radius=10, fill=accent, outline=(148, 163, 184), width=4)
        elif style == "lab_coat":
            d.polygon([(180, 0), (332, 0), (256, 175)], fill=accent)
            d.line([(256, 170), (256, h)], fill=(148, 163, 184), width=6)
            d.rounded_rectangle((318, 155, 412, 245), radius=8, fill=(255, 255, 255), outline=(148, 163, 184), width=4)
            d.line([(338, 120), (338, 162)], fill=(239, 68, 68), width=8)
            d.line([(360, 125), (360, 162)], fill=(37, 99, 235), width=8)
        elif style == "glitch_tech":
            for y in range(64, h, 96):
                d.line([(0, y), (w, y)], fill=_blend(base, accent, 0.28), width=4)
            d.polygon([(256, 120), (345, 195), (310, 300), (202, 300), (167, 195)], fill=accent, outline=(255, 255, 255))
            d.ellipse((220, 175, 292, 247), fill=(240, 253, 250))
        elif style in ("tshirt", "wifi_tee"):
            d.chord((150, -38, 362, 74), start=0, end=180, fill=dark)
            if style == "wifi_tee":
                # Stylized comic lightning / Wi-Fi bars emblem on tee
                for r in (54, 96, 138):
                    d.arc((256 - r, 285 - r, 256 + r, 285 + r), start=222, end=318, fill=accent, width=18)
                d.ellipse((234, 278, 278, 322), fill=(250, 204, 21))
            else:
                d.rounded_rectangle((136, 150, 376, 285), radius=24, fill=accent)
                d.rounded_rectangle((158, 172, 354, 263), radius=16, fill=base)
        elif style in ("police", "chef"):
            if style == "police":
                d.line([(256, 0), (256, h)], fill=dark, width=6)
                d.polygon([(332, 135), (376, 155), (366, 215), (332, 232), (298, 215), (288, 155)], fill=accent, outline=ink)
                for by in (120, 220, 320, 420):
                    d.ellipse((244, by - 10, 268, by + 10), fill=accent)
            else:
                for colx in (190, 322):
                    for by in (110, 200, 290, 380):
                        d.ellipse((colx - 14, by - 14, colx + 14, by + 14), fill=accent)

        return img

    def _render_pants(self, hex_color: str) -> Image.Image:
        rgb = _hex_rgb(hex_color)
        dark = _shade(rgb, 0.78)
        light = _blend(rgb, (255, 255, 255), 0.08)
        rng = np.random.default_rng(sum(rgb) + 9)
        arr = np.zeros((256, 256, 3), dtype=np.float32)
        arr[:, :] = np.array(rgb, dtype=np.float32)
        grain = rng.normal(0.0, 2.8, size=(256, 256))
        for ch in range(3):
            arr[:, :, ch] = np.clip(arr[:, :, ch] + grain, 0, 255)
        img = Image.fromarray(arr.astype(np.uint8), mode="RGB")
        d = ImageDraw.Draw(img)
        # Clean vertical seam along outer/inner legs + cuffed hem band (no pocket loop repeating at knees!)
        d.line([(12, 0), (12, 256)], fill=dark, width=5)
        d.line([(244, 0), (244, 256)], fill=dark, width=5)
        d.rectangle((0, 0, 256, 18), fill=light)
        d.rectangle((0, 232, 256, 256), fill=dark)
        return img

    def _render_shoe(self, hex_color: str) -> Image.Image:
        rgb = _hex_rgb(hex_color)
        img = Image.new("RGB", (256, 256), rgb)
        d = ImageDraw.Draw(img)
        white = (248, 250, 252)
        # Horizontal triple lace stripes (clean graphic detail matching ref_011 / ref_055)
        for ly in (72, 114, 156):
            d.rounded_rectangle((70, ly - 10, 186, ly + 10), radius=6, fill=white)
        d.rectangle((0, 206, 256, 256), fill=white)
        return img

    # ------------------------------------------------------------------
    # 3. Environment Material & Decal Textures
    # ------------------------------------------------------------------
    def _ensure_environment_textures(self, overwrite: bool = False) -> dict[str, Path]:
        builders = {
            "wood_planks_warm": self._tex_wood_planks,
            "wallpaper_diamond_tan": self._tex_wallpaper_diamond,
            "wallpaper_classroom_mint": self._tex_wallpaper_mint,
            "tile_subway_white": self._tex_tile_subway,
            "carpet_auditorium_red": self._tex_carpet_red_diamond,
            "siding_suburban_tan": self._tex_siding_tan,
            "brick_storefront_red": self._tex_brick_red,
            "asphalt_road": self._tex_asphalt,
            "grass_stylized": self._tex_grass,
            "blackboard_chalk": self._tex_blackboard,
            "poster_science": self._tex_poster_science,
            "poster_wifi_warning": self._tex_poster_wifi,
            "poster_comedy_show": self._tex_poster_comedy,
            "cap_patch_vr": self._tex_cap_patch,
        }
        paths: dict[str, Path] = {}
        for name, fn in builders.items():
            p = self.env_dir / f"{name}.png"
            if overwrite or not p.exists():
                fn().save(p, "PNG")
            paths[f"env_{name}"] = p
        return paths

    def _tex_wood_planks(self) -> Image.Image:
        img = Image.new("RGB", (512, 512), (205, 165, 118))
        d = ImageDraw.Draw(img)
        rng = np.random.default_rng(101)
        for row in range(8):
            y0 = row * 64
            tone = int(rng.integers(-14, 15))
            c = (205 + tone, 165 + tone, 118 + tone)
            d.rectangle((0, y0, 512, y0 + 62), fill=c)
            d.line([(0, y0 + 62), (512, y0 + 62)], fill=(138, 102, 68), width=3)
            joint = (row * 173 + 80) % 512
            d.line([(joint, y0), (joint, y0 + 62)], fill=(138, 102, 68), width=3)
        return img

    def _tex_wallpaper_diamond(self) -> Image.Image:
        img = Image.new("RGB", (512, 512), (235, 198, 148))
        d = ImageDraw.Draw(img)
        for x in range(0, 512, 32):
            c = (244, 212, 164) if (x // 32) % 2 == 0 else (225, 186, 134)
            d.rectangle((x, 0, x + 32, 512), fill=c)
        # Cream trim band + diamond accents like ref_030
        d.rectangle((0, 0, 512, 66), fill=(246, 232, 200))
        for cx in range(32, 512, 64):
            d.polygon([(cx, 18), (cx + 12, 33), (cx, 48), (cx - 12, 33)], fill=(198, 154, 102))
        return img

    def _tex_wallpaper_mint(self) -> Image.Image:
        img = Image.new("RGB", (512, 512), (218, 240, 232))
        d = ImageDraw.Draw(img)
        d.rectangle((0, 340, 512, 512), fill=(185, 212, 205))
        d.rectangle((0, 328, 512, 344), fill=(248, 250, 252))
        return img

    def _tex_tile_subway(self) -> Image.Image:
        img = Image.new("RGB", (512, 512), (242, 246, 250))
        d = ImageDraw.Draw(img)
        for row in range(8):
            y = row * 64
            d.line([(0, y), (512, y)], fill=(203, 213, 225), width=4)
            off = 64 if row % 2 else 0
            for x in range(off, 512, 128):
                d.line([(x, y), (x, y + 64)], fill=(203, 213, 225), width=4)
        return img

    def _tex_carpet_red_diamond(self) -> Image.Image:
        img = Image.new("RGB", (512, 512), (146, 30, 52))
        d = ImageDraw.Draw(img)
        d.rectangle((0, 0, 512, 22), fill=(250, 204, 21))
        d.rectangle((0, 490, 512, 512), fill=(250, 204, 21))
        for y in range(64, 480, 96):
            for x in range(64, 512, 96):
                d.polygon([(x, y - 16), (x + 16, y), (x, y + 16), (x - 16, y)], fill=(248, 240, 225))
        return img

    def _tex_siding_tan(self) -> Image.Image:
        img = Image.new("RGB", (512, 512), (212, 172, 114))
        d = ImageDraw.Draw(img)
        for y in range(0, 512, 42):
            d.rectangle((0, y, 512, y + 40), fill=(214, 174, 116))
            d.line([(0, y + 40), (512, y + 40)], fill=(154, 114, 68), width=4)
        return img

    def _tex_brick_red(self) -> Image.Image:
        img = Image.new("RGB", (512, 512), (178, 62, 52))
        d = ImageDraw.Draw(img)
        for row in range(8):
            y = row * 64
            d.line([(0, y), (512, y)], fill=(224, 212, 200), width=4)
            off = 64 if row % 2 else 0
            for x in range(off, 512, 128):
                d.line([(x, y), (x, y + 64)], fill=(224, 212, 200), width=4)
        return img

    def _tex_asphalt(self) -> Image.Image:
        rng = np.random.default_rng(77)
        noise = rng.integers(-8, 9, size=(256, 256))
        base = np.full((256, 256, 3), 62, dtype=np.int16) + noise[:, :, None]
        return Image.fromarray(np.clip(base, 0, 255).astype(np.uint8), mode="RGB")

    def _tex_grass(self) -> Image.Image:
        img = Image.new("RGB", (256, 256), (72, 148, 72))
        d = ImageDraw.Draw(img)
        rng = np.random.default_rng(42)
        for _ in range(180):
            x, y = int(rng.integers(0, 250)), int(rng.integers(0, 250))
            d.rectangle((x, y, x + 10, y + 4), fill=(92, 168, 88))
        return img

    def _tex_blackboard(self) -> Image.Image:
        img = Image.new("RGB", (512, 256), (22, 56, 46))
        d = ImageDraw.Draw(img)
        chalk = (226, 238, 232)
        font = ImageFont.load_default()
        d.text((34, 28), "TODAY: STAY FOCUSED!", fill=chalk, font=font)
        d.text((34, 58), "NO MAGIC PHONES / WIFI!", fill=(253, 224, 71), font=font)
        # Chalk graph + Wi-Fi doodle
        d.ellipse((355, 85, 455, 185), outline=chalk, width=4)
        d.arc((375, 105, 435, 165), start=220, end=320, fill=(103, 232, 249), width=5)
        d.line([(40, 195), (260, 195)], fill=chalk, width=4)
        return img

    def _tex_poster_science(self) -> Image.Image:
        img = Image.new("RGB", (256, 320), (248, 250, 252))
        d = ImageDraw.Draw(img)
        d.rectangle((10, 10, 246, 310), outline=(30, 41, 59), width=6)
        d.rectangle((22, 22, 234, 92), fill=(37, 99, 235))
        d.ellipse((68, 128, 188, 248), outline=(14, 165, 233), width=8)
        d.ellipse((104, 164, 152, 212), fill=(250, 204, 21))
        return img

    def _tex_poster_wifi(self) -> Image.Image:
        img = Image.new("RGB", (256, 320), (254, 249, 195))
        d = ImageDraw.Draw(img)
        d.rectangle((8, 8, 248, 312), outline=(185, 28, 28), width=8)
        d.polygon([(128, 52), (210, 210), (46, 210)], fill=(250, 204, 21), outline=(15, 23, 42), width=6)
        d.line([(128, 105), (128, 165)], fill=(15, 23, 42), width=12)
        d.ellipse((118, 178, 138, 198), fill=(15, 23, 42))
        return img

    def _tex_poster_comedy(self) -> Image.Image:
        img = Image.new("RGB", (256, 320), (88, 28, 135))
        d = ImageDraw.Draw(img)
        d.rectangle((10, 10, 246, 310), outline=(250, 204, 21), width=8)
        d.polygon([(128, 60), (156, 128), (225, 136), (170, 182), (186, 252), (128, 214), (70, 252), (86, 182), (31, 136), (100, 128)], fill=(250, 204, 21))
        return img

    def _tex_cap_patch(self) -> Image.Image:
        img = Image.new("RGBA", (256, 160), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        d.rounded_rectangle((12, 12, 244, 148), radius=24, fill=(17, 24, 39, 255), outline=(248, 250, 252, 255), width=6)
        d.ellipse((80, 32, 176, 128), outline=(248, 250, 252, 255), width=5)
        d.polygon([(128, 44), (160, 80), (128, 116), (96, 80)], fill=(248, 250, 252, 255))
        return img
