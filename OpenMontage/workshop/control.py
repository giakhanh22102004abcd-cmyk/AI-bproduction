"""Prompt control ("kiểm soát prompt"): what must hold before a shot is sent to a paid model.

The take review (workshop.quality) looks at a clip after it has been paid for. This module looks at the request
before it is sent: the customer's own answers (who may appear, real screens, consent to AI, the expert reviewer),
the photos in the library, and the text of the shot. Every check is a plain rule on the project state, so the same
state always gives the same answer and each rule is tested on its own.

- "block": the request is not sent unless the editor overrides it knowingly; the override is written to the project.
- "warn": shown next to the shot and in the quote; the request can go.

The text checks are keyword rules, not understanding. They catch the wording that has produced bad pictures
(a phone number in the picture note, "the label reads …", a face under a no-faces answer) and miss what is worded
another way: the editor still reads the prompt, which the workshop shows in full before sending.

The module has no FastAPI imports.
"""

from __future__ import annotations

import re

from workshop import brand, planning, vertex

BLOCK, WARN = "block", "warn"
# Fields that describe what is in the picture. avoid lists what must stay out, so it is never scanned for requests.
PICTURE_FIELDS = ("picture", "opening", "action", "camera", "continuity")
ENGLISH_FIELDS = ("opening", "action", "camera", "sound", "continuity", "avoid")
FIELD_NAMES = {"picture": "Ý đồ khung hình", "opening": "Bố cục, ánh sáng", "action": "Chuyển động", "camera": "Máy quay",
               "sound": "Âm thanh", "continuity": "Nhất quán", "avoid": "Cần tránh", "dialogue": "Lời thoại",
               "check": "Tiêu chí duyệt", "risk": "Rủi ro"}
SUBJECT_KINDS = {"subject", "strength", "match"}      # coverage kinds that put the customer's product in the shot
SYLLABLES_PER_SECOND = 3.5      # the workshop's own working number for clear Vietnamese speech, not a published limit

SENTENCE = re.compile(r"[.;:!?\n]+")
BEFORE = re.compile(r"\b(?:no|not|without|never|none|free of|avoid|avoids|omit|exclude|excluding|nor|"
                    r"không|chưa|tránh|đừng|chẳng)\b", re.I)
AFTER = re.compile(r"\b(?:(?:is|are|stays?|remains?|kept|keeps?|left)\s+(?:switched\s+|turned\s+)?(?:off|dark|blank|hidden|away|unseen|"
                   r"empty|clear|clean|plain|bare|unmarked|unbranded|out of (?:frame|view|shot))|(?:is|are|stays?|remains?)\s+(?:never|not)\s+(?:in (?:frame|view|shot)|visible|shown|seen)|"
                   r"never (?:enters?|appears?|shows?)|tắt|quay đi|úp xuống|ngoài khung)\b", re.I)
# A mobile or landline number with or without the country code, and the 1800 and 1900 hotlines.
PHONE = re.compile(r"(?<![\d.,])(?:(?:\+?84|0)[ .-]?\d(?:[ .-]?\d){7,9}|1[89]00[ .]?\d{4}(?:[ .]?\d{2})?)(?![\d.,])")
LINK = re.compile(r"https?://|\bwww\.|\b[\w-]+\.(?:com|vn|net|org|io|shop|store|edu|gov|app)\b(?!\w)", re.I)
MAIL = re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b")
PRICE = re.compile(r"\d[\d.,]*\s?(?:₫|đ\b|vnđ|vnd\b|usd\b|đồng\b(?! hồ| phục| nghiệp| đội))|[$€]\s?\d|\b\d{2,3}\s?k\b(?!\w)|\b(?:giá|price)\s*[:=]\s*\d", re.I)
QUOTED = re.compile(r"[\"“”„«»]\s*[^\"“”„«»]{2,80}[\"“”„«»]")
LETTERING = re.compile(
    r"\b(?:text|caption|captions|subtitle|subtitles|title card|lettering|typography|headline|slogan|tagline|logo|watermark|"
    r"signage|sign (?:reads|says|shows)|label (?:reads|says|shows)|(?:reads|says|spells|written|printed|displays the words)\b|"
    r"dòng chữ|hiện chữ|có chữ|chữ ghi|ghi chữ|biển hiệu ghi|nhãn ghi|phụ đề|khẩu hiệu)", re.I)
