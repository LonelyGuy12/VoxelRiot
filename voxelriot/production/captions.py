"""Animated ASS subtitle generator with word highlighting and character colors."""

from __future__ import annotations

from pathlib import Path

from voxelriot.timeline.schema import CompiledDialogueLine, CompiledManifest, EpisodeManifestV3


_EMPHASIS_WORDS = {
    "5g", "wifi", "wi-fi", "wifi!", "billionaires!", "thousand", "million", "zero",
    "lightning", "exploded", "screamed", "glowing", "shadow", "internet", "free",
    "on!", "no!", "never", "nine", "hundred", "five-bar", "detention", "chaos",
}


def _hex_to_ass_bgr(hex_color: str) -> str:
    """Convert #RRGGBB to ASS &H00BBGGRR& color literal."""
    cleaned = hex_color.strip().lstrip("#")
    if len(cleaned) != 6:
        return "&H00FFFFFF&"
    r, g, b = cleaned[0:2], cleaned[2:4], cleaned[4:6]
    return f"&H00{b.upper()}{g.upper()}{r.upper()}&"


def _fmt_ass_time(seconds: float) -> str:
    s = max(0.0, seconds)
    hrs = int(s // 3600)
    mins = int((s % 3600) // 60)
    secs = s % 60.0
    return f"{hrs}:{mins:02d}:{secs:05.2f}"


def _escape_ass(text: str) -> str:
    return text.replace("\\", "\\\\").replace("{", "\\{").replace("}", "\\}")


def _chunk_words(line: CompiledDialogueLine, max_words_per_chunk: int = 5) -> list[list[tuple[str, float, float]]]:
    if not line.word_timings:
        words = line.text.split()
        if not words:
            return []
        dur = max(0.2, line.end_sec - line.start_sec)
        step = dur / len(words)
        items = [
            (w, line.start_sec + i * step, line.start_sec + (i + 1) * step)
            for i, w in enumerate(words)
        ]
    else:
        items = [
            (wt.word, line.start_sec + wt.start_sec, line.start_sec + wt.end_sec)
            for wt in line.word_timings
        ]
    return [items[i : i + max_words_per_chunk] for i in range(0, len(items), max_words_per_chunk)]


def generate_ass_captions(
    manifest: CompiledManifest,
    out_ass_path: Path,
    highlight_hex: str = "#FDE047",
) -> Path:
    """Create bold, outlined, word-highlighted ASS captions positioned in safe vertical zones."""
    w = manifest.width
    h = manifest.height
    font_size = max(28, int(round(w * 0.056)))
    speaker_size = max(20, int(round(w * 0.036)))
    margin_v = int(round(h * 0.175))  # Safe margin above Shorts bottom UI overlay
    margin_lr = int(round(w * 0.08))
    highlight_ass = _hex_to_ass_bgr(highlight_hex)

    header = f"""[Script Info]
Title: {manifest.title}
ScriptType: v4.00+
PlayResX: {w}
PlayResY: {h}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Caption,Helvetica Neue,{font_size},&H00FFFFFF&,&H000000FF&,&H000A0A12&,&H80000000&,-1,0,0,0,100,100,0,0,1,5,2,2,{margin_lr},{margin_lr},{margin_v},1
Style: SpeakerTag,Helvetica Neue,{speaker_size},&H00FFFFFF&,&H000000FF&,&H000A0A12&,&H80000000&,-1,0,0,0,100,100,1,0,1,3,1,2,{margin_lr},{margin_lr},{margin_v + int(font_size * 1.65)},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""

    char_names = {c.id: c.display_name for c in manifest.characters}
    events: list[str] = []

    for line in manifest.dialogue_tracks:
        char_ass = _hex_to_ass_bgr(line.caption_color)
        speaker_label = char_names.get(line.character, line.character.upper())
        chunks = _chunk_words(line, max_words_per_chunk=5)

        for chunk in chunks:
            if not chunk:
                continue
            chunk_start = chunk[0][1]
            chunk_end = max(chunk_start + 0.15, chunk[-1][2])
            # Speaker badge above the caption chunk with crisp pop-in animation
            events.append(
                f"Dialogue: 1,{_fmt_ass_time(chunk_start)},{_fmt_ass_time(chunk_end)},SpeakerTag,,0,0,0,,"
                f"{{\\c{char_ass}\\b1\\fscx90\\fscy90\\t(0,80,\\fscx104\\fscy104)\\t(80,150,\\fscx100\\fscy100)}}"
                f"{_escape_ass(speaker_label.upper())}"
            )

            # Active word-by-word highlight events inside chunk with punchy Shorts pop
            for active_idx, (_w, w_start, w_end) in enumerate(chunk):
                seg_start = w_start
                seg_end = max(seg_start + 0.05, chunk[active_idx + 1][1] if active_idx + 1 < len(chunk) else chunk_end)
                rendered_words: list[str] = []
                for j, (word_txt, _, _) in enumerate(chunk):
                    safe_word = _escape_ass(word_txt)
                    if j == active_idx:
                        rendered_words.append(f"{{\\c{highlight_ass}\\fscx114\\fscy114}}{safe_word}{{\\fscx100\\fscy100\\c&H00FFFFFF&}}")
                    else:
                        rendered_words.append(f"{{\\c&H00FFFFFF&}}{safe_word}")
                pop_tag = "{\\fscx95\\fscy95\\t(0,55,\\fscx102\\fscy102)\\t(55,110,\\fscx100\\fscy100)}" if active_idx == 0 else ""
                events.append(
                    f"Dialogue: 0,{_fmt_ass_time(seg_start)},{_fmt_ass_time(seg_end)},Caption,,0,0,0,,"
                    + pop_tag
                    + " ".join(rendered_words)
                )

    out_ass_path.parent.mkdir(parents=True, exist_ok=True)
    out_ass_path.write_text(header + "\n".join(events) + "\n", encoding="utf-8")
    return out_ass_path


def _is_emphasis_word(word: str) -> bool:
    clean = word.strip(".,!?:;\"'").lower()
    if clean in _EMPHASIS_WORDS or word.strip().endswith("!"):
        return True
    if any(ch.isdigit() for ch in clean):
        return True
    return len(clean) >= 4 and word.strip(".,!?").isupper()


def generate_reference_ass_captions(
    manifest: EpisodeManifestV3 | CompiledManifest,
    out_ass_path: Path,
    highlight_hex: str = "#FFD447",
) -> Path:
    """Reference-inspired bold centered 1-2 word burst captions with stroke and emphasis badges."""
    w = manifest.width
    h = manifest.height
    font_size = max(34, int(round(w * 0.068)))
    # ~58-62% down frame: cleanly clears characters' faces in upper half & Shorts bottom bars!
    margin_v = int(round(h * 0.355))
    margin_lr = int(round(w * 0.06))
    outline_px = max(4, int(round(font_size * 0.11)))
    box_ass = _hex_to_ass_bgr(highlight_hex)

    header = f"""[Script Info]
Title: {manifest.title}
ScriptType: v4.00+
PlayResX: {w}
PlayResY: {h}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: RefWord,Arial Rounded MT Bold,{font_size},&H00FFFFFF&,&H000000FF&,&H000A0A10&,&H80000000&,-1,0,0,0,100,100,0,0,1,{outline_px},2,2,{margin_lr},{margin_lr},{margin_v},1
Style: RefBadge,Arial Rounded MT Bold,{font_size},&H00121218&,&H000000FF&,{box_ass},{box_ass},-1,0,0,0,100,100,0,0,3,8,0,2,{margin_lr},{margin_lr},{margin_v},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    word_items: list[tuple[str, float, float]] = []
    if isinstance(manifest, EpisodeManifestV3):
        for sh in manifest.shots:
            text = (sh.dialogue_text or sh.narration_text or "").strip()
            if not text:
                continue
            if sh.word_timings:
                for wt in sh.word_timings:
                    word_items.append(
                        (
                            str(wt["word"]),
                            sh.start_sec + float(wt["start_sec"]),
                            sh.start_sec + float(wt["end_sec"]),
                        )
                    )
            else:
                words = text.split()
                dur = max(0.3, (sh.audio_duration_sec or sh.duration_sec))
                step = dur / max(1, len(words))
                for idx, wd in enumerate(words):
                    word_items.append(
                        (wd, sh.start_sec + idx * step, sh.start_sec + (idx + 1) * step)
                    )
    else:
        for line in manifest.dialogue_tracks:
            for chunk in _chunk_words(line, max_words_per_chunk=1):
                word_items.extend(chunk)

    events: list[str] = []
    # Pair rapid consecutive tiny words (<0.20s) when both are short (e.g. "to a") so reading stays crisp!
    i = 0
    while i < len(word_items):
        word, ws, we = word_items[i]
        group_words = [word]
        group_end = we
        if (
            not _is_emphasis_word(word)
            and (we - ws) < 0.22
            and len(word) <= 3
            and i + 1 < len(word_items)
            and not _is_emphasis_word(word_items[i + 1][0])
            and len(word_items[i + 1][0]) <= 5
        ):
            group_words.append(word_items[i + 1][0])
            group_end = word_items[i + 1][2]
            i += 2
        else:
            i += 1

        seg_start = ws
        seg_end = max(seg_start + 0.09, group_end)
        phrase = " ".join(group_words)
        use_badge = len(group_words) == 1 and _is_emphasis_word(group_words[0])
        style_name = "RefBadge" if use_badge else "RefWord"
        pop = "{\\fscx92\\fscy92\\t(0,45,\\fscx106\\fscy106)\\t(45,100,\\fscx100\\fscy100)}"
        events.append(
            f"Dialogue: 0,{_fmt_ass_time(seg_start)},{_fmt_ass_time(seg_end)},{style_name},,0,0,0,,{pop}{_escape_ass(phrase)}"
        )

    out_ass_path.parent.mkdir(parents=True, exist_ok=True)
    out_ass_path.write_text(header + "\n".join(events) + "\n", encoding="utf-8")
    return out_ass_path
