"""The customer's real photos sent to Veo 3.1 as reference images for a product shot.

What Google's pages say (Veo 3.1 model page, its reference-image guide and VideoGenerationModelInstance, read
December 2026): reference images of type "asset" are listed for Veo 3.1 and Veo 3.1 Fast and not for Veo 3.1 Lite,
up to three per request, an 8 second clip for Veo 3.1, and a request with reference images carries no first or last
frame. For Veo 3.1 Fast no length is stated, so the workshop holds it to 8 seconds too.

These tests pin how the workshop follows that: only real photos of the product may go, never the logo, a mood picture
or a screen capture; the request body; a clip prompt that speaks of reference images only when they are sent; the
prompt control rules; and the way back to a first frame built from the real photos when the model or the length does
not allow reference images. No test reaches Google: the client is a bare object or a fake.
"""

from __future__ import annotations

import base64
import io

import pytest
from PIL import Image

from workshop import brand

OMNI, VEO_FAST, VEO = "gemini-omni-1.2-flash", "veo-3.1-fast-generate-001", "veo-3.1-generate-001"
HANDS = "Chỉ thấy bàn tay hoặc dáng người, không rõ mặt"
SNAPSHOT = {
    "khach": {"ten_du_an": "Máy khuếch tán Lam Ngọc"},
    "phieu": {"ten_bo": "Hướng dẫn, kỹ thuật, khoa học"},
    "tom_luoc": {
        "san_pham": "Máy khuếch tán tinh dầu LN-20", "thuong_hieu": "LAM NGỌC", "noi_dang": "Website", "do_dai": "30 giây",
        "giu_dung": "Hình dáng, kích thước, Màu sắc, chất liệu",
        "hinh_dang": "Thân trụ trắng nhám cao 18 cm, nắp gỗ sồi, một nút tròn phía trước",
        "nguoi": HANDS, "ai": "Đồng ý, nhưng không tạo người thật hoặc giọng người thật",
    },
}
OPENING = "Close-up of the white diffuser on a pale oak table, 50 mm, eye level, soft window light from the left."
ACTION = "0-3 s a hand lifts the oak lid straight up. 3-8 s the lid rests beside the base; end on the open tank."
LIBRARY = [
    {"id": "photo1", "name": "may.jpg", "role": "reference", "kind": "image", "path": "assets/images/photo1.jpg"},
    {"id": "prop1", "name": "nap-go.jpg", "role": "prop", "kind": "image", "path": "assets/images/prop1.jpg"},
    {"id": "mood1", "name": "phong-cach.jpg", "role": "style", "kind": "image", "path": "assets/images/mood1.jpg"},
    {"id": "screen1", "name": "hen-gio.jpg", "role": "screen", "kind": "image", "path": "assets/images/screen1.jpg"},
    {"id": "hero1", "name": "SH-01 · Khung đầu", "role": "frame", "kind": "image", "path": "assets/images/hero1.jpg"},
    {"id": "logo1", "name": "logo.png", "role": "logo", "kind": "image", "path": "assets/images/logo1.png"},
    {"id": "face1", "name": "nhan-vat.jpg", "role": "character", "kind": "image", "path": "assets/images/face1.jpg"},
    {"id": "place1", "name": "cua-hang.jpg", "role": "location", "kind": "image", "path": "assets/images/place1.jpg"},
]


def customer_state(model: str = VEO) -> dict:
    profile = brand.profile_from_snapshot(SNAPSHOT)
    state = {"id": "bp-refs-v1", "title": "Máy khuếch tán", "aspect": "9:16", "duration": 30, "model": model, "brand": profile,
             "bible": "White matte cylinder with an oak lid, one round button at the front. Bright, calm room.",
             "library": [dict(asset) for asset in LIBRARY], "shots": [], "scenes": [], "coverage": []}
    state["branding"] = brand.branding_defaults(profile, state["aspect"], state["duration"])
    return state