INTERFACE = re.compile(
    r"\b(?:app|application|interface|ui|dashboard|website|web page|webpage|browser|home screen|chat (?:window|screen)|"
    r"notification|pop-up|popup|screen (?:shows|showing|displays|displaying|lights up with)|display (?:shows|showing)|"
    r"on(?: the| its)? screen|giao diện|ứng dụng|trang web|màn hình (?:hiện|hiển thị|chiếu))\b", re.I)
FRAGILE = re.compile(r"\b(?:keyboard|cable|cables|plug|plugs|port|ports|charger|connector|socket|usb|hdmi|"
                     r"bàn phím|dây cáp|dây sạc|cổng (?:sạc|cắm|usb)|ổ cắm|phích cắm)\b", re.I)
# Words that look like a person and are not one: a way of holding the camera, a side, a product, a direction.
NOT_HANDS = re.compile(
    r"\b(?:hand-?held|(?:left|right)-hand|second-?hand|on the other hand|beforehand|"
    r"(?:hand|face|eye|baby|kids?|men'?s|women'?s|children'?s)[- ](?:cream|soap|wash|mask|masks|sanitizer|sanitiser|lotion|towel|"
    r"towels|oil|powder|serum|scrub|care|gel|balm|shampoo|toothpaste|bag|bags|tool|tools|mixer|blender|drill|brake|truck|"
    r"shadow|liner|drops)|(?:robot|robotic|tone|lamp|swing|crane|mixer)[- ]arms?|arms? of the (?:sofa|chair|lamp|robot|crane|machine))\b",
    re.I)
FACING = re.compile(
    r"\bfaces?[- ](?:down|up|forward|forwards|away|out|outward|outwards|left|right|toward|towards|into|onto)\b|"
    r"\b(?:label|logo|front|side|back|screen|display|product|bottle|jar|box|pack|package|unit|device|panel|button|lid|cap|"
    r"nozzle|it|which|that)\s+(?:must |should |always |still |now )?faces? (?:the )?(?:camera|lens|viewer|window|light)\b|"
    r"\b(?:watch|clock|dial|front|top|side|rear|back)[- ]faces?\b|\bfaces? of (?:the|a|an|its)\b", re.I)
NOT_PEOPLE = re.compile(NOT_HANDS.pattern + "|" + FACING.pattern, re.I)
PEOPLE = re.compile(
    r"\b(?:person|people|man|woman|men|women|girl|boy|child|children|kid|kids|baby|teenager|adult|hands?|fingers?|arms?|face|faces|"
    r"worker|workers|staff|employee|employees|customer|customers|chef|doctor|nurse|teacher|student|students|barista|presenter|"
    r"host|actor|actress|crowd|audience|she|he|her|his|"
    r"bàn tay|khuôn mặt|gương mặt|cô gái|chàng trai|người mẫu|nhân viên|nhân vật|em bé|phụ nữ|đàn ông|bác sĩ|giáo viên|"
    r"học sinh|kỹ thuật viên)\b", re.I)
FACES = re.compile(r"\b(?:face|faces|smile|smiles|smiling|eye contact|portrait|(?:looks?|looking|speaks?|speaking|talks?|talking) "
                   r"(?:straight |directly )?(?:at|into|to) (?:the )?camera|khuôn mặt|gương mặt|nhìn (?:thẳng )?vào (?:ống kính|máy quay))\b", re.I)
