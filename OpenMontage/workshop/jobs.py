"""Background work and durable receipts for one production at a time per project."""

from __future__ import annotations

import logging
import os
import tempfile
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from workshop import brand, llm, media, planning, project, quality, vertex
from workshop.project import WorkshopError

LOCK = threading.RLock()
EXECUTOR = ThreadPoolExecutor(max_workers=2, thread_name_prefix="workshop")
ACTIVE: set[str] = set()
LOG = logging.getLogger("workshop")


def require_idle(project_id: str) -> None:
    if project_id in ACTIVE:
        raise WorkshopError("Dự án đang có tác vụ. Hãy chờ tác vụ hoàn tất.", 409)


def begin(directory: Path, state: dict, kind: str, total: int, detail: str, work) -> str:
    with LOCK:
        project_id = state["id"]
        require_idle(project_id)
        job_id = project.make_id()
        state["job"] = {
            "id": job_id, "kind": kind, "state": "running", "done": 0, "total": max(total, 1),
            "detail": detail, "error": None, "created": project.now(),
        }
        project.save(directory, state)
        ACTIVE.add(project_id)

    def progress(index: int, message: str) -> None:
        with LOCK:
            _, current = project.load(project_id)
            current["job"].update(done=index, detail=message)
            project.save(directory, current)

    def runner() -> None:
        try:
            message = work(job_id, progress)
            error = None
        except WorkshopError as exc:
            message, error = "Tác vụ cần xử lý thêm", str(exc)
        except Exception:
            LOG.exception("Background task %s failed", job_id)
            message, error = "Tác vụ gặp lỗi", "Xem nhật ký ứng dụng để biết chi tiết."
        finally:
            with LOCK:
                try:
                    _, current = project.load(project_id)
                    current["job"].update(
                        state="error" if error else "done", detail=message, error=error,
                        done=current["job"]["done"] if error else current["job"]["total"],
                    )
                    project.save(directory, current)
                finally:
                    ACTIVE.discard(project_id)

    EXECUTOR.submit(runner)
    return job_id


def plan_work(directory: Path, state: dict):
    def work(job_id, progress):
        data = planning.build_plan(directory, state, job_id)
        with LOCK:
            _, current = project.load(state["id"])
            planning.materialize_plan(current, data)
            project.save(directory, current, storyboard=True)
        return "Storyboard đã sẵn sàng để duyệt"
    return work


PENDING = {"sending", "unknown", "accepted", "downloaded"}


def pending_runs(state: dict, shots: list[dict], kind: str) -> list[dict]:
    shot_ids = {shot["id"] for shot in shots}
    return [run for run in state["vertexRuns"] if run["state"] in PENDING
            and run["shot"] in shot_ids and run["kind"] == kind]


def record(directory: Path, project_id: str, run_id: str, **updates) -> None:
    with LOCK:
        _, current = project.load(project_id)
        run = next((r for r in current["vertexRuns"] if r["id"] == run_id), None)
        if run:
            run.update(updates)
        else:
            current["vertexRuns"].append({"id": run_id, **updates})
        project.save(directory, current)


def deliver(directory: Path, state: dict, shot_id: str, run: dict, raw: Path) -> None:
    if run["kind"] == "take":
        take = media.import_take(directory, raw, state["aspect"], source="vertex", model=run["model"])
    else:
        ref_id = project.make_id()
        relative = f"assets/images/{ref_id}.jpg"
        media.save_image(raw, project.local(directory, relative))
        asset = {"id": ref_id, "name": f"{shot_id} · Khung đầu Nano Banana 2.1",
                 "role": "frame", "kind": "image", "path": relative}
    with LOCK:
        _, current = project.load(state["id"])
        shot = project.get_shot(current, shot_id)
        if run["kind"] == "take":
            shot["takes"].append(take)
        else:
            current["library"].append(asset)
            shot["first"] = asset["id"]
        entry = next(r for r in current["vertexRuns"] if r["id"] == run["id"])
        entry["state"] = "delivered"
        project.save(directory, current, storyboard=True)


