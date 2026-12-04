"""Loopback API and UI. The upstream Backlot remains available at / and /p/."""

from __future__ import annotations

import os
import tempfile
import zipfile
from pathlib import Path
from typing import Literal
from xml.etree.ElementTree import ParseError

from fastapi import File, Form, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, ConfigDict, Field
from starlette.staticfiles import StaticFiles

from backlot.server import create_app as create_backlot
from lib.paths import REPO_ROOT
from workshop import __version__
from workshop import auth, brand, captions, control, jobs, llm, media, planning, project, quality, recipes, titles, vertex
from workshop.project import WorkshopError

UI = Path(__file__).with_name("ui")
VIDEO = {".mp4", ".mov", ".mkv", ".webm", ".m4v"}
IMAGE = {".jpeg", ".jpg", ".png", ".webp"}
AUDIO = {".mp3", ".wav", ".m4a", ".aac", ".ogg", ".flac"}
ROLES = {
    "character": IMAGE, "location": IMAGE, "prop": IMAGE, "frame": IMAGE, "reference": IMAGE, "logo": IMAGE,
    # A mood picture guides the look only; a real screen capture is shown as it is and never given to a model.
    brand.STYLE: IMAGE, brand.SCREEN: IMAGE,
    "script": {".docx", ".txt"}, "music": AUDIO, "voice": AUDIO, "sfx": AUDIO, "audio": AUDIO,
    "subtitle": {".srt"}, "footage": VIDEO, "take": VIDEO,
}


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, allow_inf_nan=False)


class CaptionRequest(Input):
    language: Literal["vi", "en", "ja"]
    source: str | None = Field(default=None, max_length=350)


class NewProject(Input):
    title: str = Field(min_length=1, max_length=140)
    brief: str = Field(default="", max_length=22_000)
    aspect: Literal["16:9", "9:16"] = "16:9"
    duration: int = Field(default=24, ge=4, le=180)
    model: str = vertex.OMNI
    mode: Literal["ai", "local"] = "ai"
    recipe: str | None = Field(default=None, max_length=40)      # edit recipe the storyboard follows (workshop.recipes)


class ShotFields(Input):
    title: str = Field(min_length=1, max_length=140)
    seconds: float = Field(ge=.2, le=300)
    picture: str = Field(default="", max_length=3000)
    opening: str = Field(default="", max_length=3000)
    action: str = Field(default="", max_length=3000)
    camera: str = Field(default="", max_length=3000)
    sound: str = Field(default="", max_length=3000)
    dialogue: str = Field(default="", max_length=3000)
    continuity: str = Field(default="", max_length=3000)
    risk: str = Field(default="", max_length=3000)
    check: str = Field(default="", max_length=3000)
    avoid: str = Field(default="", max_length=3000)
    first: str | None = None
    last: str | None = None
    references: list[str] = Field(default_factory=list, max_length=3)
    # Send the real photos among references to Veo 3.1 as reference images, in place of the frames (planning.clip_references).
    veoReferences: bool = False
    still: str | None = None                        # a real picture this shot is built from, without a model
    move: Literal[planning.MOVES] = "in"            # how that picture moves


class ShotAction(Input):
    action: Literal["select", "omit", "keep", "up", "down", "trim", "split", "transition", "audio"]
    take: str | None = None
    start: float | None = None
    end: float | None = None
    transition: Literal[tuple(sorted(project.TRANSITIONS))] | None = None
    seconds: float = Field(default=.5, ge=0, le=3)
    volume: int = Field(default=100, ge=0, le=100)


class SoundTrack(Input):
    id: str = Field(min_length=1, max_length=48)
    asset: str = Field(min_length=1, max_length=48)
    role: Literal["speech", "music", "sfx"]
    at: float = Field(ge=0, le=3600)
    volume: int = Field(ge=0, le=100)
    fadeIn: float = Field(default=0, ge=0, le=15)
    fadeOut: float = Field(default=0, ge=0, le=15)
    loop: bool = False


class SoundMix(Input):
    sourceVolume: int = Field(default=100, ge=0, le=100)
    duckMusic: bool = True
    normalize: bool = False
    tracks: list[SoundTrack] = Field(default_factory=list, max_length=40)


class PlanRequest(Input):
    brief: str = Field(min_length=3, max_length=22_000)


class CloudRequest(Input):
    kind: Literal["take", "frame", "draft"]
    shot: str | None = None


class CloudStart(CloudRequest):
    revision: int
    confirm: Literal[True]
    cloud_project: str
    override: bool = False      # send although the prompt control found a blocking issue; written to the project
    reason: str = Field(default="", max_length=300)


