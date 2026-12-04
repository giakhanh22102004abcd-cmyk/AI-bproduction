"""On-screen titles composited at export ("chữ ghép").

A video model never draws lettering in the workshop: generated text comes out misspelled, off-brand and different
from shot to shot. The storyboard hands over each title with the shot it belongs to (a line
"Chữ trên màn hình · góc N: …" in ``posting``). This module keeps the titles as entries the editor can change and,
at export, sets them in the website's own type (Inter Display for the main line, Inter for a small line), inside
the area a phone feed leaves free, over a soft shade, and fades them in and out with their shot.

Writing a title: ``|`` starts a new line, a line that begins with ``^`` is set small (a kicker above or a note
below), and ``*words*`` are set in the accent colour.

Apart from the font list in ``workshop.brand`` the module has no workshop imports, so it can be tested on its own.
"""

from __future__ import annotations

import re
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from workshop import brand

PLACES = ("upper", "middle", "lower")
MAX_TITLES = 24
MAX_TEXT = 160
FADE_IN, FADE_OUT = 0.25, 0.2        # seconds
SHORTEST = 1.2                       # seconds a title stays up at least, when the film has that much left
READING = (0.9, 0.28, 4.5)           # seconds: base, per word, most
FONT_DIR = Path(__file__).with_name("ui") / "brand" / "fonts"
HEAD_FONTS = ("InterDisplay-ExtraBold.woff2", "InterDisplay-ExtraBold.woff", "Inter-Bold.woff2", "Inter-Bold.woff",
              "Inter-SemiBold.woff")
NOTE_FONTS = ("Inter-SemiBold.woff2", "Inter-SemiBold.woff", "Inter-Bold.woff")
POSTING_LINE = re.compile(r"^\s*chữ trên màn hình\s*[·\-:]?\s*góc\s*(\d+)\s*(?:,[^:]*)?:\s*(.+?)\s*$", re.IGNORECASE)
CONTROL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f]")


class TitleError(Exception):
    pass


# ---------- entries ----------

def tidy(text) -> str:
    """One title as typed, without control characters or doubled spaces."""
    text = CONTROL.sub(" ", str(text or "")).replace("\n", "|")
    return re.sub(r"[ \t]+", " ", text).strip(" |")[:MAX_TEXT].strip()


def from_posting(posting: str, shot_ids: list[str]) -> list[dict]:
    """Titles the storyboard handed over: one entry per "Chữ trên màn hình · góc N: …" line that names a real shot."""
    entries = []
    for line in str(posting or "").splitlines():
        match = POSTING_LINE.match(line)
        if not match:
            continue
        number, text = int(match.group(1)), tidy(match.group(2).strip("\"“”"))
        if 1 <= number <= len(shot_ids) and text and len(entries) < MAX_TITLES:
            entries.append({"id": f"T{len(entries) + 1:02}", "shot": shot_ids[number - 1], "text": text, "place": "lower"})
    return entries


def current(state: dict) -> list[dict]:
    """The project's titles: the editor's list once saved, until then the storyboard's hand-over."""
    if isinstance(state.get("titles"), list):
        return state["titles"]
    shots = state.get("shots") or []
    left_out = {shot["id"] for shot in shots if shot.get("omitted")}
    # The storyboard numbers its shots as planned: leaving a shot out later does not renumber the others.
    return [entry for entry in from_posting(state.get("posting", ""), [shot["id"] for shot in shots])
            if entry["shot"] not in left_out]


def clean_entries(entries, shot_ids: list[str]) -> list[dict]:
    """Entries from the editor, checked. Raises TitleError with a message for the editor."""
    if not isinstance(entries, list) or len(entries) > MAX_TITLES:
        raise TitleError(f"Mỗi phim có tối đa {MAX_TITLES} dòng chữ ghép.")
    known = set(shot_ids)
    result = []
    for entry in entries:
        text = tidy(entry.get("text"))
        if not text:
            continue
        if entry.get("shot") not in known:
            raise TitleError("Có dòng chữ ghép trỏ tới góc quay không còn trong phim.")
        place = entry.get("place") if entry.get("place") in PLACES else "lower"
        result.append({"id": f"T{len(result) + 1:02}", "shot": entry["shot"], "text": text, "place": place})
    return result


