"""Persistent project state and the canonical OpenMontage storyboard projection."""

from __future__ import annotations

import hashlib
import json
import os
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path

from lib.checkpoint import init_project
from lib.paths import PROJECTS_DIR
from workshop import brand, quality, titles

FPS = 24
# Workshop transition kind -> FFmpeg xfade name. "cut" joins shots with no overlap and no filter.
XFADE = {
    "dissolve": "fade", "black": "fadeblack", "white": "fadewhite",
    "slideleft": "slideleft", "slideright": "slideright", "slideup": "slideup", "slidedown": "slidedown",
    "wipeleft": "wipeleft", "wiperight": "wiperight", "zoom": "zoomin",
    "circleopen": "circleopen", "circleclose": "circleclose", "radial": "radial",
    "blur": "hblur", "pixel": "pixelize",
}
TRANSITIONS = {"cut", *XFADE}
DEFAULT_PIPELINE = "cinematic"


class WorkshopError(Exception):
    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.status = status


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def make_id() -> str:
    return uuid.uuid4().hex[:12]


def write_json(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.{make_id()}.tmp")
    try:
        temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def read_workshop_state(path: Path) -> dict:
    state = read_json(path)
    if not state.get("pipeline_type"):
        marker = path.with_name("project.json")
        if marker.is_file():
            try:
                state["pipeline_type"] = read_json(marker).get("pipeline_type")
            except (OSError, ValueError, AttributeError):
                pass
        state["pipeline_type"] = state.get("pipeline_type") or DEFAULT_PIPELINE
    return state


def folder(project_id: str) -> Path:
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,63}", project_id):
        raise WorkshopError("Mã dự án không hợp lệ.", 404)
    location = PROJECTS_DIR / project_id
    if not location.resolve().is_relative_to(PROJECTS_DIR.resolve()):
        raise WorkshopError("Không tìm thấy dự án.", 404)
    return location


def local(directory: Path, relative: str) -> Path:
    location = (directory / relative).resolve()
    if not location.is_relative_to(directory.resolve()):
        raise WorkshopError("Tệp phải nằm trong thư mục dự án.")
    return location


def new_project(
    title: str,
    brief: str,
    aspect: str,
    duration: int,
    model: str,
    mode: str,
    project_id: str | None = None,
    pipeline_type: str = DEFAULT_PIPELINE,
) -> tuple[Path, dict]:
    project_id = project_id or f"phim-{make_id()}"
    directory = folder(project_id)
    if directory.exists():
        raise WorkshopError("Dự án này đã tồn tại.", 409)
    init_project(project_id, title=title, pipeline_type=pipeline_type)
    state = {
        "version": 1, "id": project_id, "title": title, "brief": brief,
        "aspect": aspect, "duration": duration, "model": model, "mode": mode,
        "pipeline_type": pipeline_type,
        "created": now(), "updated": now(), "revision": 0, "approved": mode == "local",
        "bible": "", "scenes": [], "shots": [], "library": [],
        "exports": [], "job": None, "vertexRuns": [],
    }
    save(directory, state)
    return directory, state


def load(project_id: str) -> tuple[Path, dict]:
    directory = folder(project_id)
    path = directory / "workshop.json"
    if not path.is_file():
        raise WorkshopError("Không tìm thấy dự án trong Xưởng Dựng.", 404)
    return directory, read_workshop_state(path)


def save(directory: Path, state: dict, *, storyboard: bool = False) -> None:
    state["updated"] = now()
    state["revision"] += 1
    write_json(directory / "workshop.json", state)
    if storyboard and state["mode"] != "native":
        sync_backlot(directory, state)


def image_ref(state: dict, asset_id: str | None) -> dict | None:
    for asset in state["library"]:
        if asset["id"] == asset_id and asset["kind"] == "image":
            return asset
    return None


def get_shot(state: dict, shot_id: str) -> dict:
    for shot in state["shots"]:
        if shot["id"] == shot_id:
            return shot
    raise WorkshopError("Không tìm thấy góc quay.", 404)


def default_shot(shot_id: str, scene_id: str, title: str, seconds: float) -> dict:
    return {
        "id": shot_id, "scene": scene_id, "title": title, "seconds": seconds,
        "picture": "", "opening": "", "action": "", "camera": "", "sound": "",
        "dialogue": "", "continuity": "", "risk": "", "check": "", "avoid": "",
        "first": None, "last": None, "references": [], "takes": [], "selected": None,
        "omitted": False, "trim": None,
        # Send the real photos among references to Veo 3.1 as reference images instead of the frames (editor's choice).
        "veoReferences": False,
        # A shot built from a real picture (a screen capture) with a slow move, without a model: the picture's id.
        "still": None, "move": "in",
    }