MOVE_FAMILIES = {
    "dolly": r"\b(?:push(?:es)?[- ]?in|pull(?:s)?[- ]?(?:out|back)|doll(?:y|ies)|truck(?:s|ing)?|track(?:s|ing)?)\b",
    "pan": r"\bpan(?:s|ning)?\b", "tilt": r"\btilt(?:s|ing)?\b", "zoom": r"\bzoom(?:s|ing)?\b",
    "orbit": r"\b(?:orbit(?:s|ing)?|arc(?:s|ing)?)\b", "crane": r"\b(?:crane|jib|boom)(?:s|ing)?\b", "whip": r"\bwhip\b",
}
CLAIMS = re.compile(
    r"số 1\b|số một\b|\bno\.? ?1\b|#1\b|\bnumber one\b|tốt nhất|\bbest\b|hàng đầu|\bleading\b|100 ?%|chứng nhận|\bcertified\b|"
    r"\bcertificate\b|\biso ?\d+|\bfda\b|\bgmp\b|\bhaccp\b|\borganic\b|hữu cơ|giải thưởng|\bawards?\b|bảo hành|\bwarranty\b|"
    r"\bguarantee[sd]?\b|khuyên dùng|\brecommended by\b|chữa (?:khỏi|dứt|bệnh)|trị (?:khỏi|dứt|bệnh)|\bcures?\b|\bheals?\b|"
    r"giảm \d+ ?%|khuyến mãi|\bdiscount\b", re.I)
SAFETY = re.compile(r"sơ cứu|cấp cứu|\bcpr\b|hồi sức|ép tim|hô hấp nhân tạo|\bthuốc\b|liều (?:dùng|lượng)|\btiêm\b|phẫu thuật|điện giật|"
                    r"hóa chất|chữa cháy|\bfirst aid\b|\bresuscitation\b|\bmedicine\b|\bdosage\b|\binjection\b|\bsurgery\b|"
                    r"\belectric shock\b|\bhazardous\b", re.I)
VIETNAMESE = re.compile(r"[àáảãạăằắẳẵặâầấẩẫậèéẻẽẹêềếểễệìíỉĩịòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵđ]", re.I)
FACT_FIELDS = ("proof", "proofDetail", "strengths", "highlights", "mustShow", "keepWording", "topics", "message", "description",
               "product", "slogan", "callToAction", "steps", "standard")


def issue(code: str, level: str, text: str, fix: str = "") -> dict:
    return {"code": code, "level": level, "text": text, "fix": fix}


def asked(pattern: re.Pattern, *texts, strip: re.Pattern | None = None) -> str:
    """The words in the texts that ask for what the pattern names, or "". A sentence that rules the thing out
    ("no logo", "the screen stays off") does not ask for it: a negation in the 60 characters before the match, or a
    switched-off or out-of-frame state in the 50 after it, clears that match."""
    for text in texts:
        for sentence in SENTENCE.split(str(text or "")):
            if strip is not None:
                sentence = strip.sub(" ", sentence)
            for match in pattern.finditer(sentence):
                if BEFORE.search(sentence[max(0, match.start() - 60):match.start()]):
                    continue
                if AFTER.search(sentence[match.end():match.end() + 50]):
                    continue
                return match.group(0).strip()
    return ""


def texts(shot: dict, fields=PICTURE_FIELDS) -> list[str]:
    return [str(shot.get(field) or "") for field in fields]


def shows_subject(state: dict, shot: dict) -> bool:
    """The customer's product is in this shot: a real photo of it is among the shot's references, or the storyboard
    reported the shot against the subject, a strength or a detail that must match."""
    photos = {asset["id"] for asset in brand.subject_photos(state)}
    if photos & set(shot.get("references") or []):
        return True
    return any(shot.get("id") in item.get("shots", []) and item.get("kind") in SUBJECT_KINDS
               for item in state.get("coverage") or [])


def syllables(line) -> int:
    return len(re.findall(r"[^\W\d_]+|\d+", str(line or "")))