# ---------- when each title is on screen ----------

def reading_frames(text: str, fps: int) -> int:
    words = len(re.findall(r"\w+", text.replace("|", " ")))
    base, each, most = READING
    return round(min(most, base + each * words) * fps)


def schedule(entries: list[dict], timing: dict, fps: int) -> list[dict]:
    """Give each title its first and last frame on the timeline.

    A title comes up just after its shot has cut in and leaves before the next shot cuts in. On a shot too short
    to read it, it stays up over the following shots, but never past the next title set in the same place.
    """
    by_shot = {entry["id"]: (index, entry) for index, entry in enumerate(timing["entries"])}
    total = timing["frames"]
    placed = []
    for item in entries:
        if item["shot"] not in by_shot or not item["text"].strip():
            continue
        index, entry = by_shot[item["shot"]]
        following = timing["entries"][index + 1] if index + 1 < len(timing["entries"]) else None
        start = entry["start"] + entry["overlap"] + 2
        end = (following["start"] if following else entry["end"]) - 2
        placed.append({**item, "start": start, "end": end})
    placed.sort(key=lambda item: item["start"])
    # Titles of one shot in one place share its window, one after the other.
    groups: dict[tuple, list[dict]] = {}
    for item in placed:
        groups.setdefault((item["shot"], item["place"]), []).append(item)
    for members in groups.values():
        if len(members) > 1:
            first, last = members[0]["start"], members[0]["end"]
            share = (last - first) / len(members)
            for position, member in enumerate(members):
                member["start"] = round(first + share * position) + (2 if position else 0)
                member["end"] = round(first + share * (position + 1))
    placed.sort(key=lambda item: item["start"])
    for position, item in enumerate(placed):
        wanted = max(round(SHORTEST * fps), reading_frames(item["text"], fps))
        if item["end"] - item["start"] < wanted:
            later = [other["start"] for other in placed[position + 1:] if other["place"] == item["place"] and other["start"] > item["start"]]
            limit = min([total - 1] + [start - 3 for start in later])
            item["end"] = max(item["end"], min(item["start"] + wanted, limit))
    return [item for item in placed if item["end"] - item["start"] >= round(0.5 * fps)]


# ---------- drawing ----------

def _load(names: tuple[str, ...], size: int, text: str) -> ImageFont.FreeTypeFont | None:
    """The first font of the list that opens and has every character of the text, else a system font that does."""
    for name in names:
        path = FONT_DIR / name
        if path.is_file():
            try:
                font = ImageFont.truetype(str(path), size)
            except OSError:      # WOFF2 needs a FreeType built with Brotli
                continue
            if brand._covers(font, text):
                return font
    return brand._font(size, text)


def parse(text: str) -> list[dict]:
    """Lines of a title: ``{"small": bool, "words": [(word, emphasised)]}``."""
    lines = []
    for raw in tidy(text).split("|"):
        raw = raw.strip()
        if not raw:
            continue
        small = raw.startswith("^")
        raw = raw.lstrip("^ ").strip()
        words, strong = [], False
        for index, chunk in enumerate(raw.split("*")):
            strong = index % 2 == 1
            words += [(word, strong) for word in chunk.split()]
        if words:
            lines.append({"small": small, "words": words})
    return lines


def _fill(words: list[tuple[str, bool]], font: ImageFont.FreeTypeFont, limit: float) -> list[list[tuple[str, bool]]]:
    space = font.getlength(" ")
    rows, row, width = [], [], 0.0
    for word in words:
        length = font.getlength(word[0])
        if row and width + space + length > limit:
            rows.append(row)
            row, width = [], 0.0
        width += (space if row else 0) + length
        row.append(word)
    return rows + [row] if row else rows


def wrap(words: list[tuple[str, bool]], font: ImageFont.FreeTypeFont, limit: float) -> list[list[tuple[str, bool]]]:
    """Break into as few rows as fit the width, then narrow the rows until they are close to even: a title with
    one long row and one orphan word reads badly."""
    rows = _fill(words, font, limit)
    if len(rows) < 2:
        return rows
    low, high = limit / len(rows) * 0.7, limit
    for _ in range(12):
        middle = (low + high) / 2
        if len(_fill(words, font, middle)) <= len(rows):
            high = middle
        else:
            low = middle
    return _fill(words, font, high)


