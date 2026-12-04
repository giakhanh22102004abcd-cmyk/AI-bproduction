"""Vertex-only media transport with recoverable operation handles."""

from __future__ import annotations

import base64
import binascii
import io
import os
import re
import threading
import time
from pathlib import Path
from urllib.parse import quote

import google.auth
import google.auth.exceptions
import requests
from google.auth.transport.requests import Request
from google.oauth2 import service_account
from PIL import Image, ImageOps

from tools.google_credentials import CLOUD_PLATFORM_SCOPE
from workshop.project import WorkshopError, read_json, write_json

OMNI = "gemini-omni-1.2-flash"
VEO_FAST = "veo-3.1-fast-generate-001"
VEO = "veo-3.1-generate-001"
NANO = "gemini-nano-banana-2.1"
MODELS = {
    OMNI: {"label": "Gemini Omni 1.2 Flash", "min": 3, "max": 15, "usdSecond": .069504},
    VEO_FAST: {"label": "Veo 3.1 Fast", "seconds": [4, 6, 8], "usdSecond": .10},
    VEO: {"label": "Veo 3.1", "seconds": [4, 6, 8], "usdSecond": .40},
}
# Photos of the subject sent as reference images (instances[].referenceImages, referenceType "asset"). Google lists
# them for Veo 3.1 and Veo 3.1 Fast and not for Veo 3.1 Lite, up to three per request, never together with a first or
# last frame, and an 8 second clip for Veo 3.1. For Fast the page states no length, so the workshop holds it to 8
# seconds as well (Veo 3.1 model page, its reference-image guide and VideoGenerationModelInstance, read December 2026).
REFERENCE_MODELS = (VEO, VEO_FAST)
REFERENCE_SECONDS = 8
REFERENCE_LIMIT = 3
PRICING = "https://cloud.google.com/model-garden/pricing"
GLOBAL = "https://aiplatform.googleapis.com"
REGIONAL = "https://us-central1-aiplatform.googleapis.com"
SETTINGS_LOCK = threading.RLock()
POLL_SECONDS = 8
# A paid run is already accepted while the workshop waits for its clip, so one dropped connection must not end
# the job: this many polls in a row may fail (network, HTTP 408/429/5xx) before the wait gives up.
POLL_PATIENCE = 8
# What Veo is told to leave out (parameters.negativePrompt). Overlays are never wanted: every title is set in post.
NEGATIVE_OVERLAYS = ("captions, subtitles, title cards, watermarks, logo overlays, user interface overlays, "
                     "garbled or misspelled lettering")
NEGATIVE_PHYSICS = ("split or duplicated screens, warped or melting objects, morphing shapes, duplicated or fused parts, "
                    "extra or fused fingers, cables entering the wrong port, flicker")
NEGATIVE_LETTERING = "brand names, product labels invented by the model, added text on products or screens"


def home() -> Path:
    if override := os.environ.get("XDP_HOME"):
        return Path(override)
    return Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "XuongDungPhim"


def settings_path() -> Path:
    return home() / "settings.json"


def get_settings() -> dict:
    with SETTINGS_LOCK:
        if settings_path().is_file():
            return read_json(settings_path())
        return {
            "project": os.environ.get("GOOGLE_CLOUD_PROJECT", ""),
            "credential": os.environ.get("GOOGLE_APPLICATION_CREDENTIALS", ""), "checked": None,
        }


def validate_project(project: str) -> str:
    value = project.strip()
    if not re.fullmatch(r"[a-z][a-z0-9-]{4,28}[a-z0-9]", value):
        raise WorkshopError("Project ID Google Cloud không hợp lệ.")
    return value


def configure(project: str, credential: str) -> dict:
    project = validate_project(project)
    credential = credential.strip().strip('"')
    if credential:
        path = Path(credential).expanduser()
        if not path.is_absolute() or path.suffix.lower() != ".json" or not path.is_file():
            raise WorkshopError("Hãy nhập đường dẫn đầy đủ tới tệp Service Account JSON.")
        credential = str(path.resolve())
    result = {"project": project, "credential": credential, "checked": None}
    with SETTINGS_LOCK:
        write_json(settings_path(), result)
    return result