def project_issues(state: dict) -> list[dict]:
    """What stands in the way of the whole film, from the customer's answers and the library."""
    profile = state.get("brand") or {}
    if not profile:
        return []
    found = []
    library = state.get("library") or []
    if profile.get("aiConsent") == brand.NO_AI:
        found.append(issue("AI_REFUSED", BLOCK, "Khách không đồng ý dùng AI để tạo hình ảnh, giọng nói (câu trả lời trên phiếu).",
                           "Dùng cảnh quay và ảnh thật của khách: nhập footage, hoặc dựng góc từ ảnh thật. Muốn dùng AI phải có "
                           "đồng ý bằng văn bản của khách."))
    if brand.needs_expert(profile) and not profile.get("reviewer"):
        safety = profile.get("riskLevel") == brand.RISK_SAFETY
        found.append(issue("NO_REVIEWER", BLOCK if safety else WARN,
                           ("Nội dung liên quan sức khỏe hoặc an toàn của con người" if safety else "Nội dung kỹ thuật cần đúng thao tác")
                           + " nhưng hồ sơ chưa có tên người duyệt chuyên môn.",
                           "Hỏi khách họ tên, chức danh người duyệt và ghi vào hồ sơ. Một thao tác sai trên hình có thể bị làm theo."))
    if not brand.needs_expert(profile) and (found_word := SAFETY.search(" ".join(str(profile.get(field) or "") for field in
                                                                                 ("product", "topics", "trainingTopic", "description", "steps")))):
        found.append(issue("SAFETY_UNDECLARED", WARN,
                           f"Nội dung nhắc tới “{found_word.group(0)}” nhưng hồ sơ không ghi mức độ rủi ro và người duyệt chuyên môn.",
                           "Hỏi lại khách: nội dung có liên quan sức khỏe hoặc an toàn không, ai duyệt chuyên môn."))
    if not brand.subject_photos(state) and not brand.nothing_real(profile):
        found.append(issue("NO_SUBJECT_PHOTO", WARN,
                           "Thư viện chưa có ảnh thật nào của sản phẩm: mọi cảnh có sản phẩm là hình AI tự nghĩ ra.",
                           "Xin khách ảnh thật (mặt trước, mặt sau, cận chi tiết, lúc đang dùng) và nhập với loại Ảnh thật của sản phẩm, địa điểm."))
    if profile.get("screens") not in (None, "", brand.NO_SCREENS) and not any(asset.get("role") == brand.SCREEN for asset in library):
        found.append(issue("NO_SCREEN_CAPTURE", WARN,
                           "Khách muốn phim có màn hình (ứng dụng, phần mềm, trang web) nhưng thư viện chưa có ảnh chụp màn hình thật.",
                           "Xin khách ảnh chụp màn hình và nhập với loại Ảnh chụp màn hình thật. AI không vẽ đúng được giao diện."))
    # Steps the customer listed are the script: each must be in a shot, and in the customer's order.
    steps = [item for item in state.get("coverage") or [] if item.get("kind") == "step"]
    order = {shot["id"]: index for index, shot in enumerate(shot for shot in state.get("shots") or [] if not shot.get("omitted"))}
    if steps and order:
        missing = [item["id"] for item in steps if not any(shot in order for shot in item.get("shots", []))]
        if missing:
            found.append(issue("STEP_MISSING", WARN, f"Bước của khách chưa có trong góc quay nào: {', '.join(missing)}.",
                               "Thêm góc cho từng bước, hoặc lập lại storyboard. Phim hướng dẫn không được thiếu bước."))
        firsts = [min(order[shot] for shot in item["shots"] if shot in order) for item in steps
                  if any(shot in order for shot in item.get("shots", []))]
        if firsts != sorted(firsts):
            found.append(issue("STEP_ORDER", WARN, "Các bước trong storyboard không theo đúng thứ tự khách ghi.",
                               "Xếp lại các góc theo thứ tự bước của khách (nút Lên, Xuống ở từng góc)."))
    return found