def a_shot(number: int = 1, seconds: float = 8, **fields) -> dict:
    project = pytest.importorskip("workshop.project")
    shot = project.default_shot(f"SH-{number:02}", "SC-01", f"Góc {number}", seconds)
    shot.update(picture="Máy khuếch tán trên bàn gỗ", opening=OPENING, action=ACTION, camera="Locked off.",
                sound="Soft room tone.", continuity="Same unit and table as the previous shot.",
                check="Máy giống ảnh thật, nắp gỗ sồi", avoid="No added lettering.")
    shot.update(fields)
    return shot


def codes(issues: list[dict], level: str | None = None) -> list[str]:
    return [entry["code"] for entry in issues if level is None or entry["level"] == level]


def ids(assets: list[dict]) -> list[str]:
    return [asset["id"] for asset in assets]


def bare_client(vertex):
    """A client without Google credentials: only the methods under test run, and call() is replaced."""
    client = object.__new__(vertex.VertexClient)
    client.project = "du-an-thu"
    sent = []

    def call(method, url, body=None, **options):
        sent.append({"method": method, "url": url, "body": body, **options})
        return {"name": "operations/1", "id": "interaction-1"}

    client.call = call
    return client, sent


def picture(path, size: tuple[int, int], colour: tuple[int, int, int]):
    Image.new("RGB", size, colour).save(path)
    return path


# ---------- which photos may go, and when ----------

def test_only_real_photos_of_the_product_may_be_reference_images():
    planning = pytest.importorskip("workshop.planning")
    state = customer_state()
    every_role = ["mood1", "photo1", "logo1", "screen1", "hero1", "face1", "place1", "prop1"]
    assert ids(planning.reference_photos(state, a_shot(references=every_role))) == ["photo1", "prop1"]   # in the order attached
    shot = a_shot(veoReferences=True, references=["mood1", "photo1", "prop1"])
    assert ids(planning.clip_references(state, shot)) == ["photo1", "prop1"] and planning.reference_fallback(state, shot) == ""
    state["library"] += [{"id": f"photo{n}", "name": f"may-{n}.jpg", "role": "product", "kind": "image",
                          "path": f"assets/images/photo{n}.jpg"} for n in (2, 3)]
    assert ids(planning.reference_photos(state, a_shot(references=["photo1", "prop1", "photo2", "photo3"]))) == [
        "photo1", "prop1", "photo2"]                                                   # three at most

    nothing_real = a_shot(veoReferences=True, references=["mood1", "hero1", "face1"])
    assert planning.clip_references(state, nothing_real) == []
    assert "chưa gắn ảnh thật nào" in planning.reference_fallback(state, nothing_real)


@pytest.mark.parametrize("model, seconds, words", [
    (OMNI, 8, "Gemini Omni 1.2 Flash"), (VEO, 6, "góc này dài 6 giây"), (VEO_FAST, 4, "góc này dài 4 giây"),
])
def test_another_model_or_length_falls_back_to_the_first_frame(model, seconds, words):
    planning = pytest.importorskip("workshop.planning")
    shot = a_shot(seconds=seconds, veoReferences=True, references=["photo1"])
    state = customer_state(model)
    assert planning.clip_references(state, shot) == [] and words in planning.reference_fallback(state, shot)
    assert planning.needs_frame(state, shot)                                           # the draft builds a frame from the photo


def test_the_option_is_the_editors_and_holds_for_veo_3_1_and_its_fast_version_at_8_seconds():
    planning = pytest.importorskip("workshop.planning")
    vertex = pytest.importorskip("workshop.vertex")
    shot = a_shot(veoReferences=True, references=["photo1"])
    for model in (VEO, VEO_FAST):
        assert ids(planning.clip_references(customer_state(model), shot)) == ["photo1"]
        assert not planning.needs_frame(customer_state(model), shot)                    # no frame is made for this clip
    off = {**shot, "veoReferences": False}
    assert planning.clip_references(customer_state(), off) == [] and planning.reference_fallback(customer_state(), off) == ""
    real = {**shot, "still": "screen1"}                                                 # a shot built from a real picture
    assert planning.clip_references(customer_state(), real) == [] and planning.reference_fallback(customer_state(), real) == ""
    assert [vertex.allows_references(model, seconds) for model, seconds in (
        (VEO, 8), (VEO_FAST, 8.0), (VEO, 4), (VEO_FAST, 6), (OMNI, 8), ("veo-3.1-lite-generate-001", 8))] == [
        True, True, False, False, False, False]


