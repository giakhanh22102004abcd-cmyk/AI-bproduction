"""Edit recipes: cutting patterns measured on reference ads, for the storyboard and for the edit.

A recipe is rhythm, not content. It lists the shots of a film in order, each with its job (hook, product, detail,
person, closing packshot), how long it stays on screen and how it joins the shot before it. The numbers were
measured on ten reference videos (cut points, shot sizes, tempo); none of their pictures, brands or wording is
stored here. docs/CONG_THUC_DUNG.md at the repository root tells how each one was read.

Two things use a recipe:

- the storyboard prompt (``guidance``): the model plans one shot per slot and writes ``cutSeconds``, the part of
  each generated clip that stays in the edit. A video model makes clips of 3 to 8 seconds or more, while these
  films hold a shot for one or two seconds, so the clip is longer than its cut;
- the edit (``apply``): transitions and cut lengths are set on shots that already exist, for example imported footage.

The module has no workshop imports, so it can be tested on its own.
"""

from __future__ import annotations

from statistics import median

FPS = 24
FLASH = 0.34          # seconds; a shorter slot is a flash cut and keeps its length when a recipe is stretched
SHORTEST = 0.4        # seconds; no stretched slot goes under this
ROLES = {"hook": "Mở đầu", "product": "Sản phẩm", "detail": "Chi tiết", "talent": "Người", "packshot": "Hình chốt"}
# Slot: (role, seconds on screen, what the shot shows[, transition into it, overlap seconds]).
RECIPES: dict[str, dict] = {
    "luxury_macro": {
        "name": "Cận cảnh sang trọng",
        "fits": "Mỹ phẩm, nước hoa, trang sức, đồng hồ, đồ da",
        "aspect": "9:16", "bpm": 113,
        "summary": "Mở bằng dấu ấn thương hiệu, xen cận chi tiết ngắn khoảng 1 phách với cận sản phẩm dài 3 đến 4 phách, "
                   "cắt thẳng đúng nhịp, kết bằng hình chốt giữa khung.",
        "rules": ["Chi tiết ngắn 0,6 đến 0,8 giây đứng cạnh cận sản phẩm dài 1,5 đến 2 giây: nhịp ngắn dài xen kẽ.",
                  "Một cảnh chất liệu dài nhất, máy đẩy vào, làm điểm nhấn giữa phim.",
                  "Ánh sáng thấp, một bảng màu, một thiết kế sản phẩm suốt phim.",
                  "Logo góc từ góc thứ hai; hình chốt đứng yên nửa giây cuối cho màn hình kết."],
        "direction": "Macro luxury product film. Open on a brand signature: an abstract material or texture already in motion on "
                     "frame one. Alternate one-beat sensory details with longer product close-ups. One long push-in on material "
                     "is the accent in the middle. Low-key light, one palette, one product design throughout. End on a centred "
                     "packshot on a dark ground that holds still.",
        "slots": [
            ("hook", 1.30, "Dấu ấn thương hiệu: hình trừu tượng hoặc chất liệu đặc trưng, có chuyển động ngay khung đầu."),
            ("product", 1.78, "Lộ sản phẩm: cận chi tiết nhận diện, có vệt sáng quét qua.", "dissolve", 0.4),
            ("detail", 0.68, "Chi tiết cảm giác thứ nhất, dài khoảng 1 phách."),
            ("detail", 0.56, "Chi tiết cảm giác thứ hai, dài khoảng 1 phách."),
            ("product", 1.76, "Cận sản phẩm đang chuyển động."),
            ("detail", 1.16, "Chất liệu thứ hai, dài khoảng 2 phách."),
            ("detail", 2.08, "Cảnh chất liệu dài nhất, máy đẩy vào: điểm nhấn giữa phim."),
            ("detail", 0.60, "Chi tiết nhanh, dài khoảng 1 phách."),
            ("product", 1.48, "Cận thân sản phẩm."),
            ("detail", 0.80, "Chi tiết cuối trước khi kết."),
            ("packshot", 2.80, "Sản phẩm giữa khung trên nền tối, đứng yên nửa giây cuối."),
        ],
    },
    "talent_product": {
        "name": "Người mẫu xen sản phẩm",
        "fits": "Làm đẹp, thời trang, phụ kiện có người mẫu",
        "aspect": "9:16", "bpm": 113,
        "summary": "17 góc, góc trung vị 0,7 giây, cắt thẳng. Không để hai góc cùng cỡ cảnh đứng cạnh nhau, "
                   "kết bằng hình chốt cả bộ sản phẩm.",
        "rules": ["Đổi cỡ cảnh ở mỗi điểm cắt: cận mặt, sản phẩm trên tay, toàn thân bước đi, đặc tả.",
                  "Một cảnh chớp 4 khung hình để đổi cỡ cảnh đột ngột.",
                  "Khoảng một nửa số điểm cắt rơi đúng phách nhạc.",
                  "Cắt thẳng toàn bộ, không chồng mờ."],
        "direction": "Beauty campaign with a model. Sixteen quick shots and a closing packshot, median 0.7 seconds, hard cuts "
                     "only. Never place two shots of the same size next to each other: face close-up, product in hand, "
                     "full-length walk, extreme detail. One four-frame flash cut changes scale abruptly. Finish on a packshot "
                     "of the full range on a plinth with a soft background.",
        "slots": [
            ("hook", 2.16, "Cận người mẫu đang dùng sản phẩm, có chuyển động ngay khung đầu."),
            ("product", 0.68, "Sản phẩm trao tay: cận bàn tay và sản phẩm trên nền trơn."),
            ("talent", 0.60, "Cận gương mặt qua gương, đang thoa sản phẩm."),
            ("detail", 0.40, "Cận môi hoặc da: chi tiết kết quả."),
            ("talent", 0.16, "Cảnh chớp 4 khung hình: đổi cỡ cảnh đột ngột."),
            ("talent", 0.72, "Trung cảnh người mẫu cầm sản phẩm."),
            ("product", 0.76, "Cận sản phẩm trên tay, che một phần gương mặt."),
            ("talent", 1.20, "Toàn cảnh người mẫu bước đi, tóc và áo chuyển động."),
            ("talent", 0.76, "Chân dung trung cảnh, nhìn thẳng máy."),
            ("detail", 0.60, "Chi tiết chất liệu trang phục."),
            ("product", 0.72, "Cận bảng màu hoặc bề mặt sản phẩm."),
            ("product", 0.52, "Cận sản phẩm góc khác, tay lướt qua."),
            ("detail", 0.64, "Đặc tả mắt hoặc môi sau khi dùng."),
            ("talent", 1.16, "Toàn thân góc thấp, dáng đứng mạnh."),
            ("talent", 1.08, "Đặc tả gương mặt, mở mắt nhìn máy."),
            ("talent", 1.08, "Chân dung tóc bay: nhịp cuối trước khi kết."),
            ("packshot", 1.76, "Cả bộ sản phẩm trên bệ, nền mờ, đứng yên."),
        ],
    },
    "menu_matchcut": {
        "name": "Thực đơn cắt khớp",
        "fits": "Đồ ăn, đồ uống, một dòng sản phẩm nhiều mẫu",
        "aspect": "9:16", "bpm": 110,
        "summary": "Máy đứng yên, cùng bối cảnh, mỗi món khoảng 1,9 giây; cắt thẳng khớp vị trí nên chỉ món và đạo cụ thay đổi. "
                   "Tên món là chữ ghép ở phần trên, kết qua đen vào màn hình logo.",
        "rules": ["Giữ nguyên bối cảnh, góc máy và ánh sáng ở mọi góc; chỉ đổi món và đạo cụ quanh món.",
                  "Mỗi món 1,5 đến 2 giây; món cuối giữ lâu hơn một nhịp.",
                  "Tên món đặt ở phần trên khung hình, ghép ở hậu kỳ.",
                  "Màn hình logo do Xưởng thêm khi xuất phim."],
        "direction": "Menu or range film. Locked-off camera, the same set, angle and light for every item; only the item and the "
                     "props around it change, so the hard cuts match position. About 1.9 seconds per item, the last item "
                     "holding one beat longer. Each item name is a post title in the upper part of the frame, so keep that "
                     "area calm.",
        "slots": [
            ("product", 2.00, "Món thứ nhất, giữa khung, đạo cụ quanh món."),
            ("product", 1.85, "Món thứ hai, đúng vị trí và góc máy của món trước."),
            ("product", 2.00, "Món thứ ba, đúng vị trí và góc máy của món trước."),
            ("product", 1.50, "Món thứ tư, đúng vị trí và góc máy của món trước."),
            ("product", 1.70, "Món thứ năm, đúng vị trí và góc máy của món trước."),
            ("packshot", 2.75, "Món cuối giữ lâu hơn một nhịp, đứng yên nửa giây cuối."),
        ],
    },
    "soft_glow": {
        "name": "Ánh sáng mềm",
        "fits": "Nước hoa, chăm sóc da, quà tặng",
        "aspect": "9:16", "bpm": 77,
        "summary": "Nhịp chậm: 6 góc, mỗi góc khoảng 3 giây, nối bằng loé trắng và trượt sáng thay cho cắt thẳng.",
        "rules": ["Mỗi góc 2,5 đến 3,5 giây; chỗ nối là quầng sáng dài khoảng 0,4 giây.",
                  "Xen cảnh bày nhiều sản phẩm, cảnh cầm tay và cảnh hộp.",
                  "Nền sáng, bóng đổ mềm, một điểm nhấn màu (cánh hoa, vải)."],
        "direction": "Slow soft-light film for perfume and skincare. Six shots of about three seconds, joined by white flashes "
                     "and light sweeps instead of hard cuts. Hero product alone with one colour accent, a top-down "
                     "arrangement of several products, a hand holding the product in a shaft of sun, box and product on a "
                     "light ground, a close-up of a second version, and the hero on fabric as the closing shot.",
        "slots": [
            ("hook", 3.10, "Sản phẩm chính đứng một mình, có điểm nhấn màu (cánh hoa, vải)."),
            ("detail", 3.40, "Bày nhiều sản phẩm nhìn từ trên xuống.", "white", 0.4),
            ("talent", 2.80, "Tay cầm sản phẩm trong vệt nắng.", "white", 0.3),
            ("detail", 3.30, "Hộp và sản phẩm xếp chéo, nền sáng.", "white", 0.5),
            ("product", 2.70, "Phiên bản khác của sản phẩm, cận, hậu cảnh mờ.", "slideleft", 0.4),
            ("packshot", 3.70, "Sản phẩm chính trên nền vải, kèm hoa khô: cảnh kết.", "slideup", 0.45),
        ],
    },
    "kinetic": {
        "name": "Động lực",
        "fits": "Đồ uống, đồ ăn nhanh, sản phẩm cần năng lượng",
        "aspect": "9:16", "bpm": 120,
        "summary": "Mở bằng cú đẩy máy vào dàn sản phẩm, cận hành động quay chậm, hai cảnh chớp, một cảnh sản phẩm xoay "
                   "dài gần 5 giây làm điểm nghỉ, kết bằng cả dàn sản phẩm.",
        "rules": ["Hai cảnh chớp 4 khung hình ngay trước cảnh dài: tạo cú giật nhịp.",
                  "Cảnh sản phẩm xoay dài gần 5 giây là điểm nghỉ của phim.",
                  "Cắt thẳng toàn bộ. Logo đặt giữa phía dưới, trên vùng chú thích của nền tảng."],
        "direction": "High-energy drink ad in a CGI style. A fast push-in on the product line-up, slow-motion action close-ups "
                     "(cutting, splash, burst), two four-frame flash cuts, then one long hero rotation of almost five seconds "
                     "as the rest point, and a group packshot that lands with a splash. Hard cuts only.",
        "slots": [
            ("hook", 2.00, "Toàn cảnh tối có tia sáng, máy đẩy nhanh vào dàn sản phẩm."),
            ("detail", 1.60, "Cận hành động quay chậm: dao cắt trái cây, nước văng."),
            ("product", 1.23, "Sản phẩm nghiêng, nguyên liệu bay phía sau."),
            ("detail", 1.84, "Nguyên liệu nổ tung quanh sản phẩm, quay chậm."),
            ("detail", 0.16, "Cảnh chớp 4 khung hình."),
            ("product", 0.17, "Cảnh chớp 4 khung hình."),
            ("product", 1.57, "Nhiều phiên bản sản phẩm rơi, xoay trong không trung."),
            ("product", 4.80, "Cảnh dài nhất: cận nhãn, rồi sản phẩm xoay giữa bọt khí và tia sáng."),
            ("packshot", 2.38, "Cả dàn sản phẩm đáp xuống, nước toé lên."),
        ],
    },
    "launch_film": {
        "name": "Phim ra mắt bộ sưu tập",
        "fits": "Ra mắt sản phẩm, bộ sưu tập, thiết bị",
        "aspect": "16:9", "bpm": 81,
        "summary": "Nền đen, ánh sáng thấp: một cảnh hé lộ rồi 6 cảnh chớp, mở hộp, sau đó giới thiệu từng mẫu theo cặp "
                   "(bàn xoay kèm tên, rồi cảnh dùng thật), kết bằng tất cả các mẫu.",
        "rules": ["Sáu cảnh chớp 0,16 đến 0,33 giây sau cảnh hé lộ.",
                  "Mỗi mẫu một cặp: bàn xoay 2,25 giây (tên mẫu là chữ ghép góc dưới trái), rồi cảnh dùng thật 2,25 giây.",
                  "Thẻ chữ mở đầu và thẻ ngày mở bán của mẫu gốc chưa tự dựng: dùng chữ ghép trên góc kế bên.",
                  "Màn hình logo do Xưởng thêm khi xuất phim."],
        "direction": "Collection launch film on black with low-key light and coloured rim light. A reveal shot, six flash cuts, "
                     "the box with a light sweep, the unboxing with a slow push-in, the accessories, then each model as a "
                     "pair: a turntable shot (the model name is a post title, lower left) followed by the same model in real "
                     "use. All models side by side close the film.",
        "slots": [
            ("hook", 2.00, "Cận sản phẩm trên nền đen, ánh viền màu."),
            ("detail", 0.17, "Chớp 1."), ("product", 0.16, "Chớp 2."), ("detail", 0.17, "Chớp 3."),
            ("product", 0.25, "Chớp 4."), ("detail", 0.17, "Chớp 5."), ("product", 0.33, "Chớp 6: dừng lâu hơn một chút."),
            ("product", 2.50, "Hộp sản phẩm, vệt sáng quét qua nắp."),
            ("product", 3.40, "Hộp mở, máy đẩy chậm vào.", "dissolve", 0.4),
            ("detail", 2.20, "Thẻ bảo hành, phụ kiện trong hộp."),
            ("detail", 2.30, "Phụ kiện đi kèm, góc khác."),
            ("product", 2.25, "Mẫu thứ nhất trên bàn xoay; tên mẫu là chữ ghép góc dưới trái."),
            ("talent", 2.25, "Mẫu thứ nhất khi đeo hoặc dùng thật."),
            ("product", 2.25, "Mẫu thứ hai trên bàn xoay; tên mẫu là chữ ghép góc dưới trái."),
            ("talent", 2.25, "Mẫu thứ hai khi đeo hoặc dùng thật."),
            ("product", 2.25, "Mẫu thứ ba trên bàn xoay; tên mẫu là chữ ghép góc dưới trái."),
            ("talent", 2.25, "Mẫu thứ ba khi đeo hoặc dùng thật."),
            ("packshot", 2.00, "Tất cả các mẫu xếp cạnh nhau, đứng yên."),
        ],
    },
    "ugc_infographic": {
        "name": "Quay thật kèm thông tin",
        "fits": "Chăm sóc cá nhân, thực phẩm chức năng, đồ gia dụng",
        "aspect": "9:16", "bpm": 138,
        "summary": "Kiểu người dùng tự quay nhưng có lớp thông tin: cận chất liệu, một con số nổi bật, ba bước dùng cắt "
                   "nhanh, danh sách công dụng, rồi ba cảnh kết rất ngắn nối vòng về đầu.",
        "rules": ["Hai góc cận nhãn giữ lâu (3 đến 4,5 giây) là nền cho chữ ghép: con số nổi bật và danh sách công dụng.",
                  "Ba bước dùng cắt nhanh 0,6 đến 0,9 giây.",
                  "Khoảng ba phần tư số điểm cắt rơi đúng phách nhạc.",
                  "Góc cuối quay về bối cảnh mở đầu để video lặp mượt."],
        "direction": "User-style product video with an information layer. Hook: a leaf or a hand covers the lens, opens, and the "
                     "product is set into frame. Label close-up with a light sweep, texture close-up (foam, cream, drops), a "
                     "hand holding the product from above, then a held label close-up that carries the key number as a post "
                     "title. Three fast how-to steps (open, dispense, apply), a second held label shot for a benefit list set "
                     "in post, and three very short closing shots, the last one back on the opening set so the video loops.",
        "slots": [
            ("hook", 3.20, "Một chiếc lá hoặc bàn tay che ống kính rồi mở ra, sản phẩm được đặt vào khung."),
            ("product", 1.13, "Cận nhãn trong tối, vệt sáng quét qua."),
            ("detail", 2.27, "Cận chất liệu: bọt, kem, giọt."),
            ("talent", 1.03, "Tay cầm sản phẩm nhìn từ trên xuống."),
            ("product", 4.50, "Cận nhãn làm nền, giữ yên: chỗ đặt chữ ghép con số nổi bật.", "white", 0.25),
            ("detail", 0.80, "Cách dùng bước 1: mở nắp."),
            ("detail", 0.60, "Cách dùng bước 2: lấy sản phẩm ra tay."),
            ("talent", 0.87, "Cách dùng bước 3: thoa, xoa."),
            ("product", 3.27, "Cận nhãn làm nền, giữ yên: chỗ đặt chữ ghép danh sách công dụng."),
            ("detail", 0.40, "Kết nhanh 1: sản phẩm đang được dùng."),
            ("detail", 0.30, "Kết nhanh 2: chất liệu."),
            ("packshot", 0.63, "Kết nhanh 3: sản phẩm trên bối cảnh mở đầu, để video lặp mượt."),
        ],
    },
    "warm_story": {
        "name": "Câu chuyện tông ấm",
        "fits": "Sản phẩm thiên nhiên, thủ công, quà tặng, thực phẩm",
        "aspect": "9:16", "bpm": 72,
        "summary": "Sản phẩm trong nắng, khoảnh khắc con người, sản phẩm giữa phong cảnh, cận nguyên liệu, một cảnh sản phẩm "
                   "dài có tia sáng làm cao trào, ba cảnh ngắn đổi bối cảnh rồi màn hình thương hiệu.",
        "rules": ["Mọi góc giữ đúng một thiết kế sản phẩm và một bảng màu.",
                  "Cao trào là cảnh dài nhất (2,7 giây), máy đẩy chậm, có tia sáng.",
                  "Ba cảnh cuối ngắn dưới 1 giây, mỗi cảnh một bối cảnh.",
                  "Màn hình thương hiệu do Xưởng thêm khi xuất phim."],
        "direction": "Warm story ad. The product on a stone plinth in dappled sun with a hand reaching in; a human moment (using "
                     "the product, eyes closed, backlit); the product in a landscape that suggests its origin; an ingredient "
                     "macro; silk passing the lens to reveal the product; the climax, the product on silk with a light ray and "
                     "dust motes in a slow push-in; then three short shots that change setting. Every shot keeps exactly one "
                     "product design and one warm palette.",
        "slots": [
            ("hook", 2.46, "Sản phẩm trên bệ đá trong nắng xuyên tán lá, một bàn tay đưa vào chạm nắp."),
            ("talent", 1.10, "Khoảnh khắc con người: dùng sản phẩm, mắt nhắm, ngược sáng."),
            ("product", 1.20, "Sản phẩm giữa phong cảnh gợi nguồn gốc."),
            ("detail", 1.20, "Cận nguyên liệu: hoa, quả, giọt nước."),
            ("detail", 1.94, "Lụa lướt ngang ống kính rồi lộ ra sản phẩm."),
            ("product", 2.70, "Cao trào: sản phẩm trên nền lụa, tia sáng và hạt bụi sáng, máy đẩy chậm."),
            ("product", 0.90, "Cùng bối cảnh, lùi rộng ra."),
            ("product", 0.86, "Sản phẩm trên mặt nước lúc hoàng hôn."),
            ("packshot", 0.77, "Cận nhãn, nguyên liệu nằm cạnh, đứng yên."),
        ],
    },
}