def shot_issues(state: dict, shot: dict, kind: str = "take") -> list[dict]:
    """What is wrong with sending this shot, for kind "take" (a clip), "frame" (an opening frame) or "draft"
    (the automatic draft, which makes a missing opening frame first)."""
    profile = state.get("brand") or {}
    customer = bool(profile)
    library = {asset["id"]: asset for asset in state.get("library") or [] if asset.get("kind") == "image"}
    found = []
    if shot.get("still"):       # built from a real picture by the workshop: nothing is sent to a model
        if shot["still"] not in library:
            found.append(issue("STILL_MISSING", BLOCK, "Ảnh thật dùng để dựng góc này không còn trong thư viện.",
                               "Mở góc quay và chọn lại ảnh ở mục Dựng từ ảnh thật."))
        elif kind == "frame":
            found.append(issue("STILL_SHOT", BLOCK, "Góc này dựng từ ảnh thật nên không cần khung đầu.", ""))
        return found

    clip = kind in ("take", "draft")
    subject = customer and shows_subject(state, shot)
    photos = {asset["id"] for asset in brand.subject_photos(state)}
    attached = photos & set(shot.get("references") or [])
    first = shot.get("first")
    # A clip is sent either from its first frame or, on Veo 3.1 with the shot's option on, with the customer's real
    # photos as reference images in place of any frame (planning.clip_references). Both anchor it to the real product.
    sent = planning.clip_references(state, shot) if clip else []
    opens = bool(first) and not sent          # the clip really starts from an approved first frame
    anchored = opens or bool(sent)

    # 1. The real product. Without a frame built from the customer's photos, or those photos as reference images, a
    #    clip model gets text alone and draws some other product.
    if subject and photos:
        if clip and not anchored and not (kind == "draft" and attached):
            found.append(issue("NO_FIRST_FRAME", BLOCK,
                               "Góc có sản phẩm của khách nhưng chưa có ảnh đầu: model video chỉ nhận chữ nên sẽ vẽ một sản phẩm khác."
                               if kind == "take" else
                               "Góc có sản phẩm của khách nhưng chưa gắn ảnh thật nào: bản nháp sẽ tạo clip chỉ từ chữ.",
                               ("Bấm Tạo khung đầu (dựng từ ảnh thật của khách), xem ảnh đầu đạt rồi mới tạo clip."
                                if attached else
                                "Bấm Sửa góc, đánh dấu ảnh thật của sản phẩm ở mục Ảnh kèm khi tạo khung đầu, rồi tạo khung đầu.")
                               + (" Với Veo 3.1 và góc dài 8 giây, cũng có thể bật Gửi ảnh thật làm ảnh tham chiếu ở Sửa góc."
                                  if state.get("model") in vertex.REFERENCE_MODELS and not shot.get("veoReferences") else "")))
        if kind == "frame" and not attached:
            found.append(issue("FRAME_WITHOUT_PHOTO", BLOCK,
                               "Khung đầu của góc có sản phẩm nhưng không kèm ảnh thật nào: ảnh đầu sẽ là sản phẩm do AI nghĩ ra.",
                               "Bấm Sửa góc và đánh dấu ảnh thật của sản phẩm ở mục Ảnh kèm khi tạo khung đầu."))
    elif subject and clip and not anchored:
        found.append(issue("UNANCHORED_SUBJECT", WARN,
                           "Góc có sản phẩm nhưng không có ảnh thật nào để bám theo: hình dáng sản phẩm là phỏng đoán.",
                           "Xin khách ảnh thật của sản phẩm trước khi tạo góc này."))
    if clip and (reason := planning.reference_fallback(state, shot)):
        found.append(issue("REFERENCE_FALLBACK", WARN,
                           f"Góc bật Gửi ảnh thật làm ảnh tham chiếu nhưng {reason}: clip sẽ tạo theo cách cũ, từ ảnh đầu.",
                           "Muốn gửi ảnh tham chiếu: chọn Veo 3.1 hoặc Veo 3.1 Fast, đặt góc dài 8 giây và đánh dấu ảnh thật "
                           "của sản phẩm. Nếu không, tắt lựa chọn này ở Sửa góc."))

    # 2. Words the model would try to draw.
    for code, pattern, name in (("PHONE_IN_PROMPT", PHONE, "số điện thoại"), ("LINK_IN_PROMPT", LINK, "địa chỉ web"),
                                ("MAIL_IN_PROMPT", MAIL, "địa chỉ email"), ("PRICE_IN_PROMPT", PRICE, "giá tiền")):
        if hit := next((match.group(0) for text in texts(shot) if (match := pattern.search(text))), ""):
            found.append(issue(code, BLOCK if customer else WARN,
                               f"Mô tả hình có {name} “{hit.strip()[:40]}”: model sẽ vẽ nó thành chữ méo, sai số.",
                               "Xóa khỏi các ô mô tả hình và đặt ở mục Chữ ghép: Xưởng ghép đúng từng ký tự khi xuất phim."))
    if hit := next((match.group(0) for text in texts(shot) if (match := QUOTED.search(text))), ""):
        found.append(issue("QUOTED_WORDS", WARN,
                           f"Mô tả hình có chữ trong ngoặc kép {hit.strip()[:60]}: model ảnh hiểu đó là chữ cần vẽ lên hình.",
                           "Bỏ ngoặc kép và câu chữ khỏi mô tả. Chữ trên hình đặt ở mục Chữ ghép."))
    elif hit := asked(LETTERING, *texts(shot)):
        found.append(issue("ASKS_FOR_LETTERING", WARN,
                           f"Mô tả hình yêu cầu chữ hoặc logo (“{hit[:40]}”): chữ do AI vẽ gần như luôn sai.",
                           "Để bề mặt trơn trong mô tả; logo và chữ được ghép từ tệp thật ở bước xuất phim."))

    # 3. Screens and other things models build wrongly.
    if hit := asked(INTERFACE, *texts(shot)):
        found.append(issue("INTERFACE_IN_SHOT", WARN,
                           f"Góc yêu cầu AI vẽ màn hình hoặc giao diện (“{hit[:40]}”): chữ và nút trên màn hình sẽ sai.",
                           "Dùng ảnh chụp màn hình thật ở mục Dựng từ ảnh thật, hoặc tả màn hình tắt, quay đi."))
    if clip and not opens and (hit := asked(FRAGILE, *texts(shot))):
        found.append(issue("FRAGILE_OBJECT", WARN,
                           f"Góc có vật dễ sai cấu tạo (“{hit[:30]}”) mà "
                           + ("clip gửi ảnh tham chiếu, không bắt đầu từ ảnh đầu đã duyệt." if sent else "chưa có ảnh đầu đã duyệt."),
                           ("Ảnh tham chiếu giữ đúng sản phẩm, không giữ cách cắm hay cách cầm: tắt Gửi ảnh thật làm ảnh tham chiếu, "
                            "rồi tạo và duyệt khung đầu trước." if sent else
                            "Tạo và duyệt khung đầu trước: model video giữ đúng cấu tạo khi bắt đầu từ một ảnh đúng.")))

    # 4. Who may be seen: the customer's own answer.
    if customer:
        code = brand.people_policy(profile)[0]
        person = asked(PEOPLE, *texts(shot), strip=NOT_PEOPLE)
        if code == "none" and person:
            found.append(issue("PEOPLE_NOT_ALLOWED", BLOCK,
                               f"Khách chọn phim không có người, nhưng mô tả góc có “{person[:30]}”.",
                               "Viết lại góc chỉ có sản phẩm hoặc cảnh, hoặc xác nhận lại với khách."))
        elif code == "hands" and (face := asked(FACES, *texts(shot), strip=FACING)):
            found.append(issue("FACE_NOT_ALLOWED", BLOCK,
                               f"Khách chỉ cho thấy bàn tay hoặc dáng người, không rõ mặt, nhưng mô tả góc có “{face[:40]}”.",
                               "Tả góc chỉ thấy bàn tay, hoặc người nhìn từ sau lưng, ngoài vùng nét."))
        elif code == "real" and person:
            found.append(issue("REAL_PEOPLE_ONLY", BLOCK,
                               f"Khách muốn người thật của đơn vị xuất hiện, mà góc này tả một người (“{person[:30]}”) để AI tạo.",
                               "Dùng cảnh quay hoặc ảnh thật của khách cho góc có người. AI không tạo người thay cho người thật."))
        roles = {library[item].get("role") for item in [first, *(shot.get("references") or [])] if item in library}
        if "character" in roles and (code in ("generated", "none", "hands") or profile.get("aiConsent") == brand.NO_REAL_PEOPLE):
            found.append(issue("CHARACTER_PHOTO", WARN,
                               "Góc dùng ảnh nhân vật làm tham chiếu trong khi khách không cho tạo hình người thật.",
                               "Chỉ dùng ảnh nhân vật do AI tạo cho phim này; không dùng ảnh của một người có thật."))

    # 5. Claims the customer never made.
    if customer:
        facts = " ".join(str(profile.get(field) or "") for field in FACT_FIELDS).lower()
        claim = next((match.group(0) for text in texts(shot, ("picture", "opening", "action", "dialogue"))
                      for match in CLAIMS.finditer(text) if match.group(0).lower() not in facts), "")
        if claim:
            found.append(issue("UNBACKED_CLAIM", WARN,
                               f"Góc có lời khẳng định “{claim}” không nằm trong câu trả lời của khách.",
                               "Bỏ đi, hoặc xin khách bằng chứng rồi đặt làm chữ ghép."))

    # 6. A shot written too thinly to be made or judged.
    if customer:
        thin = [FIELD_NAMES[field] for field in ("opening", "action") if clip or field == "opening"
                if len(str(shot.get(field) or "").strip()) < planning.MIN_DETAIL]
        thin += [FIELD_NAMES[field] for field in ("continuity", "check", "avoid") if not str(shot.get(field) or "").strip()]
        if thin:
            found.append(issue("THIN_SHOT", WARN, "Góc còn sơ sài ở: " + ", ".join(thin) + ".",
                               "Điền đủ trước khi tạo. Tiêu chí duyệt là câu đúng hay sai nhìn thấy được trong clip."))

    if clip:
        found += clip_issues(state, shot)
    return found