def allows_length(model: str, seconds: int | float) -> bool:
    if not float(seconds).is_integer():
        return False
    rule = MODELS[model]
    if "seconds" in rule:
        return seconds in rule["seconds"]
    return rule["min"] <= seconds <= rule["max"]


def allows_references(model: str | None, seconds: int | float) -> bool:
    """A clip this model makes from reference images of the subject: Veo 3.1 or Veo 3.1 Fast, 8 seconds."""
    return model in REFERENCE_MODELS and float(seconds or 0) == REFERENCE_SECONDS


def media_quote(model: str, seconds: float, kind: str) -> float:
    if kind == "frame":
        # Nano Banana 2.1 at 1K. Input images and reasoning are metered separately.
        return .0336
    return round(MODELS[model]["usdSecond"] * seconds, 6)


class ProviderError(WorkshopError):
    """uncertain: a paid request may have been accepted without a handle. terminal: the run is over, asking again
    will not help. transient: the answer did not arrive (network, HTTP 408/429/5xx), asking again may work.
    http: the status Vertex answered with, when it answered."""

    def __init__(self, message: str, *, uncertain=False, terminal=False, transient=False, http: int | None = None):
        super().__init__(message, 502)
        self.uncertain = uncertain
        self.terminal = terminal
        self.transient = transient
        self.http = http


def negative_prompt(commercial: bool) -> str:
    """Things Veo should keep out of the clip. Customer films also keep every brand name and label out."""
    parts = [NEGATIVE_OVERLAYS, NEGATIVE_PHYSICS] + ([NEGATIVE_LETTERING] if commercial else [])
    return ", ".join(parts)