def _row_width(row: list[tuple[str, bool]], font: ImageFont.FreeTypeFont) -> float:
    return sum(font.getlength(word) for word, _ in row) + font.getlength(" ") * (len(row) - 1)


def accent_colour(colours: list[str] | None) -> tuple[int, int, int] | None:
    """A brand colour bright enough to read over the shaded picture, or None (emphasis is then underlined)."""
    for colour in colours or []:
        try:
            red, green, blue = (int(colour[i:i + 2], 16) for i in (1, 3, 5))
        except (ValueError, TypeError):
            continue
        if 0.2126 * red + 0.7152 * green + 0.0722 * blue >= 150 and max(red, green, blue) - min(red, green, blue) >= 40:
            return red, green, blue
    return None


def layout(text: str, size: tuple[int, int], place: str = "lower", *, clear_top: bool = True) -> dict | None:
    """Fonts, rows and position of one title, or None when no font has its characters.

    The side margins and the vertical bands keep the title off a phone feed's interface: the tabs at the top, the
    button column and the caption at the bottom. ``clear_top`` leaves room for a corner logo above an upper title.
    """
    width, height = size
    vertical = height > width
    lines = parse(text)
    if not lines:
        return None
    everything = " ".join(word for line in lines for word, _ in line["words"])
    limit = width * (0.8 if vertical else 0.7)
    base = round(width * 0.076) if vertical else round(height * 0.088)
    for step in range(8):
        head_size = max(18, round(base * (1 - 0.06 * step)))
        note_size = max(14, round(head_size * 0.44))
        head, note = _load(HEAD_FONTS, head_size, everything), _load(NOTE_FONTS, note_size, everything)
        if not head or not note:
            return None
        rows = []
        for line in lines:
            font = note if line["small"] else head
            rows += [{"small": line["small"], "words": row, "font": font, "width": _row_width(row, font)}
                     for row in wrap(line["words"], font, limit)]
        if len([row for row in rows if not row["small"]]) <= 3 and max(row["width"] for row in rows) <= limit:
            break
    y = 0.0
    for index, row in enumerate(rows):
        ascent, descent = row["font"].getmetrics()
        leading = 1.38 if row["small"] else 1.1
        if index and row["small"] != rows[index - 1]["small"]:
            y += head_size * 0.18
        row["baseline"] = y + ascent
        y += (ascent + descent) * leading
    block = y - (rows[-1]["font"].getmetrics()[0] + rows[-1]["font"].getmetrics()[1]) * ((1.38 if rows[-1]["small"] else 1.1) - 1)
    if place == "upper":
        top = height * ((0.165 if clear_top else 0.12) if vertical else (0.17 if clear_top else 0.1))
    elif place == "middle":
        top = height * (0.46 if vertical else 0.5) - block / 2
    else:
        top = height * (0.76 if vertical else 0.87) - block
    return {"rows": rows, "top": top, "height": block, "head": head_size}


def render(text: str, size: tuple[int, int], place: str, destination: Path, *,
           clear_top: bool = True, accent: tuple[int, int, int] | None = None) -> bool:
    """Draw one title as a transparent picture the size of the frame. False when no font has its characters."""
    plan = layout(text, size, place, clear_top=clear_top)
    if not plan:
        return False
    width, height = size
    canvas = Image.new("RGBA", size, (0, 0, 0, 0))
    # A soft shade behind the lines, fading out above and below them.
    reach = plan["head"] * 1.5
    first, last = plan["top"] - reach, plan["top"] + plan["height"] + reach
    column = []
    for y in range(height):
        if y < first or y > last:
            column.append(0)
        else:
            edge = min(y - first, last - y) / reach
            column.append(round(92 * min(1.0, edge) ** 1.6))
    shade = Image.new("L", (1, height))
    shade.putdata(column)
    canvas.paste((0, 0, 0, 255), (0, 0, width, height), shade.resize(size))
    ink = Image.new("L", size, 0)
    pen = ImageDraw.Draw(ink)
    marks = []      # (x, baseline, word, font, emphasised, small)
    for row in plan["rows"]:
        x = (width - row["width"]) / 2
        space = row["font"].getlength(" ")
        for word, strong in row["words"]:
            marks.append((x, plan["top"] + row["baseline"], word, row["font"], strong, row["small"]))
            pen.text((x, plan["top"] + row["baseline"]), word, font=row["font"], fill=255, anchor="ls")
            x += row["font"].getlength(word) + space
    shadow = ink.filter(ImageFilter.GaussianBlur(max(2.0, plan["head"] * 0.09))).point(lambda value: round(value * 0.62))
    offset = max(1, round(plan["head"] * 0.045))
    canvas.paste((0, 0, 0, 255), (0, offset), shadow)
    draw = ImageDraw.Draw(canvas)
    for x, baseline, word, font, strong, small in marks:
        colour = (accent if strong and accent else (255, 255, 255)) + ((224,) if small else (255,))
        draw.text((x, baseline), word, font=font, fill=colour, anchor="ls")
        if strong and not accent:      # no readable brand colour: underline the emphasised words instead
            thickness = max(2, round(font.size * 0.06))
            under = baseline + font.size * 0.14
            draw.rectangle((x, under, x + font.getlength(word), under + thickness), fill=(255, 255, 255, 255))
    destination.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(destination, "PNG")
    return True


