"""Picture prompts, prompt control and shots built from real pictures.

Review of 2026-12-04, on why the pictures came out wrong before anyone could review them:

- the opening-frame prompt was a heap of unlabelled text with photos nobody explained to the model, the product name
  stood in quotation marks (which the image model reads as words to draw), and "no text anywhere" sat next to "keep the
  label";
- a clip was sent from text alone although the customer's photos were in the library, and the video model, which
  only takes English, got the Vietnamese notes written for the reviewers;
- nothing looked at a request before it was paid for: a phone number in the picture note, a face under a "no faces"
  answer, a drawn app screen;
- every customer photo had the same role, so a mood picture and a screen capture were "the product" too.

These tests pin what was done about each: prompts with labelled parts that say what every attached photo is, a
control gate that reads the customer's answers before a request is sent, and shots built from a real picture without
a model.
"""

from __future__ import annotations

import hashlib
import io
import json
import shutil
import zipfile

import pytest
from PIL import Image

from workshop import brand

needs_ffmpeg = pytest.mark.skipif(not (shutil.which("ffmpeg") and shutil.which("ffprobe")), reason="needs FFmpeg")
OMNI, VEO = "gemini-omni-1.2-flash", "veo-3.1-fast-generate-001"
HANDS = "Chỉ thấy bàn tay hoặc dáng người, không rõ mặt"
SNAPSHOT = {
    "khach": {"ten_du_an": "Máy khuếch tán Lam Ngọc"},
    "phieu": {"ten_bo": "Hướng dẫn, kỹ thuật, khoa học"},
    "tom_luoc": {
        "san_pham": "Máy khuếch tán tinh dầu LN-20", "thuong_hieu": "LAM NGỌC",
        "diem_manh": "Chạy êm dưới 30 dB\nTự ngắt khi hết nước", "noi_dang": "Website", "do_dai": "30 giây",
        "giu_dung": "Hình dáng, kích thước, Màu sắc, chất liệu",
        "hinh_dang": "Thân trụ trắng nhám cao 18 cm, nắp gỗ sồi, một nút tròn phía trước",
        "cach_dung": "Mở nắp; đổ nước tới vạch; nhỏ 3 giọt tinh dầu; đậy nắp; bấm nút",
        "nguoi": HANDS, "boi_canh": "Trong nhà, văn phòng, cửa hàng",
        "man_hinh": "Có, tôi gửi ảnh chụp màn hình thật", "man_hinh_noi_dung": "Màn hình hẹn giờ của ứng dụng",
        "cac_buoc": "Mở nắp máy\nĐổ nước tới vạch MAX\nNhỏ 3 giọt tinh dầu\nĐậy nắp và bấm nút nguồn",
        "loi_sai": "Không đổ nước quá vạch MAX", "canh_bat_buoc": "Cận cảnh làn sương bay lên",
        "muc_do": "Kỹ thuật, cần đúng thao tác và thông số", "nguoi_duyet": "Trưởng phòng kỹ thuật",
        "ai": "Đồng ý, nhưng không tạo người thật hoặc giọng người thật",
    },
}
OPENING = "Close-up of the white diffuser on a pale oak table, 50 mm, eye level, soft window light from the left."
ACTION = "0-2 s a hand lifts the oak lid straight up. 2-4 s the lid rests beside the base; end on the open tank."
LIBRARY = [
    {"id": "photo1", "name": "may.jpg", "role": "reference", "kind": "image", "path": "assets/images/photo1.jpg"},
    {"id": "mood1", "name": "phong-cach.jpg", "role": "style", "kind": "image", "path": "assets/images/mood1.jpg"},
    {"id": "screen1", "name": "hen-gio.jpg", "role": "screen", "kind": "image", "path": "assets/images/screen1.jpg"},
    {"id": "hero1", "name": "SH-01 · Khung đầu", "role": "frame", "kind": "image", "path": "assets/images/hero1.jpg"},
    {"id": "logo1", "name": "logo.png", "role": "logo", "kind": "image", "path": "assets/images/logo1.png"},
]


def customer_state(model: str = OMNI, **answers) -> dict:
    """A customer film. answers replace or (with None) remove answers of the form's summary."""
    summary = {**SNAPSHOT["tom_luoc"], **answers}
    profile = brand.profile_from_snapshot({**SNAPSHOT, "tom_luoc": {key: value for key, value in summary.items() if value is not None}})
    state = {"id": "bp-test-v1", "title": "Máy khuếch tán", "aspect": "16:9", "duration": 30, "model": model, "brand": profile,
             "bible": "White matte cylinder with an oak lid, one round button at the front. Bright, calm room.",
             "library": [dict(asset) for asset in LIBRARY], "shots": [], "scenes": [], "coverage": []}
    state["branding"] = brand.branding_defaults(profile, state["aspect"], state["duration"])
    return state


def plain_state(model: str = OMNI) -> dict:
    return {"id": "phim-thu", "title": "Phim thử", "aspect": "16:9", "duration": 12, "model": model, "bible": "",
            "library": [], "shots": [], "scenes": [], "coverage": []}


def a_shot(number: int = 1, **fields) -> dict:
    project = pytest.importorskip("workshop.project")
    shot = project.default_shot(f"SH-{number:02}", "SC-01", f"Góc {number}", 4)
    shot.update(picture="Máy khuếch tán trên bàn gỗ", opening=OPENING, action=ACTION, camera="Locked off.",
                sound="Soft room tone.", continuity="Same unit and table as the previous shot.",
                check="Máy giống ảnh thật, nắp gỗ sồi", avoid="No added lettering.")
    shot.update(fields)
    return shot


def codes(issues: list[dict], level: str | None = None) -> list[str]:
    return [entry["code"] for entry in issues if level is None or entry["level"] == level]