class VertexClient:
    def __init__(self, settings: dict):
        self.project = validate_project(settings.get("project", ""))
        scopes = [CLOUD_PLATFORM_SCOPE]
        try:
            path = settings.get("credential")
            if path:
                creds = service_account.Credentials.from_service_account_file(path, scopes=scopes)
            else:
                creds, _ = google.auth.default(scopes=scopes)
            self.credentials = creds
            self.refresh()
        except Exception as exc:
            raise WorkshopError("Không xác thực được Google Cloud. Kiểm tra Service Account JSON hoặc Google ADC.") from exc

    def refresh(self) -> None:
        if not self.credentials.valid:
            self.credentials.refresh(Request())

    def call(self, method: str, url: str, body: dict | None = None, *, submit: bool = False, timeout: int = 85) -> dict:
        try:
            self.refresh()
            response = requests.request(
                method, url, json=body, allow_redirects=False, timeout=(12, timeout),
                headers={"Authorization": f"Bearer {self.credentials.token}", "x-goog-user-project": self.project},
            )
        except requests.Timeout as exc:
            raise ProviderError("Vertex AI chưa trả lời trong thời gian chờ.", uncertain=submit, transient=True) from exc
        except requests.RequestException as exc:
            raise ProviderError("Không nhận được phản hồi từ Vertex AI.", uncertain=submit, transient=True) from exc
        except google.auth.exceptions.TransportError as exc:      # the token refresh could not reach Google
            raise ProviderError("Không kết nối được tới Google để làm mới phiên đăng nhập.", uncertain=submit, transient=True) from exc
        except Exception as exc:
            raise ProviderError("Phiên Google Cloud đã hết hoặc kết nối bị gián đoạn.", uncertain=submit) from exc
        code = response.status_code
        if code >= 400 or code < 200 or code >= 300:
            try:
                error = response.json()["error"].get("message", "")
            except (ValueError, KeyError, AttributeError, TypeError):
                error = ""
            uncertain = submit and (code >= 500 or code == 408)
            terminal = code in {400, 403, 404, 422} and not submit
            transient = code in {408, 429} or code >= 500
            raise ProviderError(f"Vertex AI HTTP {code}. {error[:420]}", uncertain=uncertain, terminal=terminal,
                                transient=transient, http=code)
        try:
            return response.json()
        except ValueError as exc:
            raise ProviderError("Phản hồi Vertex AI sai định dạng.", uncertain=submit, transient=True) from exc

    def probe(self) -> None:
        path = f"{GLOBAL}/v1/projects/{self.project}/locations/global/publishers/google/models"
        data = self.call("POST", f"{path}/gemini-3.1-flash-lite:countTokens", {
            "contents": [{"role": "user", "parts": [{"text": "Kiểm tra kết nối Xưởng Dựng Phim."}]}],
        }, timeout=25)
        if "totalTokens" not in data:
            raise ProviderError("Vertex AI chưa trả kết quả kiểm tra.")

    def image_bytes(self, path: Path, aspect: str | None = None) -> str:
        with Image.open(path) as original:
            raster = original.convert("RGB")
            if aspect:
                dims = (720, 1280) if aspect == "9:16" else (1280, 720)
                raster = ImageOps.fit(raster, dims, Image.Resampling.LANCZOS)
            else:
                raster.thumbnail((1280, 1280), Image.Resampling.LANCZOS)
            buf = io.BytesIO()
            raster.save(buf, "JPEG", quality=92)
        return base64.b64encode(buf.getvalue()).decode("ascii")

    def interactions(self) -> str:
        return f"{GLOBAL}/v1beta1/projects/{self.project}/locations/global/interactions"

    def veo_operation(self, model: str) -> str:
        return f"{REGIONAL}/v1/projects/{self.project}/locations/us-central1/publishers/google/models/{model}"

    def start_video(self, model: str, prompt: str, seconds: int, aspect: str,
                    first: Path | None, last: Path | None, label: str, negative: str = "",
                    references: list[Path] | None = None) -> str:
        """Submit one clip. references are real photos of the subject sent to Veo as reference images, in place of a
        first and last frame: Google's request has either the frames or the reference images, never both."""
        if references and (first or last or not allows_references(model, seconds) or len(references) > REFERENCE_LIMIT):
            # Refused here, before anything is sent: a request Google documents as invalid is never paid for.
            raise ProviderError(f"Ảnh tham chiếu chỉ gửi cho Veo 3.1 hoặc Veo 3.1 Fast, clip {REFERENCE_SECONDS} giây, "
                                f"tối đa {REFERENCE_LIMIT} ảnh và không kèm ảnh đầu, ảnh cuối. Chưa gửi gì tới Vertex AI.",
                                terminal=True)
        frames = [self.image_bytes(path, aspect) for path in (first, last) if path]
        if model == OMNI:
            if len(frames) == 2:
                prompt += "\nThe first attached image is the first frame. The second is the exact final frame."
            body = {
                "model": model, "background": True, "store": True,
                "labels": {"app": "xuong-dung-phim", "shot": label.lower()},
                "input": [{"type": "text", "text": prompt}] + [
                    {"type": "image", "data": data, "mime_type": "image/jpeg"} for data in frames
                ],
                "response_format": [{
                    "type": "video", "delivery": "inline", "aspect_ratio": aspect,
                    "resolution": "720p", "duration": f"{seconds}s",
                }],
                "generation_config": {"video_config": {"task": "image_to_video" if frames else "text_to_video"}},
            }
            reference = self.call("POST", self.interactions(), body, submit=True).get("id")
        else:
            instance = {"prompt": prompt}
            for key, data in zip(("image", "lastFrame"), frames):
                instance[key] = {"bytesBase64Encoded": data, "mimeType": "image/jpeg"}
            if references:
                # The whole photo, not cropped to the clip's frame: the product must be all there to be copied.
                instance["referenceImages"] = [
                    {"image": {"bytesBase64Encoded": self.image_bytes(path), "mimeType": "image/jpeg"},
                     "referenceType": "asset"}
                    for path in references
                ]
            body = {
                "instances": [instance],
                "parameters": {
                    "sampleCount": 1, "aspectRatio": aspect, "resolution": "720p",
                    "durationSeconds": seconds, "generateAudio": True,
                    **({"negativePrompt": negative[:900]} if negative else {}),
                },
            }
            reference = self.call("POST", f"{self.veo_operation(model)}:predictLongRunning", body, submit=True).get("name")
        if not isinstance(reference, str) or not reference:
            raise ProviderError("Vertex AI không trả mã công việc. Cần kiểm tra lượt gửi.", uncertain=True)
        return reference

    def collect_video(self, model: str, reference: str) -> tuple[str, bytes | None]:
        if model == OMNI:
            data = self.call("GET", f"{self.interactions()}/{quote(reference, safe='')}", timeout=100)
            status = data.get("status")
            if status in {"failed", "cancelled", "canceled", "expired", "requires_action", "incomplete"}:
                raise ProviderError(f"Google kết thúc lượt tạo với trạng thái {status}.", terminal=True)
            if status != "completed":
                return "pending", None
            content = [item for step in data.get("steps", []) if step.get("type") == "model_output"
                       for item in step.get("content", [])]
            encoded = next((c.get("data") for c in content if c.get("type") == "video" and c.get("data")), None)
        else:
            data = self.call("POST", f"{self.veo_operation(model)}:fetchPredictOperation", {"operationName": reference}, timeout=100)
            if not data.get("done"):
                return "pending", None
            if data.get("error"):
                raise ProviderError(f"Veo trả lỗi. {str(data['error'].get('message', ''))[:360]}", terminal=True)
            result = data.get("response", {})
            encoded = next((v.get("bytesBase64Encoded") for v in result.get("videos", []) if v.get("bytesBase64Encoded")), None)
        if not encoded:
            raise ProviderError("Vertex không trả clip trực tiếp. Kiểm tra phản hồi và bộ lọc nội dung.", terminal=True)
        try:
            video = base64.b64decode(encoded, validate=True)
        except (binascii.Error, ValueError) as exc:      # a clip cut off on the way: the run is done, fetch it again
            raise ProviderError("Clip tải về chưa trọn vẹn.", transient=True) from exc
        if len(video) < 16 or video[4:8] != b"ftyp":
            raise ProviderError("Vertex trả một tệp MP4 không đọc được.", terminal=True)
        return "completed", video

    def wait_video(self, model: str, reference: str, timeout: int = 900, *, sleep=time.sleep) -> bytes:
        """Poll the accepted run until its clip arrives. A poll that gets no answer is asked again, with a longer
        pause each time: the run goes on at Google either way, and nothing is ever submitted twice."""
        deadline = time.monotonic() + timeout
        failures = 0
        while time.monotonic() < deadline:
            try:
                status, data = self.collect_video(model, reference)
            except ProviderError as exc:
                if exc.terminal or not exc.transient:
                    raise
                failures += 1
                if failures > POLL_PATIENCE:
                    raise ProviderError(
                        "Mất kết nối tới Vertex AI khi chờ clip. Lượt tạo đã được Google nhận và mã đã lưu: "
                        "bấm Lấy kết quả ở góc quay để tải clip về, không cần gửi lại.", transient=True) from exc
                sleep(min(POLL_SECONDS * failures, 40))
                continue
            failures = 0
            if status == "completed":
                return data
            sleep(POLL_SECONDS)
        raise ProviderError("Vertex đang xử lý. Bạn có thể dùng Lấy kết quả để tiếp tục từ mã đã lưu.")

    def frame(self, prompt: str, aspect: str, references: list[Path]) -> bytes:
        parts = [{"text": prompt}] + [
            {"inlineData": {"data": self.image_bytes(path), "mimeType": "image/jpeg"}} for path in references
        ]
        route = f"{GLOBAL}/v1/projects/{self.project}/locations/global/publishers/google/models/{NANO}:generateContent"
        result = self.call("POST", route, {
            "contents": [{"role": "user", "parts": parts}],
            "generationConfig": {"responseModalities": ["TEXT", "IMAGE"], "imageConfig": {"aspectRatio": aspect}},
        }, submit=True, timeout=180)
        for candidate in result.get("candidates", []):
            for item in candidate.get("content", {}).get("parts", []):
                data = item.get("inlineData", {})
                if data.get("mimeType", "").startswith("image/") and data.get("data"):
                    return base64.b64decode(data["data"], validate=True)
        raise ProviderError("Nano Banana 2.1 không trả ảnh. Kiểm tra prompt và lượt tạo.", terminal=True)