def clip_issues(state: dict, shot: dict) -> list[dict]:
    """Checks that only concern the video model: speech, camera, language and prompt length."""
    found = []
    veo = planning.english_only(state)
    seconds = float(shot.get("seconds") or 0)
    spoken = syllables(shot.get("dialogue"))
    if spoken and seconds and spoken > seconds * SYLLABLES_PER_SECOND:
        found.append(issue("DIALOGUE_TOO_LONG", WARN,
                           f"Lời thoại {spoken} tiếng cho {seconds:g} giây: quá dài, model sẽ nói dồn hoặc bỏ chữ.",
                           f"Rút còn khoảng {int(seconds * 3)} tiếng, tăng thời lượng góc, hoặc ghép giọng đọc ở mục Âm thanh."))
    if veo and VIETNAMESE.search(str(shot.get("dialogue") or "")):
        found.append(issue("VEO_VIETNAMESE_SPEECH", WARN,
                           "Google chỉ công bố tiếng Anh cho prompt của Veo: lời thoại tiếng Việt do Veo tạo dễ sai dấu, sai chữ.",
                           "Dùng Gemini Omni cho góc có thoại, hoặc để clip không thoại rồi ghép giọng đọc thật ở mục Âm thanh."))
    if veo:
        foreign = [FIELD_NAMES[field] for field in ENGLISH_FIELDS if VIETNAMESE.search(str(shot.get(field) or ""))]
        if foreign:
            found.append(issue("VEO_NOT_ENGLISH", WARN, "Veo chỉ nhận prompt tiếng Anh, nhưng các ô sau đang có tiếng Việt: "
                               + ", ".join(foreign) + ".",
                               "Viết lại các ô đó bằng tiếng Anh. Ô Ý đồ khung hình vẫn để tiếng Việt cho người duyệt."))
        elif not str(shot.get("opening") or "").strip() and VIETNAMESE.search(str(shot.get("picture") or "")):
            found.append(issue("VEO_NOT_ENGLISH", WARN, "Ô Bố cục, ánh sáng đang trống nên Veo sẽ nhận ô Ý đồ khung hình bằng tiếng Việt.",
                               "Viết ô Bố cục, ánh sáng bằng tiếng Anh: Veo chỉ nhận prompt tiếng Anh."))
    camera = str(shot.get("camera") or "")
    moves = [name for name, pattern in MOVE_FAMILIES.items() if re.search(pattern, camera, re.I)]
    if len(moves) > 1:
        found.append(issue("CAMERA_MOVES", WARN, f"Ô Máy quay có {len(moves)} kiểu chuyển động ({', '.join(moves)}): model thường làm hỏng cả hai.",
                           "Giữ một chuyển động máy cho mỗi góc. Cần hai thì tách thành hai góc."))
    prompt = planning.motion_prompt(state, shot)
    canon_cut = bool(str(state.get("bible") or "").strip()) and "Film canon" not in prompt
    if len(prompt) > planning.CLIP_PROMPT_LIMIT or canon_cut:
        found.append(issue("PROMPT_TOO_LONG", WARN,
                           f"Prompt của góc dài {len(prompt)} ký tự (ngân sách của Xưởng là {planning.CLIP_PROMPT_LIMIT})"
                           + (": phần nền phim đã bị bỏ để nhường chỗ." if canon_cut else "."),
                           "Rút gọn các ô của góc: mỗi ô nói một việc, không lặp lại nền phim."))
    return found