def covers(state: dict, kind: str, *shot_ids: str) -> None:
    state["coverage"] = [{"id": "R2", "kind": kind, "text": "x", "shots": list(shot_ids)}]


# ---------- what the customer said about the pictures ----------

def test_answers_about_the_pictures_reach_the_profile_and_the_requirement_list():
    state = customer_state()
    profile = state["brand"]
    assert profile["people"] == HANDS and profile["reviewer"] == "Trưởng phòng kỹ thuật" and profile["screens"] == brand.SCREENS_SENT
    needed = brand.requirements(state)
    assert [item["kind"] for item in needed] == ["hook", "subject", "strength", "strength", "step", "step", "step", "step", "scene", "match"]
    assert [item["text"] for item in needed if item["kind"] == "step"] == [
        "Bước 1: Mở nắp máy", "Bước 2: Đổ nước tới vạch MAX", "Bước 3: Nhỏ 3 giọt tinh dầu", "Bước 4: Đậy nắp và bấm nút nguồn"]
    assert needed[-1]["text"] == "Giống ảnh thật của khách: Hình dáng, kích thước, Màu sắc, chất liệu"
    rules = brand.storyboard_rules(state)
    for needle in ("9. Story for this type of video. Instruction story", "10. Real appearance.", "11. People. People appear only as hands",
                   "13. Screens. Never ask a model to draw an app", "with still set to that image id", "14. Steps and accuracy.",
                   "Add no step, tool, number", "15. The customer's idea."):
        assert needle in rules, needle
    brief = brand.production_brief(state, SNAPSHOT, {"project_id": "HS-TEST", "package_version": 1}, "01_GOI")
    for needle in ("NỘI DUNG CHUYÊN MÔN", "- Người duyệt chuyên môn: Trưởng phòng kỹ thuật", "- Ảnh thật khách gửi: 1 ảnh (may.jpg)",
                   "- Ảnh phong cách: 1 ảnh (phong-cach.jpg)", "Ảnh chụp màn hình thật: 1 ảnh (hen-gio.jpg)",
                   "- R5 · Bước phải thể hiện đúng: Bước 1: Mở nắp máy", "Người chỉ xuất hiện qua bàn tay"):
        assert needle in brief, needle


@pytest.mark.parametrize("people, consent, code", [
    ("Không có người, chỉ có sản phẩm hoặc cảnh", "", "none"), (HANDS, "", "hands"), ("Người mẫu do AI tạo", "", "generated"),
    ("Người thật của đơn vị (quay hoặc dùng hình thật)", "", "real"), ("Nhờ chúng tôi tư vấn", "", ""),
    ("", brand.NO_REAL_PEOPLE, "generated"), ("", "Đồng ý", ""),
])
def test_who_may_be_seen_follows_the_customer(people, consent, code):
    found, rule = brand.people_policy({"people": people, "aiConsent": consent})
    assert found == code and bool(rule) == bool(code)


@pytest.mark.parametrize("answer, expected", [
    ("Mở nắp / Đổ nước / Bấm nút", ["Mở nắp", "Đổ nước", "Bấm nút"]),
    ("1. Mở nắp 2. Đổ nước 3) Bấm nút", ["Mở nắp", "Đổ nước", "Bấm nút"]),
    ("Bước 1: Mở nắp / Bước 2: Đổ nước", ["Mở nắp", "Đổ nước"]),
    ("Mở nắp; đổ nước; bấm nút", ["Mở nắp", "đổ nước", "bấm nút"]),
    ("ふたを開ける；水を入れる；ボタンを押す", ["ふたを開ける", "水を入れる", "ボタンを押す"]),      # the form's Japanese examples
    ("Chỉ một bước", ["Chỉ một bước"]), ("", []),
])
def test_a_list_the_customer_wrote_is_read_item_by_item(answer, expected):
    assert brand.split_items(answer) == expected


def test_a_very_long_list_keeps_everything_the_customer_wrote():
    items = brand.split_items(" / ".join(f"việc {number}" for number in range(1, 21)), limit=5)
    assert len(items) == 5 and items[-1].startswith("việc 5; việc 6") and items[-1].endswith("việc 20")


@pytest.mark.parametrize("answer", [
    brand.NOT_REAL_YET, brand.ILLUSTRATION, brand.ILLUSTRATION + ", chỉ cần đúng màu thương hiệu",
])
def test_an_answer_that_nothing_real_has_to_match_asks_for_no_real_photo(answer):
    """Question 53 offers "no real product yet" and question 57 "an illustration is enough" as the one answer that
    excludes the others. Neither is a detail to check against the real thing, and neither makes a missing photo a fault."""
    control = pytest.importorskip("workshop.control")
    state = customer_state(giu_dung=answer)
    state["library"] = [asset for asset in state["library"] if asset["role"] != "reference"]
    assert brand.nothing_real(state["brand"]) and brand.must_match(state["brand"]) == ""
    assert "match" not in [item["kind"] for item in brand.requirements(state)]
    assert "NO_SUBJECT_PHOTO" not in codes(control.project_issues(state))
    asked = customer_state()                                  # the customer named details: the answer is a requirement
    assert brand.must_match(asked["brand"]) == "Hình dáng, kích thước, Màu sắc, chất liệu" and not brand.nothing_real(asked["brand"])


# ---------- the opening-frame prompt ----------

