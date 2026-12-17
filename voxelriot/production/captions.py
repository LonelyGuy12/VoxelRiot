"""Animated ASS subtitle generator with word highlighting and character colors."""

from __future__ import annotations

from pathlib import Path

from voxelriot.timeline.schema import CompiledDialogueLine, CompiledManifest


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