def get(recipe_id: str | None) -> dict | None:
    return RECIPES.get(recipe_id or "")


def frames(seconds: float) -> float:
    """Seconds rounded to whole frames."""
    return round(seconds * FPS) / FPS


def slots(recipe: dict, target: float | None = None) -> list[dict]:
    """The recipe's shots. With ``target`` (seconds the shots should fill) the slots are stretched or squeezed to
    fit; flash cuts keep their length, and no other slot goes under 0.4 seconds."""
    rows = [{"role": row[0], "seconds": row[1], "note": row[2],
             "transition": row[3] if len(row) > 3 else "cut", "overlap": row[4] if len(row) > 4 else 0.0}
            for row in recipe["slots"]]
    natural = sum(row["seconds"] for row in rows)
    if target and abs(target - natural) >= 0.5:
        flexible = sum(row["seconds"] for row in rows if row["seconds"] >= FLASH)
        scale = max(0.4, min(3.0, (target - (natural - flexible)) / flexible))
        for row in rows:
            if row["seconds"] >= FLASH:
                row["seconds"] = max(SHORTEST, row["seconds"] * scale)
    for row in rows:
        row["seconds"] = frames(row["seconds"])
        # An overlap never takes more than a third of the shot it leads into.
        row["overlap"] = frames(min(row["overlap"], row["seconds"] / 3)) if row["transition"] != "cut" else 0.0
        if not row["overlap"]:
            row["transition"] = "cut"
    rows[0].update(transition="cut", overlap=0.0)
    return rows