def test_the_frame_prompt_says_what_each_attached_photo_is_and_never_sends_the_logo_or_a_screen():
    planning = pytest.importorskip("workshop.planning")
    state = customer_state()
    shot = a_shot(picture='[R2, R5] Bàn tay mở nắp máy, nhãn "LAM NGỌC" hướng về máy quay',
                  references=["mood1", "logo1", "photo1", "screen1"])
    attached = planning.frame_references(state, shot)
    assert [asset["id"] for asset in attached] == ["mood1", "photo1"]          # in the order asked, logo and capture left out
    prompt = planning.frame_prompt(state, shot)
    assert prompt.startswith("Generate one cinematic film still, 16:9:") and "first frame of a video clip" in prompt
    assert "Image 1 is a mood reference only" in prompt and "Image 2 is a real photo sent by the customer" in prompt
    assert "never paste a photo in as it is" in prompt
    # requirement ids and quotation marks stay out: an image model draws both
    assert "[R2" not in prompt and '"' not in prompt and "Bàn tay mở nắp máy, nhãn LAM NGỌC hướng về máy quay" in prompt
    order = [prompt.index(label) for label in ("Attached images, in order:", "The shot this frame opens", "Composition and light",
                                               "Keep identical:", "Leave out:", "Rules:", "Physical realism:", "Writing:", "Film canon")]
    assert order == sorted(order)                                              # the long canon comes last
    assert "The only writing in the picture is what is printed on the object in its reference photo" in prompt
    assert "it is the product of the reference photo, unchanged" in prompt and "People appear only as hands" in prompt


def test_a_frame_without_a_real_photo_keeps_the_product_plain():
    planning = pytest.importorskip("workshop.planning")
    state = customer_state()
    for references in ([], ["mood1"]):
        prompt = planning.frame_prompt(state, a_shot(references=references))
        assert "The picture is free of writing" in prompt and "No photo of the real product is attached" in prompt
        assert ("Attached images, in order:" in prompt) == bool(references)
    bare = planning.frame_prompt(plain_state(), a_shot())
    assert "Rules:" not in bare and "Film canon" not in bare                    # no customer, no canon: nothing is made up


# ---------- the clip prompt ----------

def test_the_clip_prompt_puts_what_must_hold_before_the_canon_and_never_points_at_a_photo():
    planning = pytest.importorskip("workshop.planning")
    state = customer_state()
    state["bible"] = "Canon sentence. " * 600
    shot = a_shot(picture="[R5] Bàn tay mở nắp máy", first="hero1", last="hero1", references=["photo1"], dialogue="Mở nắp máy ra.")
    prompt = planning.motion_prompt(state, shot)
    assert prompt.startswith("One continuous shot, with natural scene audio and no subtitles.\n"
                             "First frame: Start exactly on the attached first frame")
    assert "End on the attached last frame." in prompt and "Scene: Bàn tay mở nắp máy" in prompt
    assert "Anything printed on objects in the first frame stays exactly as it is there" in prompt
    assert "The product is the one in the first frame" in prompt and "reference photo" not in prompt and "Image 1" not in prompt
    order = [prompt.index(label) for label in ("First frame:", "Motion and ending:", "Camera:", "Opening and composition:",
                                               "Exact spoken words:", "Must not appear:", "Rules:", "Physical realism:", "Writing:",
                                               "Film canon")]
    assert order == sorted(order) and len(prompt) <= planning.CLIP_PROMPT_LIMIT
    unanchored = planning.motion_prompt(state, a_shot())
    assert "First frame:" not in unanchored and "The clip is free of writing" in unanchored
    assert "No picture of the real product accompanies this clip" in unanchored


def test_a_model_that_takes_english_only_is_not_sent_the_vietnamese_notes():
    planning = pytest.importorskip("workshop.planning")
    state = customer_state(model=VEO)
    shot = a_shot(picture="[R2] Bàn tay mở nắp máy")
    state["shots"] = [shot]
    state["coverage"] = [{"id": "R2", "kind": "subject", "text": "x", "shots": ["SH-01"], "how": "Bàn tay mở nắp gỗ"}]
    veo = planning.motion_prompt(state, shot)
    assert "Scene:" not in veo and "Bàn tay" not in veo and "This shot must make visible" not in veo
    state["model"] = OMNI
    omni = planning.motion_prompt(state, shot)
    assert "Scene: Bàn tay mở nắp máy" in omni and "This shot must make visible: Bàn tay mở nắp gỗ." in omni
    state["model"] = VEO
    shot["opening"] = ""                                                       # nothing else describes the scene: the note is sent
    assert "Scene: Bàn tay mở nắp máy" in planning.motion_prompt(state, shot)


def test_a_long_shot_gives_up_the_canon_before_its_own_text():
    planning = pytest.importorskip("workshop.planning")
    state = customer_state()
    long = planning.motion_prompt(state, a_shot(action="The lid lifts. " * 420))
    assert "Film canon" not in long and "Writing:" in long
    assert planning.excerpt("One. Two. Three is longer.", 12) == "One. Two."


# ---------- the storyboard: real pictures, mood pictures, screen captures ----------

def plan_data(**shot_fields) -> dict:
    texts = {name: "x" for name in ("title", "picture", "sound", "dialogue", "continuity", "risk", "check", "avoid")}
    shot = {**texts, "opening": OPENING, "action": ACTION, "camera": "Slow push in.", "first": "", "last": "", "references": [],
            "still": "", "seconds": 4, "transition": "cut", "transitionSeconds": 0, **shot_fields}
    return {"bible": "White cylinder", "music": "No music", "posting": "", "coverage": [],
            "scenes": [{"title": "Mở", "intent": "Hướng dẫn", "shots": [dict(shot) for _ in range(7)]}]}