def raw_file(directory: Path, run: dict) -> Path:
    suffix = "mp4" if run["kind"] == "take" else "img"
    return directory / "artifacts" / "vertex" / f"{run['id']}.{suffix}"


def save_raw(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.partial")
    try:
        temporary.write_bytes(data)
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def finish_run(directory: Path, state: dict, client: vertex.VertexClient, run: dict, progress, index: int) -> None:
    raw = raw_file(directory, run)
    if not raw.exists():
        progress(index, f"Chờ Vertex AI · {run['shot']}")
        try:
            payload = client.wait_video(run["model"], run["operation"])
        except vertex.ProviderError as exc:
            if exc.terminal:
                record(directory, state["id"], run["id"], state="failed", error=str(exc))
            raise
        save_raw(raw, payload)
        record(directory, state["id"], run["id"], state="downloaded")
    progress(index, f"Kiểm tra tệp nhận về · {run['shot']}")
    deliver(directory, state, run["shot"], run, raw)


def still_shot(directory: Path, state: dict, shot: dict) -> None:
    """Make the take of a shot that shows a real picture (a screen capture, a product photo). The workshop moves
    slowly over the picture itself: no model is asked, nothing is paid, and nothing in the picture is redrawn."""
    asset = project.image_ref(state, shot.get("still"))
    if not asset or asset.get("role") in (brand.ROLE, brand.STYLE):
        raise WorkshopError(f"{shot['id']}: ảnh thật của góc này không còn trong thư viện. Mở góc quay và chọn lại ảnh.")
    take = media.still_take(directory, project.local(directory, asset["path"]), state["aspect"],
                            float(shot["seconds"]), shot.get("move") or "in")
    take["still"] = asset["id"]
    with LOCK:
        _, current = project.load(state["id"])
        project.get_shot(current, shot["id"])["takes"].append(take)
        project.save(directory, current, storyboard=True)


def cloud_work(directory: Path, state: dict, shots: list[dict], kind: str, settings: dict):
    def work(job_id, progress):
        del job_id
        client = None      # made for the first shot that needs a model: a batch of real-picture shots needs no cloud project
        unfinished = []
        for index, shot in enumerate(shots):
            shot_id = shot["id"]
            if kind == "take" and shot.get("still"):
                progress(index, f"Dựng {shot_id} từ ảnh thật")
                still_shot(directory, state, shot)
                continue
            client = client or vertex.VertexClient(settings)
            run_id = project.make_id()
            model = vertex.NANO if kind == "frame" else state["model"]
            run = {"id": run_id, "kind": kind, "shot": shot_id, "model": model,
                   "project": client.project, "created": project.now(), "state": "sending", "operation": None}

            def resolve(image_id: str | None) -> Path | None:
                asset = project.image_ref(state, image_id)
                # The logo is composited at export and a screen capture is shown as it is: no model ever gets either.
                if asset and asset.get("role") in brand.KEPT_REAL:
                    return None
                return project.local(directory, asset["path"]) if asset else None

            first, last = resolve(shot["first"]), resolve(shot["last"])
            # The same list, in the same order, numbers the photos in the prompt and attaches them to the request.
            attached = planning.frame_references(state, shot)
            photos = [project.local(directory, asset["path"]) for asset in attached]
            # Veo 3.1 with the shot's option on: its real photos go as reference images, in place of the frames. The
            # clip prompt (planning.motion_prompt) is built from the same list.
            sent = planning.clip_references(state, shot) if kind == "take" else []
            if sent:
                run["references"] = [asset["id"] for asset in sent]
            record(directory, state["id"], run_id, **{k: v for k, v in run.items() if k != "id"})
            progress(index, f"Gửi {shot_id} · {model}")
            try:
                if kind == "frame":
                    data = client.frame(planning.frame_prompt(state, shot, attached), state["aspect"], photos)
                    save_raw(raw_file(directory, run), data)
                    record(directory, state["id"], run_id, state="downloaded")
                else:
                    route = {"references": [project.local(directory, asset["path"]) for asset in sent]} if sent else {}
                    operation = client.start_video(model, planning.motion_prompt(state, shot), int(shot["seconds"]),
                                                   state["aspect"], None if sent else first, None if sent else last,
                                                   f"{shot_id}-{run_id}", negative=planning.negative_prompt(state), **route)
                    run["operation"] = operation
                    record(directory, state["id"], run_id, state="accepted", operation=operation)
            except vertex.ProviderError as exc:
                status = "unknown" if exc.uncertain else "failed"
                record(directory, state["id"], run_id, state=status, error=str(exc))
                # Google refused this one request (its prompt or its image): the other shots can still be made.
                if exc.http in {400, 422} and not exc.uncertain and len(shots) > 1:
                    unfinished.append(f"{shot_id}: {exc}")
                    continue
                raise
            try:
                finish_run(directory, state, client, run, progress, index)
            except vertex.ProviderError as exc:
                # The run ended at Google without a clip (content filter, model error). Nothing more comes of it, so
                # the batch goes on. A lost connection is different: it stops here and the saved run can be collected.
                if not exc.terminal or len(shots) == 1:
                    raise
                unfinished.append(f"{shot_id}: {exc}")
        if unfinished:
            done = len(shots) - len(unfinished)
            raise WorkshopError(f"Đã nhận {done}/{len(shots)} {'ảnh' if kind == 'frame' else 'clip'}. Chưa được: "
                                + " · ".join(unfinished)[:700])
        if kind == "take" and all(shot.get("still") for shot in shots):
            return "Clip dựng từ ảnh thật đã sẵn sàng để xem và chọn take"
        return "Ảnh đầu đã cập nhật" if kind == "frame" else "Clip đã sẵn sàng để xem và chọn take"
    return work


def recovery_work(directory: Path, state: dict, run: dict, settings: dict):
    def work(job_id, progress):
        settings["project"] = run["project"]
        if raw_file(directory, run).exists():
            progress(0, f"Kiểm tra lại tệp · {run['shot']}")
            deliver(directory, state, run["shot"], run, raw_file(directory, run))
        else:
            client = vertex.VertexClient(settings)
            finish_run(directory, state, client, run, progress, 0)
        return "Đã lấy kết quả từ lượt Vertex đã gửi"
    return work


def draft_work(directory: Path, state: dict, shots: list[dict], settings: dict):
    """Create missing frames and cuts, select unreviewed takes, then export a labeled draft."""
    def work(job_id, progress):
        for index, original in enumerate(shots):
            _, current = project.load(state["id"])
            shot = project.get_shot(current, original["id"])

            def shot_progress(_step, message):
                progress(index, message)

            if not shot["takes"]:
                # A frame first, unless the clip goes with the real photos as reference images (planning.needs_frame).
                if planning.needs_frame(current, shot):
                    cloud_work(directory, current, [shot], "frame", settings)(job_id, shot_progress)
                    _, current = project.load(state["id"])
                    shot = project.get_shot(current, original["id"])
                cloud_work(directory, current, [shot], "take", settings)(job_id, shot_progress)
            with LOCK:
                _, current = project.load(state["id"])
                shot = project.get_shot(current, original["id"])
                if not shot["selected"]:
                    shot["selected"] = shot["takes"][-1]["id"]
                    project.save(directory, current, storyboard=True)

        _, current = project.load(state["id"])
        active = project.active_shots(current)
        def render_progress(index, message):
            progress(len(shots) + index, message)

        export_work(directory, current, active, "Bản nháp tự động")(job_id, render_progress)
        return "Bản nháp MP4 đã xuất và sẵn sàng để duyệt"
    return work


def review_work(directory: Path, state: dict, shot_id: str, take_id: str):
    """Have the storyboard model look at frames of a take next to the reference photos and fill in the checklist."""
    def work(job_id, progress):
        del job_id
        shot = project.get_shot(state, shot_id)
        take = next(item for item in shot["takes"] if item["id"] == take_id)
        progress(0, f"{llm.status()['label']} đang soát {shot_id}: sản phẩm, vật lý, chữ do AI vẽ")
        with tempfile.TemporaryDirectory(prefix="workshop-review-", dir=directory / "artifacts") as temporary:
            scratch = Path(temporary)

            def grab(clip: dict, fraction: float) -> Path:
                frame = scratch / f"frame-{round(fraction * 100):03}.jpg"
                media.grab_frame(project.local(directory, clip["path"]), frame, clip["seconds"] * fraction)
                return frame

            result = quality.ai_review(state, shot, dict(take), grab=grab, structured=llm.structured,
                                       resolve=lambda asset: project.local(directory, asset["path"]))
        with LOCK:
            _, current = project.load(state["id"])
            target = next((item for item in project.get_shot(current, shot_id)["takes"] if item["id"] == take_id), None)
            if target is not None:
                target["qc"] = result
                project.save(directory, current)
        return {"pass": "AI soát xong: take đạt cả năm tiêu chí",
                "fail": "AI soát xong: take có lỗi, xem bảng kiểm định của góc",
                "open": "AI soát xong: còn tiêu chí cần người duyệt xem lại"}[quality.verdict({"qc": result})]
    return work


def export_work(directory: Path, state: dict, shots: list[dict], label: str, *, titling: bool = True):
    def work(job_id, progress):
        result = media.export_cut(directory, state, shots, label, progress, titling=titling)
        with LOCK:
            _, current = project.load(state["id"])
            current["exports"].append(result)
            project.save(directory, current)
        return "Bản MP4 đã xuất và vượt qua kiểm tra giải mã"
    return work


FILM_FORMATS = {".mp4", ".mov", ".webm"}
BROWSER_CODECS = {"h264", "vp8", "vp9", "av1"}


def adopt_renders(directory: Path, project_id: str, run: dict) -> list[dict]:
    """List the films a finished tool run left in renders/ under Bản xuất, so they play in the full-film viewer.

    A film rendered again to the same path updates its entry. Returns each film's measured size and whether
    it is in the project's frame.
    """
    films = []
    for relative in run.get("files", []):
        if not relative.startswith("renders/") or Path(relative).suffix.lower() not in FILM_FORMATS:
            continue
        _, current = project.load(project_id)
        known = next((item["id"] for item in current["exports"] if item["path"] == relative), None)
        export_id = known or project.make_id()
        poster = f"assets/images/export-{export_id}.jpg"
        try:
            source = project.local(directory, relative)
            data = media.probe(source)
            if data["codec"] not in BROWSER_CODECS or not data["width"] or not data["height"]:
                continue
            still = project.local(directory, poster)
            still.parent.mkdir(parents=True, exist_ok=True)
            media.make_poster(source, still, data["seconds"], width=1000)
        except WorkshopError:
            continue
        with LOCK:
            _, current = project.load(project_id)
            width, height = media.dimensions(current["aspect"])
            fits = abs(data["width"] / data["height"] - width / height) < .02
            label = f"Agent · {Path(relative).stem}"[:120]
            if not fits:
                label += f" · lệch khung {data['width']}×{data['height']}"
            entry = {
                "id": export_id, "label": label, "path": relative, "poster": poster,
                "seconds": data["seconds"], "frames": data["frames"], "width": data["width"], "height": data["height"],
                "subtitle": None, "srt": None, "subtitleLanguage": None, "created": project.now(),
                "baseRevision": current["revision"], "source": "agent", "run": run["id"],
            }
            listed = next((item for item in current["exports"] if item["path"] == relative), None)
            if listed:
                listed.clear()
                listed.update(entry)
            else:
                current["exports"].append(entry)
            project.save(directory, current)
        films.append({"path": relative, "label": label, "width": data["width"], "height": data["height"],
                      "seconds": data["seconds"], "matchesProjectFrame": fits})
    return films


def caption_work(directory: Path, state: dict, source: dict, language: str):
    from workshop import captions

    def work(job_id, progress):
        result = captions.export(directory, state, source, language, job_id, progress)
        with LOCK:
            _, current = project.load(state["id"])
            current["exports"].append(result)
            project.save(directory, current)
        return f"Đã xuất video phụ đề {captions.LANGUAGES[language]} và tệp SRT"
    return work