def next_shot_id(state: dict) -> str:
    maximum = max((int(shot["id"].split("-")[1]) for shot in state["shots"]), default=0)
    return f"SH-{maximum + 1:02}"


def selected_take(shot: dict) -> dict | None:
    return next((take for take in shot["takes"] if take["id"] == shot["selected"]), None)


def cut_range(shot: dict, take: dict | None = None) -> tuple[float, float]:
    """The part of the take that the edit uses, in seconds of the take.

    A manual trim wins. Without one, a shot that carries a planned cut length (``cut``, from an edit recipe or the
    storyboard) keeps that much from the start: models make clips of 3 to 8 seconds or more, while a fast edit
    holds a shot for one or two. Without either, the whole take plays.
    """
    if shot.get("trim"):
        return shot["trim"][0], shot["trim"][1]
    take = take or selected_take(shot)
    length = take["seconds"] if take else shot["seconds"]
    planned = shot.get("cut")
    return (0, min(length, planned)) if planned else (0, length)


def cut_duration(shot: dict) -> float:
    start, end = cut_range(shot)
    return round(end - start, 3)


def active_shots(state: dict) -> list[dict]:
    return [shot for shot in state["shots"] if not shot["omitted"]]


def timeline(shots: list[dict]) -> dict:
    """Calculate frame-accurate overlaps against the active sequence."""
    end = 0
    entries, issues = [], []
    for shot in shots:
        frames = max(1, round(cut_duration(shot) * FPS))
        transition = shot.get("transition") or {"kind": "cut", "seconds": 0}
        kind = transition["kind"] if entries else "cut"
        overlap = round(transition["seconds"] * FPS) if kind != "cut" else 0
        if overlap:
            prior = entries[-1]
            if overlap >= frames or overlap + prior["overlap"] >= prior["frames"]:
                issues.append(f'{prior["id"]} → {shot["id"]}: rút ngắn chuyển cảnh hoặc nới điểm cắt.')
                kind, overlap = "cut", 0
        start = end - overlap
        end = start + frames
        entries.append({
            "id": shot["id"], "start": start, "end": end, "frames": frames,
            "transition": kind, "overlap": overlap,
        })
    return {"fps": FPS, "frames": end, "entries": entries, "issues": issues}


def audio_mix(state: dict) -> dict:
    if "audioMix" in state:
        return state["audioMix"]
    music = next((asset for asset in reversed(state["library"]) if asset["role"] == "music"), None)
    return {"sourceVolume": 100, "duckMusic": True, "normalize": False, "tracks": [] if not music else [
        {"id": f'auto-{music["id"]}', "asset": music["id"], "role": "music", "at": 0,
         "volume": 16, "fadeIn": 0, "fadeOut": 1.5, "loop": True},      # the music eases out, it does not cut off
    ]}


def cut_key(state: dict, shots: list[dict] | None = None, *, titling: bool = True) -> str:
    """Short fingerprint of what an export renders: the shots in order with their chosen takes, cut points and
    transitions, the sound mix, the titles, the logo and its placement, and the subtitle file.

    Each export made by the workshop keeps the key of the edit it came from. When the current edit's key differs,
    that export no longer shows the current film: the viewer and the export list say so, so that nobody sends the
    customer a cut made before the latest changes (04/12/2026: after the demo's first review cut a title was moved off
    the bottle's label, and the viewer went on playing the first cut as "Cả phim" with nothing to say it was out of date).
    """
    shots = active_shots(state) if shots is None else shots
    logo = brand.logo_asset(state)
    subtitle = next((asset["id"] for asset in reversed(state["library"]) if asset["role"] == "subtitle"), None)
    data = {
        "aspect": state["aspect"],
        "shots": [[shot["id"], shot.get("selected"), list(cut_range(shot)), shot.get("transition"), shot.get("sourceVolume", 100)]
                  for shot in shots],
        "timeline": timeline(shots)["entries"], "mix": audio_mix(state), "titles": titles.current(state) if titling else [],
        "branding": brand.settings(state), "logo": logo["id"] if logo else None, "subtitle": subtitle,
    }
    return hashlib.sha1(json.dumps(data, sort_keys=True, ensure_ascii=False, default=str).encode("utf-8")).hexdigest()[:16]