def test_the_storyboard_builds_a_screen_shot_from_the_real_capture_and_never_frames_a_mood_picture():
    planning = pytest.importorskip("workshop.planning")
    assert planning.plan_schema()["properties"]["scenes"]["items"]["properties"]["shots"]["items"]["properties"]["still"] == {"type": "string"}
    state = customer_state()
    planning.materialize_plan(state, plan_data(first="mood1", references=["screen1", "mood1", "photo1", "logo1"]))
    shot = state["shots"][0]
    assert shot["first"] is None and shot["references"] == ["mood1", "photo1"] and shot["still"] is None

    state = customer_state()
    planning.materialize_plan(state, plan_data(still="screen1", first="hero1", references=["photo1"], camera="Scroll down slowly."))
    shot = state["shots"][0]
    assert (shot["still"], shot["move"], shot["first"], shot["references"]) == ("screen1", "down", None, [])
    state = customer_state()
    planning.materialize_plan(state, plan_data(still="logo1"))                  # the logo is composited, never a shot
    assert state["shots"][0]["still"] is None
    assert [planning.still_move(note) for note in ("Locked off.", "Slow pull out.", "Scroll up.", "Gentle push in.", "")] == [
        "hold", "out", "up", "in", "in"]


def test_the_storyboard_model_sees_real_photos_first_and_never_the_logo():
    planning = pytest.importorskip("workshop.planning")
    state = customer_state()
    assert [asset["id"] for asset in planning.planning_images(state)] == ["photo1", "screen1", "hero1", "mood1"]
    assert len(planning.planning_images(state, limit=2)) == 2


# ---------- prompt control: one rule at a time ----------

def test_a_product_shot_is_not_sent_as_text_alone_when_real_photos_exist():
    control = pytest.importorskip("workshop.control")
    state = customer_state()
    covers(state, "subject", "SH-01")
    bare = a_shot()
    assert codes(control.shot_issues(state, bare, "take"), "block") == ["NO_FIRST_FRAME"]
    assert codes(control.shot_issues(state, bare, "draft"), "block") == ["NO_FIRST_FRAME"]
    assert codes(control.shot_issues(state, bare, "frame"), "block") == ["FRAME_WITHOUT_PHOTO"]
    with_photo = a_shot(references=["photo1"])
    assert "Tạo khung đầu" in control.shot_issues(state, with_photo, "take")[0]["fix"]
    assert codes(control.shot_issues(state, with_photo, "draft"), "block") == []   # the draft makes the frame first
    assert codes(control.shot_issues(state, with_photo, "frame"), "block") == []
    assert codes(control.shot_issues(state, a_shot(first="hero1"), "take")) == []
    assert codes(control.shot_issues(state, a_shot(number=2), "take")) == []       # a shot the product is not in

    state["library"] = [asset for asset in state["library"] if asset["role"] != "reference"]
    assert codes(control.shot_issues(state, bare, "take")) == ["UNANCHORED_SUBJECT"]    # nothing to anchor to: a warning
    assert "NO_SUBJECT_PHOTO" in codes(control.project_issues(state), "warn")


@pytest.mark.parametrize("picture, code", [
    ("Cuối góc hiện số 0909 123 456", "PHONE_IN_PROMPT"), ("Hotline +84 28 1234 5678 ở góc dưới", "PHONE_IN_PROMPT"),
    ("Địa chỉ lamngoc.example.vn trên bảng", "LINK_IN_PROMPT"), ("Gửi về cskh@lamngoc.example", "MAIL_IN_PROMPT"),
    ("Thẻ giá 129.000đ cạnh máy", "PRICE_IN_PROMPT"), ("Bảng giá: 99k", "PRICE_IN_PROMPT"),
    ("Tổng đài 1900 1234 trên bảng", "PHONE_IN_PROMPT"),
])
def test_contact_details_and_prices_never_reach_a_model(picture, code):
    control = pytest.importorskip("workshop.control")
    assert codes(control.shot_issues(customer_state(), a_shot(picture=picture), "take"), "block") == [code]
    assert codes(control.shot_issues(plain_state(), a_shot(picture=picture), "take"), "warn") == [code]


def test_second_marks_sizes_and_resolutions_are_not_mistaken_for_numbers_to_draw():
    control = pytest.importorskip("workshop.control")
    shot = a_shot(picture="Máy cao 18 cm, quay 4K, 24 khung hình, tỉ lệ 16:9, năm 2026",
                  action="0-1 s the lid lifts. 1-3 s it rests. 3-4 s hold; 100 ml of water, 30 dB.")
    assert codes(control.shot_issues(customer_state(), shot, "take")) == []


@pytest.mark.parametrize("field, text, code", [
    ("opening", 'The lid carries the words "LAM NGOC" in gold.', "QUOTED_WORDS"),
    ("opening", "A sign reads LAM NGOC above the table.", "ASKS_FOR_LETTERING"),
    ("picture", "Dòng chữ khuyến mãi chạy ngang phía dưới", "ASKS_FOR_LETTERING"),
    ("action", "The brand logo fades in at the end.", "ASKS_FOR_LETTERING"),
    ("opening", "The phone screen shows the timer app, a hand taps start.", "INTERFACE_IN_SHOT"),
    ("picture", "Màn hình hiển thị giao diện hẹn giờ", "INTERFACE_IN_SHOT"),
])
def test_requests_for_lettering_and_interfaces_are_flagged(field, text, code):
    control = pytest.importorskip("workshop.control")
    assert code in codes(control.shot_issues(customer_state(), a_shot(**{field: text}), "take"), "warn")


@pytest.mark.parametrize("field, text", [
    ("opening", "Plain matte surfaces, no text, logo or watermark anywhere in frame."),
    ("picture", "Bề mặt trơn, không có chữ, không logo"),
    ("opening", "A phone lies face down on the table; its screen stays off."),
    ("continuity", "The laptop is closed and the display is turned away from the camera."),
    ("action", "The hand never touches the label; the caption area stays empty without text."),
])
def test_ruling_something_out_is_not_asking_for_it(field, text):
    control = pytest.importorskip("workshop.control")
    assert codes(control.shot_issues(customer_state(), a_shot(**{field: text}), "take")) == []