# ---------- the request Veo receives ----------

def test_veo_gets_the_photos_as_asset_reference_images_and_no_frame(tmp_path):
    vertex = pytest.importorskip("workshop.vertex")
    client, sent = bare_client(vertex)
    photo = picture(tmp_path / "may.png", (1800, 2400), (220, 220, 215))
    lid = picture(tmp_path / "nap.jpg", (600, 400), (150, 110, 60))
    assert client.start_video(VEO_FAST, "prompt", 8, "9:16", None, None, "sh-01", negative="captions",
                              references=[photo, lid]) == "operations/1"
    request = sent[0]
    assert request["method"] == "POST" and request["submit"] is True
    assert request["url"].endswith("/publishers/google/models/veo-3.1-fast-generate-001:predictLongRunning")
    instance = request["body"]["instances"][0]
    assert set(instance) == {"prompt", "referenceImages"}                              # no image, no lastFrame
    assert [entry["referenceType"] for entry in instance["referenceImages"]] == ["asset", "asset"]
    image = instance["referenceImages"][0]["image"]
    assert set(image) == {"bytesBase64Encoded", "mimeType"} and image["mimeType"] == "image/jpeg"
    with Image.open(io.BytesIO(base64.b64decode(image["bytesBase64Encoded"]))) as decoded:
        assert decoded.format == "JPEG" and decoded.size == (960, 1280)               # the whole photo, not cut to 9:16
    parameters = request["body"]["parameters"]
    assert (parameters["durationSeconds"], parameters["aspectRatio"], parameters["negativePrompt"]) == (8, "9:16", "captions")


def test_without_reference_images_veo_still_gets_the_first_frame(tmp_path):
    vertex = pytest.importorskip("workshop.vertex")
    client, sent = bare_client(vertex)
    frame = picture(tmp_path / "khung.png", (1280, 720), (90, 90, 90))
    client.start_video(VEO, "prompt", 4, "16:9", frame, None, "sh-02")
    instance = sent[0]["body"]["instances"][0]
    assert set(instance) == {"prompt", "image"} and instance["image"]["mimeType"] == "image/jpeg"


def test_a_request_google_documents_as_invalid_is_refused_before_it_is_sent(tmp_path):
    vertex = pytest.importorskip("workshop.vertex")
    client, sent = bare_client(vertex)
    photo = picture(tmp_path / "may.png", (400, 400), (220, 220, 215))
    for model, seconds, first, references in (
        (VEO_FAST, 8, photo, [photo]),                  # with a first frame
        (OMNI, 8, None, [photo]),                       # a model without reference images
        ("veo-3.1-lite-generate-001", 8, None, [photo]),
        (VEO, 6, None, [photo]),                        # not an 8 second clip
        (VEO, 8, None, [photo] * 4),                    # more than three
    ):
        with pytest.raises(vertex.ProviderError, match="Chưa gửi gì") as refused:
            client.start_video(model, "prompt", seconds, "9:16", first, None, "sh-01", references=references)
        assert refused.value.terminal and not refused.value.uncertain                 # nothing pending, nothing to collect
    assert sent == []


# ---------- what the clip prompt says ----------