def selection_issues(state: dict, shots: list[dict], kind: str) -> list[dict]:
    """Issues for a request about to be quoted or sent: the project's, then each shot's (with its id).
    The automatic draft only makes the shots that have no take yet."""
    made = [shot for shot in shots if not (kind == "draft" and shot.get("takes"))]
    listed = [{**entry, "shot": shot["id"]} for shot in made for entry in shot_issues(state, shot, kind)]
    # A request made only of shots built from real pictures uses no model, so the project's model rules do not stop it.
    if any(not shot.get("still") for shot in made):
        listed = [{**entry, "shot": None} for entry in project_issues(state)] + listed
    return listed


def blocking(issues: list[dict]) -> list[dict]:
    return [entry for entry in issues if entry["level"] == BLOCK]


def report(state: dict) -> dict:
    """The control panel for the workshop screen: the project's issues, each active shot's issues for a clip, and
    the counts. Empty lists mean nothing was found by these rules, not that the film is right."""
    active = [shot for shot in state.get("shots") or [] if not shot.get("omitted")]
    shots = {shot["id"]: found for shot in active if (found := shot_issues(state, shot, "take"))}
    # The counts are about the clips still to be made: a shot that has a take in use is only checked again when the
    # editor asks for a new clip, in the quote.
    waiting = [shot["id"] for shot in active if shot["id"] in shots and not shot.get("selected")]
    project = project_issues(state)
    everything = project + [entry for shot_id in waiting for entry in shots[shot_id]]
    return {"project": project, "shots": shots, "waiting": waiting,
            "block": sum(entry["level"] == BLOCK for entry in everything),
            "warn": sum(entry["level"] == WARN for entry in everything),
            "overrides": list(state.get("controlOverrides") or [])[-5:]}