def test_fragile_objects_want_an_approved_first_frame():
    control = pytest.importorskip("workshop.control")
    state = customer_state()
    shot = a_shot(action="0-2 s a hand pushes the USB plug into the port at the back. 2-4 s the light comes on; hold.")
    assert codes(control.shot_issues(state, shot, "take")) == ["FRAGILE_OBJECT"]
    assert codes(control.shot_issues(state, {**shot, "first": "hero1"}, "take")) == []


@pytest.mark.parametrize("people, action, code", [
    ("Không có người, chỉ có sản phẩm hoặc cảnh", "0-4 s a woman lifts the lid and smiles; end on the open tank, lid beside it.", "PEOPLE_NOT_ALLOWED"),
    ("Không có người, chỉ có sản phẩm hoặc cảnh", "0-4 s a hand enters from the right and lifts the lid; end on the open tank.", "PEOPLE_NOT_ALLOWED"),
    (HANDS, "0-4 s she lifts the lid and smiles at the camera; end on her face in soft focus.", "FACE_NOT_ALLOWED"),
    ("Người thật của đơn vị (quay hoặc dùng hình thật)", "0-4 s a technician lifts the lid, a customer watches; end on both.", "REAL_PEOPLE_ONLY"),
])
def test_a_shot_that_goes_against_the_customers_answer_on_people_is_stopped(people, action, code):
    control = pytest.importorskip("workshop.control")
    state = customer_state(nguoi=people)
    assert codes(control.shot_issues(state, a_shot(action=action), "take"), "block") == [code]


@pytest.mark.parametrize("people, action", [
    ("Không có người, chỉ có sản phẩm hoặc cảnh", "0-4 s the lid lifts on its own in a slow handheld move, no people in frame; end on the tank."),
    ("Không có người, chỉ có sản phẩm hoặc cảnh", "0-4 s mist rises from the left-hand side of the diffuser; end on the still unit."),
    ("Không có người, chỉ có sản phẩm hoặc cảnh", "0-4 s a tube of hand cream slides in face up beside the unit; the label faces the camera."),
    (HANDS, "0-4 s a hand turns the unit until its front face and the label face the window; end with the lid face down."),
    (HANDS, "0-4 s a hand lifts the lid; the face is never in frame; end on the open tank and the hand at rest."),
    ("Người mẫu do AI tạo", "0-4 s a woman lifts the lid and smiles; end on the open tank, lid beside it."),
])
def test_shots_inside_the_customers_answer_on_people_pass(people, action):
    control = pytest.importorskip("workshop.control")
    assert codes(control.shot_issues(customer_state(nguoi=people), a_shot(action=action), "take")) == []


def test_a_photo_of_a_person_is_questioned_when_the_customer_wants_no_real_people():
    control = pytest.importorskip("workshop.control")
    state = customer_state()
    state["library"].append({"id": "face1", "name": "nhan-vien.jpg", "role": "character", "kind": "image", "path": "x.jpg"})
    assert codes(control.shot_issues(state, a_shot(references=["face1"]), "take")) == ["CHARACTER_PHOTO"]


def test_a_claim_the_customer_never_made_is_flagged_and_their_own_is_not():
    control = pytest.importorskip("workshop.control")
    assert codes(control.shot_issues(customer_state(), a_shot(picture="Máy khuếch tán tốt nhất, bảo hành trọn đời"), "take")) == ["UNBACKED_CLAIM"]
    backed = customer_state(chung_minh_chi_tiet="Bảo hành 24 tháng, đạt chứng nhận ISO 9001")
    assert codes(control.shot_issues(backed, a_shot(picture="Thẻ bảo hành cạnh máy, có chứng nhận"), "take")) == []


def test_a_thin_customer_shot_is_flagged_before_it_is_paid_for():
    control = pytest.importorskip("workshop.control")
    thin = a_shot(action="It moves.", check="", avoid="")
    found = control.shot_issues(customer_state(), thin, "take")
    assert codes(found) == ["THIN_SHOT"] and "Chuyển động, Tiêu chí duyệt, Cần tránh" in found[0]["text"]
    assert codes(control.shot_issues(plain_state(), thin, "take")) == []


def test_speech_camera_and_language_are_checked_for_the_clip_model():
    control = pytest.importorskip("workshop.control")
    long_line = "Xin chào quý khách, hôm nay chúng tôi giới thiệu máy khuếch tán tinh dầu thế hệ mới chạy rất êm"
    assert codes(control.shot_issues(customer_state(), a_shot(dialogue=long_line), "take")) == ["DIALOGUE_TOO_LONG"]
    assert codes(control.shot_issues(customer_state(), a_shot(dialogue="Mở nắp máy ra."), "take")) == []
    assert codes(control.shot_issues(customer_state(), a_shot(dialogue=long_line), "frame")) == []      # a still frame says nothing
    assert codes(control.shot_issues(customer_state(), a_shot(camera="Push in, then pan left and tilt up."), "take")) == ["CAMERA_MOVES"]
    veo = customer_state(model=VEO)
    assert codes(control.shot_issues(veo, a_shot(dialogue="Mở nắp máy ra."), "take")) == ["VEO_VIETNAMESE_SPEECH"]
    assert codes(control.shot_issues(veo, a_shot(continuity="Cùng một máy như góc trước"), "take")) == ["VEO_NOT_ENGLISH"]
    assert codes(control.shot_issues(veo, a_shot(action="The lid lifts. " * 420), "take")) == ["PROMPT_TOO_LONG"]