class TitleEntry(Input):
    shot: str = Field(min_length=1, max_length=16)
    text: str = Field(default="", max_length=titles.MAX_TEXT)
    place: Literal[titles.PLACES] = "lower"


class TitleList(Input):
    titles: list[TitleEntry] = Field(default_factory=list, max_length=titles.MAX_TITLES)


class RecipeRequest(Input):
    recipe: str | None = Field(default=None, max_length=40)
    fit: bool = False      # also set each shot's cut length to the recipe's


class ReviewInput(Input):
    take: str = Field(min_length=1, max_length=48)
    marks: dict[str, Literal[quality.MARKS]] = Field(default_factory=dict)
    note: str = Field(default="", max_length=quality.NOTE_LIMIT)


class ReviewRequest(Input):
    take: str = Field(min_length=1, max_length=48)


class ExportRequest(Input):
    label: str = Field(default="Bản phim", min_length=1, max_length=140)
    last: str | None = None
    titles: bool = True            # composite the project's on-screen titles
    allowFailed: bool = False      # export although a take in use failed its review
    # Logo of the brand at export. None keeps the project's setting (from the customer's answer on the website).
    watermark: bool | None = None
    endCard: bool | None = None
    corner: Literal[brand.CORNERS] | None = None


class SettingsInput(Input):
    project: str = Field(max_length=64)
    credential: str = Field(default="", max_length=1024)


def edit_project(project_id: str) -> tuple[Path, dict]:
    jobs.require_idle(project_id)
    return project.load(project_id)


def known_recipe(recipe_id: str | None) -> str | None:
    if recipe_id and not recipes.get(recipe_id):
        raise WorkshopError("Không có mẫu dựng này.", 404)
    return recipe_id or None


def take_of(shot: dict, take_id: str) -> dict:
    take = next((item for item in shot["takes"] if item["id"] == take_id), None)
    if not take:
        raise WorkshopError("Không tìm thấy take.", 404)
    return take


def update_shot(state: dict, shot: dict, fields: ShotFields) -> None:
    data = fields.model_dump()
    for ref in [data["first"], data["last"], *data["references"]]:
        asset = project.image_ref(state, ref) if ref is not None else None
        if ref is not None and not asset:
            raise WorkshopError("Ảnh đã chọn không có trong thư viện.")
        if asset and asset.get("role") == brand.ROLE:
            raise WorkshopError("Logo được ghép vào phim ở bước xuất. Hãy chọn ảnh khác làm ảnh đầu, ảnh cuối hoặc tham chiếu.")
        if asset and asset.get("role") == brand.SCREEN:
            raise WorkshopError("Ảnh chụp màn hình thật không gửi cho model: AI sẽ vẽ lại sai giao diện. "
                                "Hãy chọn ảnh này ở mục Dựng từ ảnh thật của góc quay.")
        if asset and asset.get("role") == brand.STYLE and ref in (data["first"], data["last"]):
            raise WorkshopError("Ảnh phong cách chỉ dùng làm tham chiếu về màu và ánh sáng, không làm ảnh đầu hay ảnh cuối.")
    if data["last"] and not data["first"]:
        raise WorkshopError("Cần một ảnh đầu khi chọn ảnh cuối.")
    if data["still"] is not None:
        picture = project.image_ref(state, data["still"])
        if not picture or picture.get("role") in (brand.ROLE, brand.STYLE):
            raise WorkshopError("Hãy chọn một ảnh thật trong thư viện (ảnh chụp màn hình hoặc ảnh sản phẩm) để dựng góc này.")
        # the picture is shown as it is: no frame, no model
        data.update(first=None, last=None, references=[], veoReferences=False)
    shot.update(data)


def split_at(state: dict, shot: dict, point: float | None) -> None:
    take = project.selected_take(shot)
    if not take or point is None:
        raise WorkshopError("Hãy chọn take và vị trí tách.")
    start, end = project.cut_range(shot, take)
    point = round(point * project.FPS) / project.FPS
    if point - start < .2 or end - point < .2:
        raise WorkshopError("Vị trí tách phải để lại ít nhất 0,2 giây ở hai bên.")
    right = {**shot, "title": f'{shot["title"][:130]} · tiếp', "id": project.next_shot_id(state),
             "transition": {"kind": "cut", "seconds": 0}, "trim": [point, end]}
    shot["trim"] = [start, point]
    state["shots"].insert(state["shots"].index(shot) + 1, right)