def test_the_clip_prompt_speaks_of_reference_images_only_when_they_are_sent():
    planning = pytest.importorskip("workshop.planning")
    state = customer_state()
    shot = a_shot(veoReferences=True, first="hero1", last="hero1", references=["mood1", "photo1", "prop1"])
    prompt = planning.motion_prompt(state, shot)
    assert "Reference images, in order: Reference image 1 is a real photo sent by the customer" in prompt
    assert "Reference image 2 is a photo of the real object the film shows." in prompt and "Reference image 3" not in prompt
    assert "Wherever the product appears it is the one in the reference images" in prompt
    assert "Anything printed on the product stays as it is in the reference images" in prompt
    # the first frame exists but is not sent, so the prompt never points at one, nor says the product has no picture
    assert "first frame" not in prompt.lower() and "last frame" not in prompt.lower()
    assert "No picture of the real product accompanies this clip" not in prompt and "mood" not in prompt
    order = [prompt.index(label) for label in ("Reference images, in order:", "Motion and ending:", "Rules:", "Writing:", "Film canon")]
    assert order == sorted(order) and len(prompt) <= planning.CLIP_PROMPT_LIMIT

    usual = planning.motion_prompt(state, {**shot, "veoReferences": False})
    assert "First frame: Start exactly on the attached first frame" in usual and "reference image" not in usual.lower()
    for fallback in (planning.motion_prompt(customer_state(OMNI), shot), planning.motion_prompt(state, {**shot, "seconds": 6})):
        assert "First frame:" in fallback and "reference image" not in fallback.lower()


def test_the_reference_section_does_not_depend_on_a_customer_brand():
    planning = pytest.importorskip("workshop.planning")
    plain = {"id": "phim-thu", "title": "Phim thử", "aspect": "16:9", "duration": 12, "model": VEO, "bible": "",
             "library": [dict(LIBRARY[0])], "shots": [], "scenes": [], "coverage": []}
    prompt = planning.motion_prompt(plain, a_shot(veoReferences=True, references=["photo1"]))
    assert "Reference image 1 is a real photo sent by the customer" in prompt and "Rules:" not in prompt
    assert "Wherever the product appears it is the one in the reference images" in prompt


# ---------- the prompt control ----------

def test_a_product_shot_sent_with_reference_images_is_anchored_to_the_real_photos():
    control = pytest.importorskip("workshop.control")
    state = customer_state()
    shot = a_shot(veoReferences=True, references=["photo1"])
    assert codes(control.shot_issues(state, shot, "take")) == []                       # no NO_FIRST_FRAME, no UNANCHORED_SUBJECT
    assert codes(control.shot_issues(state, shot, "draft")) == []
    assert codes(control.shot_issues(state, {**shot, "veoReferences": False}, "take"), "block") == ["NO_FIRST_FRAME"]
    hint = control.shot_issues(state, {**shot, "veoReferences": False}, "take")[0]["fix"]
    assert "Tạo khung đầu" in hint and "Gửi ảnh thật làm ảnh tham chiếu" in hint      # Veo 3.1: the option is offered
    assert "ảnh tham chiếu" not in control.shot_issues(customer_state(OMNI), {**shot, "veoReferences": False}, "take")[0]["fix"]


@pytest.mark.parametrize("model, seconds, references, words", [
    (OMNI, 8, ["photo1"], "Gemini Omni 1.2 Flash"), (VEO, 6, ["photo1"], "6 giây"), (VEO, 8, ["mood1"], "chưa gắn ảnh thật"),
])
def test_a_shot_that_falls_back_is_told_why_and_needs_its_first_frame_again(model, seconds, references, words):
    control = pytest.importorskip("workshop.control")
    state = customer_state(model)
    state["coverage"] = [{"id": "R2", "kind": "subject", "text": "x", "shots": ["SH-01"]}]
    shot = a_shot(seconds=seconds, veoReferences=True, references=references)
    found = control.shot_issues(state, shot, "take")
    assert codes(found, "block") == ["NO_FIRST_FRAME"] and codes(found, "warn") == ["REFERENCE_FALLBACK"]
    assert words in next(entry["text"] for entry in found if entry["code"] == "REFERENCE_FALLBACK")
    assert codes(control.shot_issues(state, {**shot, "first": "hero1"}, "take")) == ["REFERENCE_FALLBACK"]
    assert "REFERENCE_FALLBACK" not in codes(control.shot_issues(state, shot, "frame"))   # making the frame is the way back