def test_a_shot_built_from_a_real_picture_is_outside_the_model_rules():
    control = pytest.importorskip("workshop.control")
    state = customer_state(nguoi="Không có người, chỉ có sản phẩm hoặc cảnh", ai=brand.NO_AI)
    shot = a_shot(still="screen1", picture="Màn hình hẹn giờ 0909 123 456", action="A woman taps the screen.")
    assert control.shot_issues(state, shot, "take") == []
    assert codes(control.shot_issues(state, shot, "frame"), "block") == ["STILL_SHOT"]
    assert codes(control.shot_issues(state, {**shot, "still": "gone"}, "take"), "block") == ["STILL_MISSING"]
    # a request made only of such shots is not stopped by the customer's refusal of AI: no model is asked
    assert control.selection_issues(state, [shot], "take") == []
    generated = a_shot(number=2, action="0-2 s mist rises from the open tank. 2-4 s the mist thins; end on the still unit.")
    mixed = control.selection_issues(state, [shot, generated], "take")
    assert codes(control.blocking(mixed)) == ["AI_REFUSED"] and mixed[0]["shot"] is None


def test_the_customers_answers_can_stop_the_whole_film():
    control = pytest.importorskip("workshop.control")
    assert codes(control.project_issues(customer_state())) == []
    assert codes(control.project_issues(customer_state(ai=brand.NO_AI)), "block") == ["AI_REFUSED"]
    assert codes(control.project_issues(customer_state(nguoi_duyet=None)), "warn") == ["NO_REVIEWER"]           # technical
    assert codes(control.project_issues(customer_state(nguoi_duyet=None, muc_do=brand.RISK_SAFETY)), "block") == ["NO_REVIEWER"]
    undeclared = customer_state(muc_do=None, nguoi_duyet=None, cac_buoc="Đặt nạn nhân nằm ngửa\nÉp tim 30 lần")
    assert codes(control.project_issues(undeclared)) == ["SAFETY_UNDECLARED"]
    no_capture = customer_state()
    no_capture["library"] = [asset for asset in no_capture["library"] if asset["role"] != "screen"]
    assert codes(control.project_issues(no_capture)) == ["NO_SCREEN_CAPTURE"]
    assert control.project_issues(plain_state()) == []


def test_the_customers_steps_must_all_be_there_and_in_their_order():
    control = pytest.importorskip("workshop.control")
    state = customer_state()
    state["shots"] = [a_shot(number) for number in (1, 2, 3)]
    step = lambda number, *shots: {"id": f"R{number}", "kind": "step", "text": "x", "shots": list(shots)}
    state["coverage"] = [step(5, "SH-01"), step(6, "SH-02"), step(7, "SH-03")]
    assert codes(control.project_issues(state)) == []
    state["coverage"] = [step(5, "SH-02"), step(6, "SH-01"), step(7, "SH-03")]
    assert codes(control.project_issues(state)) == ["STEP_ORDER"]
    state["coverage"] = [step(5, "SH-01"), step(6), step(7, "SH-03")]
    found = control.project_issues(state)
    assert codes(found) == ["STEP_MISSING"] and "R6" in found[0]["text"]


def test_the_report_counts_what_was_found_and_the_preview_shows_what_would_be_sent():
    control = pytest.importorskip("workshop.control")
    planning = pytest.importorskip("workshop.planning")
    state = customer_state(model=VEO)
    covers(state, "subject", "SH-01")
    state["shots"] = [a_shot(1, references=["photo1"]), a_shot(2, omitted=True, picture="Số 0909 123 456"), a_shot(3, still="screen1", move="down")]
    report = control.report(state)
    assert (report["block"], report["warn"], list(report["shots"])) == (1, 0, ["SH-01"])
    seen = control.preview(state, state["shots"][0])
    assert seen["frame"]["prompt"] == planning.frame_prompt(state, state["shots"][0]) and seen["frame"]["images"][0]["id"] == "photo1"
    assert seen["clip"]["prompt"] == planning.motion_prompt(state, state["shots"][0]) and seen["clip"]["length"] == len(seen["clip"]["prompt"])
    assert "captions" in seen["clip"]["negative"] and seen["clip"]["first"] is False and codes(seen["issues"]) == ["NO_FIRST_FRAME"]
    real = control.preview(state, state["shots"][2])
    assert real["still"] == {"id": "screen1", "name": "hen-gio.jpg", "move": "down"} and real["clip"] is None and real["frame"] is None


# ---------- the customer's pictures arrive with their roles ----------

def package() -> bytes:
    root = "01_TIEP_NHAN_VA_FOLDER_THONG_TIN/"

    def picture(size: tuple[int, int], colour: tuple[int, int, int]) -> bytes:
        out = io.BytesIO()
        Image.new("RGB", size, colour).save(out, "JPEG")
        return out.getvalue()

    files = {"INPUT/FILE_GOC_CUA_KHACH/01_may.jpg": picture((300, 400), (220, 220, 215)),
             "INPUT/FILE_GOC_CUA_KHACH/02_THAMKHAO_phong_cach.jpg": picture((400, 300), (180, 150, 90)),
             "INPUT/FILE_GOC_CUA_KHACH/03_MANHINH_hen_gio.jpg": picture((1170, 5000), (30, 60, 200)),
             "OUTPUT/FOLDER_THONG_TIN/manifest.json": json.dumps({"status": "APPROVED"}).encode(),
             "OUTPUT/FOLDER_THONG_TIN/03_BRIEF_CHUAN_HOA.md": "# Brief".encode()}
    snapshot = {**SNAPSHOT, "anh": [{"tep": "01_may.jpg"}, {"tep": "02_THAMKHAO_phong_cach.jpg", "vai_tro": "tham-khao"},
                                    {"tep": "03_MANHINH_hen_gio.jpg", "vai_tro": "man-hinh"}]}
    files["SNAPSHOT/snapshot.json"] = json.dumps(snapshot, ensure_ascii=False).encode()
    listing = {"project_id": "HS-ANH", "package_version": 1, "historical": False,
               "content_hash": hashlib.sha256(files["SNAPSHOT/snapshot.json"]).hexdigest(),
               "files": [{"path": path, "sha256": hashlib.sha256(data).hexdigest()} for path, data in files.items()]}
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as archive:
        archive.writestr(root + "MANIFEST.json", json.dumps(listing))
        for path, data in files.items():
            archive.writestr(root + path, data)
    return out.getvalue()