def set_transition(state: dict, shot: dict, payload: ShotAction) -> None:
    kind = payload.transition or "cut"
    duration = 0 if kind == "cut" else round(payload.seconds * project.FPS) / project.FPS
    active = project.active_shots(state)
    if kind != "cut" and (not active or shot not in active[1:] or duration < .125):
        raise WorkshopError("Cần góc đứng trước và ít nhất 0,125 giây để chuyển chồng hình.")
    shot["transition"] = {"kind": kind, "seconds": duration}
    issues = project.timeline(active)["issues"]
    if kind != "cut" and any(shot["id"] in issue for issue in issues):
        raise WorkshopError(next(issue for issue in issues if shot["id"] in issue))


def cloud_selection(state: dict, body: CloudRequest) -> list[dict]:
    if not state["approved"]:
        raise WorkshopError("Hãy duyệt storyboard trước khi gửi lượt tạo.")
    if body.kind == "draft":
        if body.shot:
            raise WorkshopError("Bản nháp tự động dùng toàn bộ dòng thời gian.")
        shots = project.active_shots(state)
    elif body.shot:
        shots = [project.get_shot(state, body.shot)]
    elif body.kind == "take":
        shots = [shot for shot in project.active_shots(state) if not shot["takes"]]
    else:
        raise WorkshopError("Hãy chọn góc để tạo khung đầu.")
    if not shots:
        raise WorkshopError("Các góc đang dùng đều có take để xem.")
    if any(shot["omitted"] for shot in shots):
        raise WorkshopError("Hãy đưa góc quay trở lại bản dựng trước khi tạo.")
    generated = [s for s in shots if not s["takes"]] if body.kind == "draft" else shots
    missing_frames = [s for s in generated if draft_needs_frame(state, s)]
    blocked = jobs.pending_runs(state, generated, "take" if body.kind == "draft" else body.kind)
    if body.kind == "draft":
        blocked += jobs.pending_runs(state, missing_frames, "frame")
    if blocked:
        ids = ", ".join(dict.fromkeys(r["shot"] for r in blocked))
        raise WorkshopError(f"Còn lượt Vertex cần kiểm tra ở {ids}. Dùng Lấy kết quả nếu có mã đã lưu.", 409)
    for shot in generated:
        if shot.get("still"):      # built by the workshop from a real picture: no frame, no model, any length
            if body.kind == "frame":
                raise WorkshopError(f"{shot['id']} dựng từ ảnh thật nên không cần khung đầu.")
            if not project.image_ref(state, shot["still"]):
                raise WorkshopError(f"Ảnh thật của {shot['id']} không còn trong thư viện. Mở góc quay và chọn lại ảnh.")
            continue
        if (body.kind == "frame" or body.kind == "draft" and draft_needs_frame(state, shot)) and not shot["opening"] and not shot["picture"]:
            raise WorkshopError(f"Thêm mô tả khung hình cho {shot['id']} trước.")
        if body.kind in {"take", "draft"}:
            if not vertex.allows_length(state["model"], shot["seconds"]):
                raise WorkshopError(f"Thời lượng của {shot['id']} chưa phù hợp với model.")
            if not shot["action"].strip():
                raise WorkshopError(f"Thêm chuyển động cho {shot['id']} trước khi tạo.")
    return shots


def draft_needs_frame(state: dict, shot: dict) -> bool:
    """The automatic draft makes this shot's opening frame before its clip (planning.needs_frame)."""
    return not shot["takes"] and planning.needs_frame(state, shot)


def sent_to_cloud(shots: list[dict], kind: str) -> list[dict]:
    """The shots of a selection that a model is asked for. A shot that already has a take is not made again by the
    automatic draft, and a shot built from a real picture is made here, by the workshop."""
    return [shot for shot in shots if not shot.get("still") and not (kind == "draft" and shot["takes"])]


def note_override(state: dict, issues: list[dict], kind: str, reason: str) -> None:
    """Record that the editor sent a request the prompt control would have stopped: when, which shots, which rules."""
    stopped = control.blocking(issues)
    log = state.setdefault("controlOverrides", [])
    log.append({"at": project.now(), "kind": kind, "reason": reason.strip(),
                "shots": list(dict.fromkeys(entry["shot"] for entry in stopped if entry["shot"])),
                "codes": list(dict.fromkeys(entry["code"] for entry in stopped))})
    del log[:-40]


def read_upload(upload: UploadFile, dest: Path, max_bytes: int) -> None:
    size = 0
    with dest.open("wb") as writer:
        while chunk := upload.file.read(1024 * 1024):
            size += len(chunk)
            if size > max_bytes:
                raise WorkshopError("Tệp vượt dung lượng nhập cho định dạng này.", 413)
            writer.write(chunk)
    if not size:
        raise WorkshopError("Tệp đang trống.")