def describe(recipe_id: str) -> dict:
    """One recipe for the workshop screen."""
    recipe = RECIPES[recipe_id]
    rows = slots(recipe)
    lengths = [row["seconds"] for row in rows]
    return {
        "id": recipe_id, "name": recipe["name"], "fits": recipe["fits"], "aspect": recipe["aspect"], "bpm": recipe["bpm"],
        "summary": recipe["summary"], "rules": recipe["rules"], "seconds": round(sum(lengths), 2), "shots": len(rows),
        "median": round(median(lengths), 2), "shortest": min(lengths), "longest": max(lengths),
        "slots": [{**row, "label": ROLES[row["role"]]} for row in rows],
    }


def catalog() -> list[dict]:
    return [describe(recipe_id) for recipe_id in RECIPES]


def clip_seconds(cut: float, allowed) -> int:
    """Shortest clip the model makes that covers the cut. ``allowed`` holds the model's clip lengths in seconds."""
    choices = sorted(allowed)
    return next((length for length in choices if length >= cut), choices[-1])


def guidance(recipe_id: str | None, target: float, allowed) -> str:
    """The recipe as storyboard directions. Empty without a recipe."""
    recipe = get(recipe_id)
    if not recipe:
        return ""
    rows = slots(recipe, target)
    choices = sorted(allowed)
    listed = []
    for number, row in enumerate(rows, start=1):
        cut = frames(row["seconds"] + row["overlap"])
        join = "cut" if row["transition"] == "cut" else f'{row["transition"]} {row["overlap"]:g} s'
        listed.append(f'  {number}. {row["role"]} · cutSeconds {min(cut, choices[-1]):g} · seconds {clip_seconds(cut, choices)} · '
                      f'transition {join} · {row["note"]}')
    total = sum(row["seconds"] for row in rows)
    return f"""
Edit recipe "{recipe['name']}". This is a cutting pattern measured on a reference ad. Follow its rhythm, shot
sizes and order; never copy a reference's content, brand, wording or look. It replaces the default pacing and the
shot count given elsewhere in this prompt; the customer's requirements and the model's clip lengths still hold.
Return exactly {len(rows)} shots in this order, {total:g} seconds on the timeline. For each shot:
  cutSeconds is the part of the clip that stays in the edit, counted from the first frame of the clip;
  seconds is the clip the model makes, the value listed below (the shortest allowed length that covers the cut);
  transition and transitionSeconds are as listed.
Stage every shot so that its one key action happens inside the first cutSeconds, and say so in action
("0-{rows[0]['seconds']:g} s … (kept), then the move simply continues"). Describe the role in picture.
{chr(10).join(listed)}
The roles: hook = the picture that stops the thumb, in motion on frame one; product = the product is the hero of
the frame; detail = a macro of texture, material, ingredient or use; talent = a person with the product;
packshot = the calm closing composition, still for its last half second.
Direction: {recipe['direction']}
In the music field ask for about {recipe['bpm']} BPM, so that cuts can land on beats.
"""