def public_state(state: dict, running: bool = False) -> dict:
    from workshop import control      # imported here: control reads the prompts, and the prompt module imports this one

    public = {key: value for key, value in state.items() if key != "vertexRuns"}
    public["control"] = control.report(state)       # what stands in the way of sending each shot to a model
    public["audioMix"] = audio_mix(state)
    public["branding"] = brand.settings(state)      # logo placement in force (customer's choice, or the default)
    public["publishing"] = brand.publishing(state)  # where the film is posted and what to check when posting
    public["timeline"] = timeline(active_shots(state))
    public["titles"] = titles.current(state)        # on-screen titles the export composites
    public["review"] = quality.summary(active_shots(state), selected_take)     # take review counts for the export
    public["cutKey"] = cut_key(state)               # compared with each export's own key: is that film still the current cut?
    public["job"] = dict(state["job"]) if state["job"] else None
    if public["job"] and public["job"]["state"] == "running" and not running:
        public["job"].update(state="interrupted", detail="Tác vụ dừng khi ứng dụng đóng.")
    public["recoveries"] = [
        {"shot": run["shot"], "kind": run["kind"], "id": run["id"], "state": run["state"]}
        for run in state["vertexRuns"] if run["state"] in {"sending", "unknown", "accepted", "downloaded"}
    ]
    return public


def poster_for(state: dict) -> str | None:
    exports = state["exports"]
    if exports and exports[-1].get("poster"):
        return exports[-1]["poster"]
    for shot in active_shots(state):
        take = selected_take(shot)
        if take:
            return take.get("poster")
        ref = image_ref(state, shot.get("first"))
        if ref:
            return ref["path"]
    return None


def projects() -> list[dict]:
    if not PROJECTS_DIR.exists():
        return []
    result = []
    for marker in PROJECTS_DIR.glob("*/workshop.json"):
        if not marker.resolve().is_relative_to(PROJECTS_DIR.resolve()):
            continue
        state = read_workshop_state(marker)
        shots = active_shots(state)
        result.append({
            "id": state["id"], "title": state["title"], "updated": state["updated"],
            "shotCount": len(shots), "seconds": round(timeline(shots)["frames"] / FPS, 2),
            "ready": sum(bool(selected_take(s)) for s in shots), "poster": poster_for(state),
            "exported": bool(state["exports"]), "demo": state.get("demo", False),
            "mode": state["mode"], "pipeline_type": state["pipeline_type"],
        })
    return sorted(result, key=lambda item: (item["demo"], item["updated"]), reverse=True)


def sync_backlot(directory: Path, state: dict) -> None:
    """Use the upstream scene-plan and asset-manifest formats for the live board."""
    shots = active_shots(state)
    timing = timeline(shots)
    board_shots, assets, cuts = [], [], []
    for shot, entry in zip(shots, timing["entries"]):
        start, end = (round(entry[k] / FPS, 6) for k in ("start", "end"))
        board_shots.append({
            "id": shot["id"], "type": "generated" if state["mode"] == "ai" else "broll",
            "description": f'{shot["title"]} · {shot["picture"]}'.rstrip(" ·"),
            "start_seconds": start, "end_seconds": end,
            "framing": shot["opening"], "movement": shot["camera"],
            "shot_intent": shot["action"],
            "transition_in": entry["transition"],
        })
        chosen = selected_take(shot)
        ordered = [take for take in shot["takes"] if take != chosen]
        if chosen:
            ordered.append(chosen)
            left, right = cut_range(shot, chosen)
            cuts.append({
                "id": shot["id"], "source": chosen["path"], "in_seconds": left, "out_seconds": right,
                "transition_in": "fade" if entry["transition"] == "black" else entry["transition"],
                "transition_duration": round(entry["overlap"] / FPS, 6),
            })
        elif ref := image_ref(state, shot["first"]):
            assets.append({"id": ref["id"], "scene_id": shot["id"], "type": "image", "path": ref["path"]})
        for take in ordered:
            assets.append({
                "id": take["id"], "scene_id": shot["id"], "type": "video", "path": take["path"],
                "duration_seconds": take["seconds"], "model": take.get("model"),
                "source_tool": take.get("source", "workshop"),
            })
    write_json(directory / "artifacts" / "scene_plan.json", {
        "version": "1.0", "scenes": board_shots, "metadata": {"total_duration_seconds": timing["frames"] / FPS},
    })
    write_json(directory / "artifacts" / "asset_manifest.json", {"version": "1.0", "assets": assets})
    write_json(directory / "artifacts" / "edit_decisions.json", {
        "version": "1.0", "cuts": cuts, "render_runtime": "ffmpeg",
        "metadata": {"workshop_mix": audio_mix(state), "duration_seconds": timing["frames"] / FPS},
    })