def test_a_fragile_object_still_wants_an_approved_first_frame():
    control = pytest.importorskip("workshop.control")
    state = customer_state()
    shot = a_shot(veoReferences=True, first="hero1", references=["photo1"],
                  action="0-4 s a hand pushes the USB plug into the port at the back. 4-8 s the light comes on; hold.")
    found = control.shot_issues(state, shot, "take")
    assert codes(found) == ["FRAGILE_OBJECT"] and "ảnh tham chiếu" in found[0]["text"]
    assert codes(control.shot_issues(state, {**shot, "veoReferences": False}, "take")) == []


def test_the_preview_lists_the_reference_images_in_place_of_the_frames():
    control = pytest.importorskip("workshop.control")
    shot = a_shot(veoReferences=True, first="hero1", references=["mood1", "photo1", "prop1"])
    seen = control.preview(customer_state(), shot)
    assert ids(seen["clip"]["references"]) == ["photo1", "prop1"] and seen["clip"]["fallback"] == ""
    assert (seen["clip"]["first"], seen["clip"]["last"]) == (False, False)
    assert ids(seen["frame"]["images"]) == ["mood1", "photo1", "prop1"]                # a frame, if made, keeps its photos
    omni = control.preview(customer_state(OMNI), shot)
    assert omni["clip"]["references"] == [] and omni["clip"]["first"] is True and "Gemini Omni" in omni["clip"]["fallback"]


# ---------- the clip job, with a fake Vertex client ----------

@pytest.mark.parametrize("model", [VEO_FAST, OMNI])
def test_the_clip_job_sends_the_real_photos_only_on_the_reference_route(tmp_path, monkeypatch, model):
    jobs = pytest.importorskip("workshop.jobs")
    project = pytest.importorskip("workshop.project")
    vertex = pytest.importorskip("workshop.vertex")
    checkpoint = pytest.importorskip("lib.checkpoint")
    monkeypatch.setattr(project, "PROJECTS_DIR", tmp_path / "projects")
    monkeypatch.setattr(checkpoint, "PROJECTS_DIR", tmp_path / "projects")
    directory, state = project.new_project("Phim thử", "brief", "9:16", 24, model, "ai", project_id="bp-refs-v1")
    state["library"] = [dict(asset) for asset in LIBRARY]
    state["shots"] = [a_shot(1, 8, veoReferences=True, first="hero1", references=["mood1", "photo1"]),
                      a_shot(2, 4, veoReferences=True, first="hero1", references=["photo1"])]
    project.save(directory, state)
    calls, delivered = [], []

    class Client:
        project = "du-an-thu"

        def __init__(self, settings):
            pass

        def start_video(self, model, prompt, seconds, aspect, first, last, label, negative="", **route):
            calls.append({"label": label, "first": first, "last": last, "prompt": prompt, **route})
            return f"operations/{label}"

        def wait_video(self, model, operation):
            return b"\x00\x00\x00\x18ftypmp42" + b"\x00" * 16

    monkeypatch.setattr(vertex, "VertexClient", Client)
    monkeypatch.setattr(jobs, "deliver", lambda directory, state, shot_id, run, raw: delivered.append(shot_id))
    jobs.cloud_work(directory, state, state["shots"], "take", {})("job", lambda index, message: None)

    eight, four = calls
    frame = project.local(directory, "assets/images/hero1.jpg")
    if model == VEO_FAST:
        assert (eight["first"], eight["last"]) == (None, None)
        assert eight["references"] == [project.local(directory, "assets/images/photo1.jpg")]   # the mood picture stays home
        assert "Reference image 1" in eight["prompt"] and "First frame:" not in eight["prompt"]
    else:
        assert "references" not in eight and eight["first"] == frame and "Reference image" not in eight["prompt"]
    assert "references" not in four and four["first"] == frame and "First frame:" in four["prompt"]   # 4 seconds: the usual way
    _, saved = project.load("bp-refs-v1")
    assert [run.get("references") for run in saved["vertexRuns"]] == [["photo1"] if model == VEO_FAST else None, None]
    assert delivered == ["SH-01", "SH-02"]


# ---------- the editor's side: the option, the quote, the prompt ----------