def test_each_customer_picture_keeps_the_role_the_customer_gave_it(tmp_path, monkeypatch):
    pytest.importorskip("fastapi")
    intake = pytest.importorskip("workshop.intake")
    project = pytest.importorskip("workshop.project")
    checkpoint = pytest.importorskip("lib.checkpoint")
    monkeypatch.setattr(project, "PROJECTS_DIR", tmp_path / "projects")
    monkeypatch.setattr(checkpoint, "PROJECTS_DIR", tmp_path / "projects")

    result = intake._create(intake._read_package(package()))

    directory, state = project.load(result["project"])
    assert {asset["name"]: asset["role"] for asset in state["library"]} == {
        "01_may.jpg": "reference", "02_THAMKHAO_phong_cach.jpg": "style", "03_MANHINH_hen_gio.jpg": "screen"}
    capture = next(asset for asset in state["library"] if asset["role"] == "screen")
    with Image.open(directory / capture["path"]) as stored:
        assert stored.size == (1170, 5000)                                    # a long page keeps its length, to be scrolled
    assert state["brand"]["steps"].startswith("Mở nắp máy / Đổ nước") and "- Ảnh thật khách gửi: 1 ảnh (01_may.jpg)" in state["brief"]
    public = project.public_state(state)
    assert public["control"]["block"] == 0 and codes(public["control"]["project"]) == []


# ---------- a shot built from a real picture ----------

@needs_ffmpeg
def test_a_real_picture_becomes_a_take_without_any_model(tmp_path, monkeypatch):
    media = pytest.importorskip("workshop.media")
    project = pytest.importorskip("workshop.project")
    jobs = pytest.importorskip("workshop.jobs")
    checkpoint = pytest.importorskip("lib.checkpoint")
    monkeypatch.setattr(project, "PROJECTS_DIR", tmp_path / "projects")
    monkeypatch.setattr(checkpoint, "PROJECTS_DIR", tmp_path / "projects")
    directory, state = project.new_project("Phim thử", "brief", "16:9", 12, OMNI, "ai", project_id="bp-still-v1")

    def frame_of(take: dict, number: int) -> Image.Image:
        still = tmp_path / f"{take['id']}-{number}.png"
        media.ffmpeg("-i", str(directory / take["path"]), "-vf", f"select=eq(n\\,{number})", "-frames:v", "1", str(still))
        with Image.open(still) as image:
            return image.convert("RGB")

    capture = tmp_path / "capture.png"
    Image.new("RGB", (800, 450), (200, 30, 30)).save(capture)
    take = media.still_take(directory, capture, "16:9", 2, "in")
    assert (take["width"], take["height"], take["source"]) == (1280, 720, "still") and abs(take["seconds"] - 2) < 0.05
    red, green, blue = frame_of(take, 0).getpixel((640, 360))
    assert red > 170 and green < 70 and blue < 70                              # the picture itself, untouched
    edge = frame_of(take, 0).getpixel((6, 360))
    assert edge[0] < 150                                                       # set inside a darkened border, not cropped

    page = tmp_path / "page.png"
    tall = Image.new("RGB", (600, 3000), (30, 60, 200))
    tall.paste((40, 170, 70), (0, 1500, 600, 3000))
    tall.save(page)
    scrolled = media.still_take(directory, page, "16:9", 3, "down")
    first, last = frame_of(scrolled, 0).getpixel((640, 400)), frame_of(scrolled, 71).getpixel((640, 400))
    assert first[2] > 150 and first[1] < 110 and last[1] > 130 and last[2] < 110   # from the top of the page to its end

    asset = {"id": "screen9", "name": "page.png", "role": "screen", "kind": "image", "path": "assets/images/screen9.png"}
    shutil.copy(page, directory / asset["path"])
    state["library"].append(asset)
    shot = project.default_shot("SH-01", "SC-01", "Màn hình", 3)
    shot.update(still="screen9", move="hold")
    state["shots"].append(shot)
    project.save(directory, state)

    class NoCloud:
        def __init__(self, settings):
            raise AssertionError("a shot built from a real picture must not reach Vertex AI")

    monkeypatch.setattr(jobs.vertex, "VertexClient", NoCloud)
    message = jobs.cloud_work(directory, state, [shot], "take", {})("job", lambda index, text: None)
    _, saved = project.load("bp-still-v1")
    made = saved["shots"][0]["takes"]
    assert "ảnh thật" in message and len(made) == 1 and made[0]["still"] == "screen9" and saved["vertexRuns"] == []


# ---------- the gate in the workshop's own API ----------

@pytest.fixture
def api(tmp_path, monkeypatch):
    project = pytest.importorskip("workshop.project")
    checkpoint = pytest.importorskip("lib.checkpoint")
    testclient = pytest.importorskip("starlette.testclient")
    application = pytest.importorskip("workshop.application")
    monkeypatch.setattr(project, "PROJECTS_DIR", tmp_path / "projects")
    monkeypatch.setattr(checkpoint, "PROJECTS_DIR", tmp_path / "projects")
    monkeypatch.setenv("XDP_HOME", str(tmp_path / "home"))
    monkeypatch.delenv("XDP_PASSWORD", raising=False)
    monkeypatch.delenv("XDP_INTAKE_TOKEN", raising=False)
    client = testclient.TestClient(application.create_app(), base_url="http://127.0.0.1:8767")
    client.headers.update({"X-Workshop": "1"})
    pid = client.post("/workshop/api/projects", json={"title": "Máy khuếch tán", "duration": 30}).json()["id"]
    directory, state = project.load(pid)
    template = customer_state()
    state.update(brand=template["brand"], branding=template["branding"], library=template["library"], bible=template["bible"],
                 approved=True, scenes=[{"id": "SC-01", "title": "Cảnh 1", "intent": ""}],
                 shots=[a_shot(1, references=["photo1"]), a_shot(2), a_shot(3, still="screen1")],
                 coverage=[{"id": "R2", "kind": "subject", "text": "x", "shots": ["SH-01"]}])
    project.save(directory, state)
    return client, project, pid