def add_upload(directory: Path, state: dict, upload: UploadFile, role: str, shot_id: str | None,
               subtitle_language: str = "und") -> None:
    name = Path((upload.filename or "").replace("\\", "/")).name[:140]
    extension = Path(name).suffix.lower()
    if role not in ROLES or extension not in ROLES[role]:
        raise WorkshopError("Loại tệp không phù hợp với mục đã chọn.")
    take_shot = project.get_shot(state, shot_id) if role == "take" and shot_id else None
    if role == "take" and not take_shot:
        raise WorkshopError("Hãy chọn góc quay để nhập take.")
    max_bytes = 500 * 1024 ** 2 if extension in VIDEO else (100 if extension in AUDIO else 25) * 1024 ** 2
    with tempfile.TemporaryDirectory(prefix="workshop-import-", dir=directory / "artifacts") as staging:
        raw = Path(staging) / f"input{extension}"
        read_upload(upload, raw, max_bytes)
        if role in {"footage", "take"}:
            media.require_media()
            take = media.import_take(directory, raw, state["aspect"], source="import")
            if not take_shot:
                if not state["scenes"]:
                    state["scenes"].append({"id": "SC-01", "title": "Cảnh 1", "intent": ""})
                take_shot = project.default_shot(
                    project.next_shot_id(state), state["scenes"][-1]["id"], Path(name).stem, take["seconds"],
                )
                take_shot["selected"] = take["id"]
                state["shots"].append(take_shot)
            take_shot["takes"].append(take)
            return
        asset_id = project.make_id()
        asset = {"id": asset_id, "name": name, "role": role}
        if role == brand.ROLE:
            # The brand logo keeps its transparency (PNG) and is composited at export; models never redraw it.
            asset.update(kind="image", path=f"assets/images/{asset_id}.png")
            try:
                details = brand.save_logo(raw, project.local(directory, asset["path"]))
            except brand.BrandError as exc:
                raise WorkshopError(str(exc)) from exc
            asset.update(transparent=details["transparent"], colours=details["colours"])
        elif extension in IMAGE:
            asset.update(kind="image", path=f"assets/images/{asset_id}.jpg")
            media.save_image(raw, project.local(directory, asset["path"]),
                             media.SCREEN_LIMIT if role == brand.SCREEN else (2048, 2048))
        elif role == "script":
            try:
                if not planning.script_text(raw).strip():
                    raise WorkshopError("Kịch bản không có văn bản để đọc.")
            except (OSError, KeyError, ParseError, zipfile.BadZipFile, UnicodeError) as exc:
                raise WorkshopError("Không đọc được kịch bản. Hãy dùng DOCX hoặc TXT UTF-8.") from exc
            asset.update(kind="script", path=f"artifacts/{asset_id}{extension}")
            os.replace(raw, project.local(directory, asset["path"]))
        elif role == "subtitle":
            media.require_media()
            relative, preview = f"assets/{asset_id}.srt", f"assets/{asset_id}.vtt"
            media.to_webvtt(raw, project.local(directory, preview))
            os.replace(raw, project.local(directory, relative))
            asset.update(kind="subtitle", path=relative, preview=preview, language=subtitle_language)
        else:
            media.require_media()
            details = media.probe(raw, expect_video=False)
            sound_dir = "music" if role == "music" else "audio"
            asset.update(kind="audio", path=f"assets/{sound_dir}/{asset_id}{extension}", seconds=details["seconds"])
            os.replace(raw, project.local(directory, asset["path"]))
        state["library"].append(asset)