@pytest.fixture
def api(tmp_path, monkeypatch):
    project = pytest.importorskip("workshop.project")
    checkpoint = pytest.importorskip("lib.checkpoint")
    testclient = pytest.importorskip("starlette.testclient")
    application = pytest.importorskip("workshop.application")
    vertex = pytest.importorskip("workshop.vertex")
    monkeypatch.setattr(project, "PROJECTS_DIR", tmp_path / "projects")
    monkeypatch.setattr(checkpoint, "PROJECTS_DIR", tmp_path / "projects")
    monkeypatch.setenv("XDP_HOME", str(tmp_path / "home"))
    monkeypatch.delenv("XDP_PASSWORD", raising=False)
    monkeypatch.delenv("XDP_INTAKE_TOKEN", raising=False)
    client = testclient.TestClient(application.create_app(), base_url="http://127.0.0.1:8767")
    client.headers.update({"X-Workshop": "1"})
    pid = client.post("/workshop/api/projects", json={"title": "Máy khuếch tán", "duration": 30, "model": VEO_FAST}).json()["id"]
    directory, state = project.load(pid)
    template = customer_state(VEO_FAST)
    state.update(brand=template["brand"], branding=template["branding"], library=template["library"], bible=template["bible"],
                 approved=True, scenes=[{"id": "SC-01", "title": "Cảnh 1", "intent": ""}],
                 shots=[a_shot(1, 8, references=["photo1"]), a_shot(2, 4, veoReferences=True, references=["photo1"])],
                 coverage=[{"id": "R2", "kind": "subject", "text": "x", "shots": ["SH-01", "SH-02"]}])
    project.save(directory, state)
    vertex.configure("du-an-thu", "")
    return client, f"/workshop/api/projects/{pid}"


def shot_fields(**changes) -> dict:
    return {"title": "Góc 1", "seconds": 8, "picture": "Máy trên bàn", "opening": OPENING, "action": ACTION,
            "camera": "Locked off.", "continuity": "Same unit as before.", "check": "Máy giống ảnh thật", "avoid": "No lettering.",
            **changes}


def test_the_editor_turns_reference_images_on_and_the_quote_says_what_goes(api):
    client, base = api
    before = client.post(f"{base}/quote", json={"kind": "take", "shot": "SH-01"}).json()
    assert before["blocked"] is True and codes(before["issues"]) == ["NO_FIRST_FRAME"]
    saved = client.put(f"{base}/shots/SH-01", json=shot_fields(references=["mood1", "photo1"], veoReferences=True))
    assert saved.status_code == 200 and saved.json()["shots"][0]["veoReferences"] is True
    quote = client.post(f"{base}/quote", json={"kind": "take", "shot": "SH-01"}).json()
    assert quote["blocked"] is False and codes(quote["issues"]) == []
    assert (quote["items"][0]["references"], quote["items"][0]["first"], quote["baseUsd"]) == (1, False, 0.8)   # 8 s of Veo 3.1 Fast
    seen = client.get(f"{base}/shots/SH-01/prompt").json()
    assert [item["name"] for item in seen["clip"]["references"]] == ["may.jpg"] and "Reference image 1" in seen["clip"]["prompt"]

    draft = client.post(f"{base}/quote", json={"kind": "draft"}).json()
    items = {item["id"]: item for item in draft["items"]}
    assert (items["SH-01"]["references"], items["SH-01"]["newFrame"]) == (1, False)      # no frame is made for it
    assert (items["SH-02"]["references"], items["SH-02"]["newFrame"]) == (0, True)       # 4 seconds: the frame comes first
    assert draft["imageCount"] == 1 and "REFERENCE_FALLBACK" in codes(draft["issues"])

    still = client.put(f"{base}/shots/SH-01", json=shot_fields(still="screen1", references=["photo1"], veoReferences=True)).json()
    assert (still["shots"][0]["veoReferences"], still["shots"][0]["references"]) == (False, [])
    assert client.put(f"{base}/shots/SH-01", json=shot_fields(veoReferences="sometimes")).status_code == 422