def shot_fields(**changes) -> dict:
    return {"title": "Góc 1", "seconds": 4, "picture": "Máy trên bàn", "opening": OPENING, "action": ACTION, **changes}


def test_the_editor_cannot_hand_a_screen_capture_or_a_mood_picture_to_a_model(api):
    client, project, pid = api
    base = f"/workshop/api/projects/{pid}/shots/SH-02"
    refused = client.put(base, json=shot_fields(references=["screen1"]))
    assert refused.status_code == 400 and "Dựng từ ảnh thật" in refused.json()["detail"]
    assert client.put(base, json=shot_fields(first="mood1")).status_code == 400
    assert client.put(base, json=shot_fields(still="logo1")).status_code == 400
    assert client.put(base, json=shot_fields(still="mood1")).status_code == 400
    assert client.put(base, json=shot_fields(move="sideways")).status_code == 422
    assert client.put(base, json=shot_fields(references=["mood1", "photo1"])).status_code == 200      # a mood picture may guide a frame
    saved = client.put(base, json=shot_fields(still="screen1", move="down", first="hero1", references=["photo1"])).json()
    shot = saved["shots"][1]
    assert (shot["still"], shot["move"], shot["first"], shot["references"]) == ("screen1", "down", None, [])


def test_the_quote_shows_what_control_found_and_generate_stops_until_the_editor_answers_for_it(api, monkeypatch):
    client, project, pid = api
    jobs = pytest.importorskip("workshop.jobs")
    vertex = pytest.importorskip("workshop.vertex")
    media = pytest.importorskip("workshop.media")
    vertex.configure("du-an-thu", "")
    monkeypatch.setattr(media, "require_media", lambda: None)
    started = []
    monkeypatch.setattr(jobs, "begin", lambda directory, state, kind, total, detail, work: started.append(kind) or "job-1")
    base = f"/workshop/api/projects/{pid}"

    public = client.get(base).json()
    assert public["control"]["block"] == 1 and codes(public["control"]["shots"]["SH-01"]) == ["NO_FIRST_FRAME"]
    quote = client.post(f"{base}/quote", json={"kind": "take", "shot": "SH-01"}).json()
    assert quote["blocked"] is True and quote["sends"] == 1 and [(entry["shot"], entry["code"]) for entry in quote["issues"]] == [("SH-01", "NO_FIRST_FRAME")]
    send = {"kind": "take", "shot": "SH-01", "revision": quote["revision"], "confirm": True, "cloud_project": quote["project"]}
    refused = client.post(f"{base}/generate", json=send)
    assert refused.status_code == 409 and "Kiểm soát prompt chặn" in refused.json()["detail"] and not started
    assert client.post(f"{base}/generate", json={**send, "override": True, "reason": "thử"}).status_code == 400      # a reason, not a word
    allowed = client.post(f"{base}/generate", json={**send, "override": True, "reason": "Khách đã duyệt dựng thử góc này"})
    assert allowed.status_code == 202 and started == ["take"]

    # jobs.begin is replaced above, so the override is checked on what the endpoint handed it to save
    clean = client.post(f"{base}/quote", json={"kind": "take", "shot": "SH-02"}).json()
    assert clean["blocked"] is False and clean["issues"] == []
    real = client.post(f"{base}/quote", json={"kind": "take", "shot": "SH-03"}).json()
    assert (real["sends"], real["baseUsd"], real["project"], real["items"][0]["still"]) == (0, 0, "", True)
    assert client.post(f"{base}/quote", json={"kind": "frame", "shot": "SH-03"}).status_code == 400
    frame = client.post(f"{base}/quote", json={"kind": "frame", "shot": "SH-01"}).json()
    assert frame["blocked"] is False                                           # the frame is how the block is lifted


def test_an_override_is_written_to_the_project_and_the_prompt_can_be_read_before_sending(api, monkeypatch):
    client, project, pid = api
    application = pytest.importorskip("workshop.application")
    control = pytest.importorskip("workshop.control")
    directory, state = project.load(pid)
    issues = control.selection_issues(state, [state["shots"][0]], "take")
    application.note_override(state, issues, "take", "  Khách đã duyệt dựng thử  ")
    project.save(directory, state)
    logged = client.get(f"/workshop/api/projects/{pid}").json()["control"]["overrides"]
    assert [(entry["kind"], entry["shots"], entry["codes"], entry["reason"]) for entry in logged] == [
        ("take", ["SH-01"], ["NO_FIRST_FRAME"], "Khách đã duyệt dựng thử")]

    seen = client.get(f"/workshop/api/projects/{pid}/shots/SH-01/prompt").json()
    assert seen["frame"]["prompt"].startswith("Generate one cinematic film still") and seen["frame"]["images"][0]["name"] == "may.jpg"
    assert seen["clip"]["prompt"].startswith("One continuous shot") and seen["clip"]["negative"] == ""      # Omni takes no such list
    assert codes(seen["issues"]) == ["NO_FIRST_FRAME"]
    assert client.get(f"/workshop/api/projects/{pid}/shots/SH-03/prompt").json()["still"]["id"] == "screen1"
    assert client.get(f"/workshop/api/projects/{pid}/shots/SH-99/prompt").status_code == 404