def create_app():
    app = create_backlot()

    @app.exception_handler(WorkshopError)
    async def workshop_error(request: Request, exc: WorkshopError):
        return JSONResponse({"detail": str(exc)}, status_code=exc.status)

    from workshop import intake
    auth.install(app)
    intake.install(app)

    @app.middleware("http")
    async def local_writes(request: Request, call_next):
        if request.url.path.startswith("/workshop/api/") and request.method not in {"GET", "HEAD"}:
            origin = request.headers.get("origin")
            if request.headers.get("x-workshop") != "1" or (origin and origin != str(request.base_url).rstrip("/")):
                return JSONResponse({"detail": "Yêu cầu phải đến từ cửa sổ Xưởng Dựng."}, status_code=403)
        response = await call_next(request)
        if request.url.path.startswith("/workshop"):
            response.headers["Cache-Control"] = "no-cache"
        return response

    @app.get("/workshop")
    @app.get("/workshop/p/{project_id}")
    def frontend(project_id: str | None = None):
        return FileResponse(UI / "index.html", media_type="text/html")

    @app.get("/workshop/license")
    def license_page():
        return FileResponse(REPO_ROOT / "LICENSE", media_type="text/plain")

    @app.get("/workshop/api/health")
    def health():
        return {"ok": True, "app": "xuong-dung-phim", "version": __version__}

    @app.get("/workshop/api/craft")
    def craft():
        """What the edit works with: the edit recipes, the take review checklist, and whether a sign-in is in force."""
        return {"recipes": recipes.catalog(), "criteria": quality.criteria(), "places": titles.PLACES,
                "signIn": bool(auth.password())}

    @app.get("/workshop/api/status")
    def status(force: bool = False, media_only: bool = False):
        if media_only:
            return {"media": media.media_ready()}
        settings = vertex.get_settings()
        return {
            "llm": llm.status(),
            "vertex": {"project": settings.get("project"), "checked": settings.get("checked")},
            "media": media.media_ready(), "models": vertex.MODELS,
        }

    @app.get("/workshop/api/settings")
    def settings():
        return vertex.get_settings()

    @app.post("/workshop/api/settings")
    def save_settings(payload: SettingsInput):
        result = vertex.configure(payload.project, payload.credential)
        from workshop.full_tools import reset_preflight
        reset_preflight()
        return result

    @app.post("/workshop/api/settings/check")
    def check_vertex():
        current = vertex.get_settings()
        vertex.VertexClient(current).probe()
        with vertex.SETTINGS_LOCK:
            if vertex.get_settings() == current:
                current["checked"] = project.now()
                project.write_json(vertex.settings_path(), current)
        return {"ok": True, "project": current["project"], "checked": current.get("checked"), "rendered": False}

    @app.get("/workshop/api/projects")
    def list_projects():
        return project.projects()

    @app.post("/workshop/api/projects", status_code=201)
    def create_project(payload: NewProject):
        if payload.model not in vertex.MODELS:
            raise WorkshopError("Model video không có trong danh sách.")
        fields = payload.model_dump()
        recipe = known_recipe(fields.pop("recipe"))
        with jobs.LOCK:
            directory, state = project.new_project(**fields)
            if recipe:
                state["recipe"] = recipe
                project.save(directory, state)
        return project.public_state(state)

    @app.get("/workshop/api/projects/{pid}")
    def get_project(pid: str):
        with jobs.LOCK:
            _, state = project.load(pid)
            return project.public_state(state, running=pid in jobs.ACTIVE)

    @app.post("/workshop/api/projects/{pid}/upload")
    def upload(pid: str, file: UploadFile = File(...), role: str = Form(...), shot: str | None = Form(None),
               subtitle_language: Literal["vi", "en", "ja", "und"] = Form("und")):
        # Serializes imports with mutations and job scheduling so ordering cannot be lost.
        with jobs.LOCK:
            directory, state = edit_project(pid)
            try:
                add_upload(directory, state, file, role, shot, subtitle_language)
                project.save(directory, state, storyboard=True)
            finally:
                file.file.close()
            return project.public_state(state)

    @app.post("/workshop/api/projects/{pid}/plan", status_code=202)
    def plan(pid: str, body: PlanRequest):
        with jobs.LOCK:
            directory, state = edit_project(pid)
            if any(shot["takes"] for shot in state["shots"]):
                raise WorkshopError("Dự án đã có footage. Bạn có thể sửa từng góc hoặc tạo dự án mới.")
            state["brief"] = body.brief
            llm.require_ready()
            job = jobs.begin(directory, state, "plan", 1, f"{llm.status()['label']} đang phân cảnh và tự kiểm prompt",
                             jobs.plan_work(directory, state))
        return {"job": job}

    @app.post("/workshop/api/projects/{pid}/approve")
    def approve(pid: str):
        with jobs.LOCK:
            directory, state = edit_project(pid)
            if not project.active_shots(state):
                raise WorkshopError("Cần có ít nhất một góc quay trong storyboard.")
            state["approved"] = True
            project.save(directory, state)
            return project.public_state(state)

    @app.post("/workshop/api/projects/{pid}/shots", status_code=201)
    def new_shot(pid: str, payload: ShotFields):
        with jobs.LOCK:
            directory, state = edit_project(pid)
            if not state["scenes"]:
                state["scenes"].append({"id": "SC-01", "title": "Cảnh 1", "intent": ""})
            shot = project.default_shot(project.next_shot_id(state), state["scenes"][-1]["id"],
                                       payload.title, payload.seconds)
            update_shot(state, shot, payload)
            state["shots"].append(shot)
            project.save(directory, state, storyboard=True)
            return {"project": project.public_state(state), "shot": shot["id"]}

    @app.put("/workshop/api/projects/{pid}/shots/{sid}")
    def edit_shot(pid: str, sid: str, payload: ShotFields):
        with jobs.LOCK:
            directory, state = edit_project(pid)
            shot = project.get_shot(state, sid)
            update_shot(state, shot, payload)
            project.save(directory, state, storyboard=True)
            return project.public_state(state)

    @app.post("/workshop/api/projects/{pid}/shots/{sid}/action")
    def shot_action(pid: str, sid: str, payload: ShotAction):
        with jobs.LOCK:
            directory, state = edit_project(pid)
            shot = project.get_shot(state, sid)
            action = payload.action
            if action == "select":
                if not any(take["id"] == payload.take for take in shot["takes"]):
                    raise WorkshopError("Không tìm thấy take.")
                if shot["selected"] != payload.take:
                    shot.update(selected=payload.take, trim=None)
            elif action in {"omit", "keep"}:
                shot["omitted"] = action == "omit"
            elif action == "split":
                split_at(state, shot, payload.start)
            elif action == "transition":
                set_transition(state, shot, payload)
            elif action == "audio":
                shot["sourceVolume"] = payload.volume
            elif action == "trim":
                take = project.selected_take(shot)
                if payload.start is None and payload.end is None:      # "use the whole take": drops the planned cut too
                    shot["trim"] = None
                    shot.pop("cut", None)
                elif not take or payload.start is None or payload.end is None or not 0 <= payload.start < payload.end <= take["seconds"]:
                    raise WorkshopError("Điểm cắt phải nằm trong thời lượng take đang dùng.")
                elif payload.end - payload.start < .2:
                    raise WorkshopError("Giữ ít nhất 0,2 giây của góc quay.")
                else:
                    shot["trim"] = [round(payload.start, 3), round(payload.end, 3)]
            else:
                index = state["shots"].index(shot)
                offset = -1 if action == "up" else 1
                other = index + offset
                if 0 <= other < len(state["shots"]):
                    state["shots"][index], state["shots"][other] = state["shots"][other], state["shots"][index]
            project.save(directory, state, storyboard=True)
            return project.public_state(state)

    @app.post("/workshop/api/projects/{pid}/shots/{sid}/review")
    def review_take(pid: str, sid: str, payload: ReviewInput):
        """The editor's answers to the take review checklist."""
        with jobs.LOCK:
            directory, state = edit_project(pid)
            take = take_of(project.get_shot(state, sid), payload.take)
            quality.record(take, payload.marks, payload.note)
            project.save(directory, state)
            return project.public_state(state)

    @app.post("/workshop/api/projects/{pid}/shots/{sid}/review/ai", status_code=202)
    def review_take_ai(pid: str, sid: str, payload: ReviewRequest):
        """Ask the storyboard model to fill in the checklist from frames of the take and the reference photos."""
        with jobs.LOCK:
            directory, state = edit_project(pid)
            take_of(project.get_shot(state, sid), payload.take)
            media.require_media()
            llm.require_ready()
            job = jobs.begin(directory, state, "review", 1, "Chuẩn bị khung hình để soát take",
                             jobs.review_work(directory, state, sid, payload.take))
        return {"job": job}

    @app.put("/workshop/api/projects/{pid}/titles")
    def save_titles(pid: str, payload: TitleList):
        """On-screen titles the export composites, one per shot and place."""
        with jobs.LOCK:
            directory, state = edit_project(pid)
            try:
                state["titles"] = titles.clean_entries([entry.model_dump() for entry in payload.titles],
                                                       [shot["id"] for shot in project.active_shots(state)])
            except titles.TitleError as exc:
                raise WorkshopError(str(exc)) from exc
            project.save(directory, state)
            return project.public_state(state)

    @app.post("/workshop/api/projects/{pid}/recipe")
    def set_recipe(pid: str, payload: RecipeRequest):
        """Choose the edit recipe. The next storyboard follows it; shots that already exist get its transitions,
        and with fit its cut lengths."""
        with jobs.LOCK:
            directory, state = edit_project(pid)
            recipe = known_recipe(payload.recipe)
            report = None
            if recipe:
                state["recipe"] = recipe
                active = project.active_shots(state)
                if active:
                    report = recipes.apply(
                        active, recipe, fit=payload.fit, duration=project.cut_duration,
                        take_seconds=lambda shot: (project.selected_take(shot) or {}).get("seconds"))
                    if issues := project.timeline(active)["issues"]:
                        raise WorkshopError(issues[0])
            else:
                state.pop("recipe", None)
            project.save(directory, state, storyboard=True)
            return {"project": project.public_state(state), "report": report}

    @app.post("/workshop/api/projects/{pid}/shots/{sid}/extract-audio")
    def extract_audio(pid: str, sid: str):
        with jobs.LOCK:
            directory, state = edit_project(pid)
            shot = project.get_shot(state, sid)
            take = project.selected_take(shot)
            prior = next((a for a in state["library"] if take and a.get("fromTake") == take["id"]), None)
            asset = prior or media.extract_sound(directory, shot)
            if not prior:
                state["library"].append(asset)
                project.save(directory, state, storyboard=True)
            return {"project": project.public_state(state), "asset": asset["id"]}

    @app.put("/workshop/api/projects/{pid}/audio-mix")
    def save_mix(pid: str, payload: SoundMix):
        with jobs.LOCK:
            directory, state = edit_project(pid)
            sources = {a["id"] for a in state["library"] if a["kind"] == "audio"}
            if any(track.asset not in sources for track in payload.tracks):
                raise WorkshopError("Có lớp âm thanh chưa trỏ tới tệp trong dự án.")
            if len({t.id for t in payload.tracks}) != len(payload.tracks):
                raise WorkshopError("Mã lớp âm thanh bị lặp.")
            state["audioMix"] = payload.model_dump()
            project.save(directory, state, storyboard=True)
            return project.public_state(state)

    @app.post("/workshop/api/projects/{pid}/quote")
    def quote_cloud(pid: str, payload: CloudRequest):
        with jobs.LOCK:
            _, state = edit_project(pid)
            selection = cloud_selection(state, payload)
            settings = vertex.get_settings()
            sends = sent_to_cloud(selection, payload.kind)
            cloud_project = vertex.validate_project(settings.get("project", "")) if sends else ""
            issues = control.selection_issues(state, selection, payload.kind)
            image_count = sum(draft_needs_frame(state, s) for s in selection) if payload.kind == "draft" else 0
            video_kind = "take" if payload.kind == "draft" else payload.kind
            cost = sum(vertex.media_quote(state["model"], s["seconds"], video_kind) for s in sends)
            cost += image_count * vertex.media_quote(state["model"], 0, "frame")

            def item(s: dict) -> dict:
                # A clip sent with reference images gets no first or last frame (planning.clip_references).
                sent = len(planning.clip_references(state, s)) if payload.kind != "frame" else 0
                return {"id": s["id"], "title": s["title"], "seconds": s["seconds"],
                        "first": bool(s["first"]) and not sent, "last": bool(s["last"]) and not sent,
                        "references": sent, "still": bool(s.get("still")), "existing": bool(s["takes"]),
                        "newFrame": payload.kind == "draft" and draft_needs_frame(state, s)}

            return {
                "project": cloud_project, "kind": payload.kind, "shot": payload.shot,
                "items": [item(s) for s in selection],
                # What the prompt control found for this request. A blocking issue stops Generate unless overridden.
                "issues": issues, "blocked": bool(control.blocking(issues)), "sends": len(sends),
                "baseUsd": round(cost, 4), "imageCount": image_count,
                "model": vertex.NANO if payload.kind == "frame" else state["model"],
                "pricing": vertex.PRICING, "revision": state["revision"],
            }

    @app.post("/workshop/api/projects/{pid}/generate", status_code=202)
    def generate(pid: str, payload: CloudStart):
        with jobs.LOCK:
            directory, state = edit_project(pid)
            if payload.revision != state["revision"]:
                raise WorkshopError("Storyboard đã thay đổi. Mở lại dự toán để tiếp tục.", 409)
            shots = cloud_selection(state, payload)
            settings = vertex.get_settings()
            sends = bool(sent_to_cloud(shots, payload.kind))
            if sends and vertex.validate_project(settings.get("project", "")) != payload.cloud_project:
                raise WorkshopError("Dự án Google Cloud đã thay đổi. Mở lại dự toán.", 409)
            issues = control.selection_issues(state, shots, payload.kind)
            if stopped := control.blocking(issues):
                if not payload.override:
                    where = ", ".join(dict.fromkeys(entry["shot"] or "dự án" for entry in stopped))
                    raise WorkshopError(f"Kiểm soát prompt chặn lượt này ở {where}: {stopped[0]['text']} "
                                        "Sửa theo hướng dẫn trong dự toán, hoặc chọn Vẫn gửi và ghi lý do.", 409)
                if len(payload.reason.strip()) < 8:
                    raise WorkshopError("Hãy ghi lý do (ít nhất 8 ký tự) khi gửi một lượt mà kiểm soát prompt đã chặn.")
                note_override(state, issues, payload.kind, payload.reason)
            media.require_media()
            if payload.kind == "draft":
                work = jobs.draft_work(directory, state, shots, settings)
                job = jobs.begin(directory, state, "draft", len(shots) * 2, "Chuẩn bị bản nháp tự động", work)
            else:
                work = jobs.cloud_work(directory, state, shots, payload.kind, settings)
                job = jobs.begin(directory, state, payload.kind, len(shots), "Chuẩn bị gửi tới Vertex AI", work)
        return {"job": job}

    @app.get("/workshop/api/projects/{pid}/shots/{sid}/prompt")
    def shot_prompt(pid: str, sid: str):
        """Exactly what would be sent for this shot (frame prompt, attached photos, clip prompt) and what the
        prompt control found. Reading it costs nothing and sends nothing."""
        with jobs.LOCK:
            _, state = project.load(pid)
            return control.preview(state, project.get_shot(state, sid))

    @app.post("/workshop/api/projects/{pid}/recover/{run_id}", status_code=202)
    def recover(pid: str, run_id: str):
        with jobs.LOCK:
            directory, state = edit_project(pid)
            run = next((r for r in state["vertexRuns"] if r["id"] == run_id and r["state"] in jobs.PENDING), None)
            if not run or (not run["operation"] and not jobs.raw_file(directory, run).is_file()):
                raise WorkshopError("Chưa có mã Vertex hoặc tệp đã tải để lấy kết quả. Hãy kiểm tra lượt tạo trong Cloud.")
            job = jobs.begin(directory, state, "recover", 1, "Đang lấy kết quả từ mã hiện có",
                             jobs.recovery_work(directory, state, run, vertex.get_settings()))
        return {"job": job}

    @app.post("/workshop/api/projects/{pid}/export", status_code=202)
    def export(pid: str, payload: ExportRequest):
        with jobs.LOCK:
            directory, state = edit_project(pid)
            media.require_media()
            shots = project.active_shots(state)
            if payload.last:
                last = next((i for i, shot in enumerate(shots) if shot["id"] == payload.last), None)
                if last is None:
                    raise WorkshopError("Không tìm thấy điểm kết thúc đã chọn.")
                shots = shots[:last + 1]
            if not shots:
                raise WorkshopError("Chưa có góc quay nào để xuất.")
            missing = [s["id"] for s in shots if not project.selected_take(s)]
            if missing:
                raise WorkshopError("Hãy chọn take cho " + ", ".join(missing[:8]) + " trước khi xuất.")
            if issues := project.timeline(shots)["issues"]:
                raise WorkshopError(issues[0])
            failed = quality.summary(shots, project.selected_take)["fail"]
            if failed and not payload.allowFailed:
                raise WorkshopError("Take đang dùng của " + ", ".join(failed[:8]) + " chưa đạt kiểm định. Đổi take, tạo lại, "
                                    "hoặc chọn Vẫn xuất trong hộp Xuất phim.", 409)
            chosen = {key: value for key, value in (("watermark", payload.watermark), ("endCard", payload.endCard),
                                                    ("corner", payload.corner)) if value is not None}
            if chosen:
                state["branding"] = {**brand.settings(state), **chosen}
            job = jobs.begin(directory, state, "export", len(shots), "Chuẩn bị ghép phim",
                             jobs.export_work(directory, state, shots, payload.label, titling=payload.titles))
        return {"job": job}

    @app.get("/workshop/api/projects/{pid}/captions")
    def caption_setup(pid: str):
        directory, state = project.load(pid)
        return {"sources": [{k: row[k] for k in ("id", "label")} for row in captions.sources(directory, state)],
                "whisper": captions.status(), "llm": llm.status()}

    @app.post("/workshop/api/projects/{pid}/captions", status_code=202)
    def caption_export(pid: str, payload: CaptionRequest):
        with jobs.LOCK:
            directory, state = edit_project(pid)
            media.require_media()
            options = captions.sources(directory, state)
            selected = next((row for row in options if row["id"] == payload.source), None) if payload.source else (
                options[0] if options else None)
            if selected is None:
                raise WorkshopError("Hãy chọn một bản video có sẵn hoặc hoàn tất take trên dòng thời gian.")
            if not captions.status():
                raise WorkshopError("Bộ chạy faster-whisper chưa sẵn sàng trong Python của ứng dụng.", 503)
            llm.require_ready()
            shots = len(project.active_shots(state)) if selected["path"] is None else 0
            job = jobs.begin(directory, state, "captions", shots + 4, "Chuẩn bị nguồn tạo phụ đề",
                             jobs.caption_work(directory, state, selected, payload.language))
        return {"job": job}

    from workshop.full_api import register as register_openmontage
    register_openmontage(app, add_upload)
    app.mount("/workshop/static", StaticFiles(directory=UI), name="workshop-static")
    return app