def apply(shots: list[dict], recipe_id: str, *, fit: bool, duration, take_seconds, target: float | None = None) -> dict:
    """Set the recipe's transitions on the given shots, in order, and with ``fit`` its cut lengths too.

    ``duration(shot)`` returns the seconds the shot holds on the timeline and ``take_seconds(shot)`` the length of
    its selected take (None without one). A manual trim keeps its in-point. Shots beyond the recipe's last slot are
    left as they are. Returns what was done, for the workshop to report.
    """
    recipe = RECIPES[recipe_id]
    rows = slots(recipe, target)
    used = min(len(shots), len(rows))
    shortened = 0
    for shot, row in zip(shots, rows):
        if fit:
            wanted = frames(row["seconds"] + row["overlap"])
            available = take_seconds(shot)
            if shot.get("trim"):
                start = shot["trim"][0]
                end = min(start + wanted, available if available is not None else start + wanted)
                if end - start >= 0.125:
                    shot["trim"] = [round(start, 3), round(end, 3)]
            if available is None or wanted < available:
                shot["cut"] = wanted
                shortened += 1
            else:
                shot.pop("cut", None)
    prior_overlap, prior_frames = 0, 0
    for index, shot in enumerate(shots[:used]):
        row = rows[index]
        length = max(1, round(duration(shot) * FPS))
        overlap = round(row["overlap"] * FPS) if index and row["transition"] != "cut" else 0
        if overlap and (overlap >= length or overlap + prior_overlap >= prior_frames):     # the rule project.timeline checks
            overlap = 0
        shot["transition"] = {"kind": row["transition"] if overlap else "cut", "seconds": overlap / FPS}
        prior_overlap, prior_frames = overlap, length
    return {"recipe": recipe_id, "name": recipe["name"], "slots": len(rows), "applied": used, "shortened": shortened,
            "extra": max(0, len(shots) - len(rows)), "missing": max(0, len(rows) - len(shots))}