# ---------- export ----------

def plan_export(state: dict, shots: list[dict], timing: dict, fps: int, *, places: tuple[str, ...] | None = None) -> list[dict]:
    """Titles the export will composite on these shots, with their frames. Empty when there are none."""
    included = {shot["id"] for shot in shots}
    entries = [entry for entry in current(state) if entry.get("shot") in included and (places is None or entry.get("place") in places)]
    return schedule(entries, timing, fps)


def composite(ffmpeg, scratch: Path, video: Path, frames: int, fps: int, size: tuple[int, int], plan: list[dict], *,
              clear_top: bool = True, colours: list[str] | None = None) -> tuple[Path, int]:
    """Composite the scheduled titles on the stitched picture. Returns the new picture and how many titles were set.

    Each title is a transparent picture that fades in while it rises a few pixels, holds, and fades out.
    ``ffmpeg`` is ``workshop.media.ffmpeg``. A title no font can set (a script the fonts do not cover) is left out:
    wrong glyphs are worse than none.
    """
    accent = accent_colour(colours)
    inputs = ["-i", str(video)]
    graph = [f"[0:v]format=yuv420p,settb=1/{fps},setpts=N[b0]"]
    done = 0
    rise = max(4, round(min(size) * 0.012))
    for item in plan:
        picture = scratch / f"title-{done:02}.png"
        if not render(item["text"], size, item["place"], picture, clear_top=clear_top, accent=accent):
            continue
        length = max(2, min(item["end"], frames - 1) - item["start"])
        fade_in = max(1, min(round(FADE_IN * fps), length // 3))
        fade_out = max(1, min(round(FADE_OUT * fps), length // 3))
        index = done + 1
        inputs += ["-loop", "1", "-framerate", str(fps), "-t", f"{(length + 2) / fps:.6f}", "-i", str(picture)]
        graph.append(f"[{index}:v]format=rgba,fps={fps},settb=1/{fps},setpts=N,trim=end_frame={length},"
                     f"fade=t=in:s=0:n={fade_in}:alpha=1,fade=t=out:s={length - fade_out}:n={fade_out}:alpha=1,"
                     f"setpts=N+{item['start']}[t{index}]")
        graph.append(f"[b{done}][t{index}]overlay=x=0:y='if(lt(n,{item['start'] + fade_in}),"
                     f"{rise}*pow(1-(n-{item['start']})/{fade_in},2),0)':eof_action=pass:format=auto,"
                     f"format=yuv420p,settb=1/{fps},setpts=N[b{index}]")
        done += 1
    if not done:
        return video, 0
    graph.append(f"[b{done}]trim=end_frame={frames},setpts=N/{fps}/TB[picture]")
    output = scratch / "titled.mp4"
    ffmpeg(*inputs, "-filter_complex", ";".join(graph), "-map", "[picture]", "-an", "-r", str(fps),
           "-c:v", "libx264", "-preset", "fast", "-crf", "16", "-pix_fmt", "yuv420p",
           "-video_track_timescale", "12288", str(output), timeout=1200)
    return output, done