def preview(state: dict, shot: dict) -> dict:
    """Exactly what would be sent for this shot: the opening-frame prompt with its attached photos, the clip prompt
    with its first and last frame or, on the reference route, its reference images, and, for Veo, the list of things
    to leave out. Shown to the editor before any money is spent."""
    if shot.get("still"):
        asset = next((item for item in state.get("library") or [] if item.get("id") == shot["still"]), None)
        return {"shot": shot["id"], "still": {"id": shot["still"], "name": (asset or {}).get("name", ""),
                                              "move": shot.get("move") or "in"},
                "frame": None, "clip": None, "issues": shot_issues(state, shot, "take")}
    attached = planning.frame_references(state, shot)
    frame = planning.frame_prompt(state, shot, attached)
    clip = planning.motion_prompt(state, shot)
    veo = planning.english_only(state)
    sent = planning.clip_references(state, shot)       # reference images go in place of the frames, never with them

    def listed(assets: list[dict]) -> list[dict]:
        return [{"id": asset["id"], "name": asset.get("name", ""), "role": asset.get("role")} for asset in assets]

    return {
        "shot": shot["id"], "still": None, "model": state.get("model"),
        "frame": {"prompt": frame, "length": len(frame), "images": listed(attached)},
        "clip": {"prompt": clip, "length": len(clip), "limit": planning.CLIP_PROMPT_LIMIT,
                 "first": bool(shot.get("first")) and not sent, "last": bool(shot.get("last")) and not sent,
                 "references": listed(sent), "fallback": planning.reference_fallback(state, shot),
                 "negative": planning.negative_prompt(state) if veo else ""},
        "issues": shot_issues(state, shot, "take"),
    }
