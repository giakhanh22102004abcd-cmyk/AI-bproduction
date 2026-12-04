"""Bản dịch Nhật, Anh của trang khách (web/tu-dien.js) và công cụ kiểm cong-cu/kiem_tu_dien.py.
Chỉ đọc tệp trong dự án (và vài tệp mẫu trong thư mục tạm): không chạy máy chủ, không cần mạng."""
import contextlib
import hashlib
import importlib.util
import io
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from html.parser import HTMLParser
from pathlib import Path
from unittest.mock import patch

GOC = Path(__file__).resolve().parents[1]
WEB = GOC / "web"
_spec = importlib.util.spec_from_file_location("kiem_tu_dien", GOC / "cong-cu" / "kiem_tu_dien.py")
k = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(k)
AN = k.AN          # chỗ chỉ biết lúc chạy (${x} trong `…`, {x} trong f"…")


def doc(p):
    return Path(p).read_text(encoding="utf-8")


def tu_dien_that():
    tu, loi = k.doc_tu_dien(doc(WEB / "tu-dien.js"))
    if loi:
        raise AssertionError("\n".join(loi))
    return tu


# Chạy dich() thật của web/ngon-ngu.js với từ điển thật web/tu-dien.js trong Node, môi trường trình duyệt giả tối thiểu (không có
# trang nên bỏ qua phần quét trang). Đối số: <thư mục web> <ja|en> <tệp JSON danh sách câu>; in JSON danh sách bản dịch.
CHAY_DICH_JS = r'''"use strict";
const fs = require("fs"), path = require("path"), vm = require("vm");
const [web, nn, tep] = process.argv.slice(2);
const ctx = {
  console, URL, URLSearchParams, Promise, setTimeout, RegExp,
  location: { search: `?lang=${nn}`, href: `https://trang.example.test/?lang=${nn}` },
  localStorage: { getItem: () => null, setItem: () => {} },
  navigator: {},
};
ctx.window = ctx;
ctx.document = {
  readyState: "loading", documentElement: {}, addEventListener: () => {}, querySelectorAll: () => [], createElement: () => ({}),
  head: { append(s) { vm.runInContext(fs.readFileSync(path.join(web, "tu-dien.js"), "utf8"), ctx); s.onload(); } },
};
vm.createContext(ctx);
vm.runInContext(fs.readFileSync(path.join(web, "ngon-ngu.js"), "utf8"), ctx);
ctx.BP_CHO_DICH.then(co => {
  if (!co) { process.exitCode = 3; return; }
  process.stdout.write(JSON.stringify(JSON.parse(fs.readFileSync(tep, "utf8")).map(c => ctx.dichChu(c))));
});
'''

# Chạy web/ngon-ngu.js và web/xem-lai.js thật trong Node: trang giả dựng từ các phần tử có id của xem-lai.html (xem CacThe), đồng
# hồ giả (setTimeout không chờ thật; bước "cho" cho đồng hồ chạy thêm), máy chủ giả trả lời theo kịch bản (không ghi thì treo) và
# tệp từ điển chỉ đến (hay hỏng) khi kịch bản cho. Trang giả chưa "tải xong" nên phần quét trang của ngon-ngu.js không chạy: chữ
# chụp lại là chữ chính xem-lai.js đặt vào, trong đó ngày giờ đã qua dichChu. Đối số: <thư mục web> <tệp JSON {the, kich_ban}>;
# in JSON {tên kịch bản: [ảnh chụp lúc mở trang, rồi sau từng bước]}.
CHAY_XEM_LAI_JS = r'''"use strict";
const fs = require("fs"), path = require("path"), vm = require("vm");
const [web, tep] = process.argv.slice(2);
const vao = JSON.parse(fs.readFileSync(tep, "utf8"));
const nap = ten => fs.readFileSync(path.join(web, ten), "utf8");
const NGON_NGU = nap("ngon-ngu.js"), XEM_LAI = nap("xem-lai.js"), TU_DIEN = nap("tu-dien.js");
const HOP = ["xl-trang-thai", "xl-loi", "xl-noi-dung", "xl-form", "xl-xong"];
// Chờ mọi lời hứa (Promise) đang dở chạy hết.
const lang = async () => { for (let i = 0; i < 20; i++) await new Promise(r => setImmediate(r)); };

class Nut {
  constructor(the, id = "", an = false) {
    this.tagName = the.toUpperCase(); this.id = id; this.hidden = an; this.con = []; this.dataset = {}; this.className = "";
    this.value = ""; this.disabled = false; this.nghe = {}; this.soLanThay = 0; this.lop = new Set();
    this.classList = { toggle: (c, co = !this.lop.has(c)) => (co ? this.lop.add(c) : this.lop.delete(c), co), contains: c => this.lop.has(c) };
  }
  get textContent() { return this.con.map(c => (typeof c === "string" ? c : c.textContent)).join(""); }
  set textContent(v) { this.con = v == null || v === "" ? [] : [String(v)]; }
  append(...ds) { this.con.push(...ds); }
  replaceChildren(...ds) { this.con = ds; this.soLanThay++; }
  addEventListener(loai, f) { (this.nghe[loai] = this.nghe[loai] || []).push(f); }
  focus() {}
  setAttribute() {}
}

async function chay(kb) {
  const theo = Object.fromEntries(vao.the.map(([id, an]) => [id, new Nut("div", id, an)]));
  const cha = Object.fromEntries(vao.the.map(([id, , c]) => [id, c]));
  const thay = id => !theo[id].hidden && (cha[id] == null || thay(cha[id]));     // nằm trong phần tử đang ẩn thì không thấy
  const hang = { GET: [...(kb.get || [])], POST: [...(kb.post || [])] }, api = [], hen = [];
  let bayGio = 0, tuDien = null;
  const ctx = {
    console, URL, URLSearchParams,
    location: { pathname: "/xac-nhan/ma-thu", search: kb.nn === "vi" ? "" : `?lang=${kb.nn}`, href: "https://trang.example.test/xac-nhan/ma-thu" },
    localStorage: { getItem: () => null, setItem: () => {} },
    navigator: {},
    setTimeout: (f, ms = 0, ...thamSo) => hen.push({ luc: bayGio + ms, ms, f, thamSo, da: false }),
    fetch: async (url, tuy = {}) => {
      const cach = tuy.method || "GET";
      api.push([cach, url, tuy.body ? JSON.parse(tuy.body) : null]);
      const tl = hang[cach].shift();
      if (!tl) return new Promise(() => {});
      return { ok: tl[0] < 400, status: tl[0], json: async () => JSON.parse(JSON.stringify(tl[1])) };
    },
  };
  ctx.window = ctx;
  ctx.document = {
    readyState: "loading", documentElement: {}, addEventListener() {},
    head: { append(s) { tuDien = s; } },
    getElementById: id => theo[id] || null,
    createElement: the => new Nut(the),
    querySelectorAll: () => [],
    querySelector: q => (q === 'input[name="ket-qua"]:checked' ? { value: "dung" } : null),
  };
  vm.createContext(ctx);
  vm.runInContext(NGON_NGU, ctx, { filename: "ngon-ngu.js" });
  vm.runInContext(XEM_LAI, ctx, { filename: "xem-lai.js" });
  const chup = () => ({
    hien: HOP.filter(thay), lan_ve: theo["xl-ds"].soLanThay, so_cau: theo["xl-ds"].con.length,
    mo_dau: theo["xl-mo-dau"].textContent, xong_chu: theo["xl-xong-chu"].textContent, loi_chu: theo["xl-loi-chu"].textContent,
    hen_gio: hen.filter(h => !h.da).map(h => [h.ms, ...h.thamSo]), tu_dien: tuDien && tuDien.src, api: api.slice(),
  });
  const BUOC = {
    async cho(ms) {
      const den = bayGio + ms;
      for (let h; (h = hen.filter(x => !x.da && x.luc <= den).sort((a, b) => a.luc - b.luc)[0]); ) {
        h.da = true; bayGio = h.luc; h.f(...h.thamSo); await lang();
      }
      bayGio = den;
    },
    async "tu-dien"() { vm.runInContext(TU_DIEN, ctx, { filename: "tu-dien.js" }); tuDien.onload(); },
    async "tu-dien-loi"() { tuDien.onerror(); },
    async gui() { for (const f of theo["xl-form"].nghe.submit || []) f({ preventDefault() {} }); },
  };
  await lang();
  const ra = [chup()];
  for (const [ten, ...thamSo] of kb.buoc || []) { await BUOC[ten](...thamSo); await lang(); ra.push(chup()); }
  return ra;
}

(async () => {
  const ra = {};
  for (const [ten, kb] of Object.entries(vao.kich_ban)) ra[ten] = await chay(kb);
  process.stdout.write(JSON.stringify(ra));
})().catch(e => { console.error(e); process.exitCode = 1; });
'''


class CacThe(HTMLParser):
    """Các phần tử có id của một trang, cho trang giả của CHAY_XEM_LAI_JS: [id, có thuộc tính hidden, id của phần tử có id gần
    nhất bao quanh]."""
    RONG = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}

    def __init__(self, html):
        super().__init__()
        self.the, self._mo = [], []
        self.feed(html)
        self.close()

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if a.get("id"):
            self.the.append([a["id"], "hidden" in a, next((i for _, i in reversed(self._mo) if i), None)])
        if tag not in self.RONG:
            self._mo.append((tag, a.get("id")))

    def handle_endtag(self, tag):
        for i in range(len(self._mo) - 1, -1, -1):
            if self._mo[i][0] == tag:
                del self._mo[i:]
                return


class DuAnDuBanDichTests(unittest.TestCase):
    """Cả dự án: câu tiếng Việt nào khách thấy cũng có bản Nhật, Anh (như chạy python cong-cu/kiem_tu_dien.py)."""

    def test_every_visible_vietnamese_text_has_japanese_and_english(self):
        kq = k.kiem()
        self.assertEqual((kq.loi, kq.thieu), ([], []), "\n" + k.bao_cao(kq))
        self.assertGreater(kq.so, 500)            # đã đọc thật trang, mã JS, dữ liệu và câu máy chủ (lúc viết: 929 câu)

    def test_every_source_is_read(self):
        # cách đọc một nguồn mà hỏng thì kiểm vẫn "đủ" vì không thấy câu nào: nguồn nào cũng phải góp câu
        for ten in k.TRANG:
            self.assertTrue(k.chu_trong_trang(doc(WEB / ten)), ten)
        for ten in ("app.js", "xem-lai.js"):
            self.assertTrue(k.chu_trong_js(doc(WEB / ten)), ten)
        for ten in k.DU_LIEU:
            self.assertTrue(k.chu_trong_du_lieu(json.loads(doc(GOC / ten))), ten)
        self.assertTrue(k.chu_may_chu(doc(GOC / "may_chu.py")))

    def test_command_line_reports_and_exits_0(self):
        r = subprocess.run([sys.executable, str(GOC / "cong-cu" / "kiem_tu_dien.py")], cwd=GOC, capture_output=True,
                           timeout=120)
        ra = r.stdout.decode("utf-8")
        self.assertEqual(r.returncode, 0, ra + r.stderr.decode("utf-8", "replace"))
        self.assertIn("Đủ bản dịch:", ra)


class KiemDuAnMauTests(unittest.TestCase):
    """kiem() và main() trên một dự án mẫu nhỏ trong thư mục tạm."""

    T = {"Xin chào": ["こんにちは", "Hello"]}
    P = [["^Còn (\\d+) ảnh$", "残り{1}枚", "{1} photos left"]]

    def setUp(self):
        tam = tempfile.TemporaryDirectory()
        self.addCleanup(tam.cleanup)
        self.goc = Path(tam.name)
        (self.goc / "web").mkdir()
        tep = {
            "web/index.html": "<!DOCTYPE html><html><head><title>Xin chào</title></head><body>\n<p>Xin chào</p>\n"
                              "<p>Chưa dịch</p>\n<textarea>Chữ khách gõ</textarea>\n</body></html>\n",
            "web/chinh-sach.html": "<body></body>\n",
            "web/xem-lai.html": "<body></body>\n",
            "web/app.js": 'const n = 2;\nel.textContent = `Còn ${n} ảnh`;\nif (x === "Chỉ để so") n++;\n',
            "web/xem-lai.js": "",
            "cau_hoi.json": json.dumps([{"hoi": "Xin chào", "bo_qua_neu": {"la": "Điều kiện"}}], ensure_ascii=False),
            "mau.json": "[]",
            "may_chu.py": 'def f(n):\n    """Quý khách hàng: chú thích hàm, không phải câu báo khách."""\n'
                          '    return {"loi": f"Quý khách hàng còn {n} lượt."}\n',
        }
        for ten, chu in tep.items():
            (self.goc / ten).write_bytes(chu.encode("utf-8"))
        self.ghi_tu_dien(self.T, self.P)

    def ghi_tu_dien(self, T, P, v=None):
        b = f"window.BP_TU_DIEN={{T:{json.dumps(T, ensure_ascii=False)},P:{json.dumps(P, ensure_ascii=False)}}};\n"
        b = b.encode("utf-8")
        (self.goc / "web" / "tu-dien.js").write_bytes(b)
        v = v or hashlib.md5(b).hexdigest()[:12]
        (self.goc / "web" / "ngon-ngu.js").write_bytes(f's.src = "/tu-dien.js?v={v}";\n'.encode())

    def chay(self):
        with patch.object(k, "GOC", self.goc), contextlib.redirect_stdout(io.StringIO()) as ra:
            ma = k.main()
        return ma, ra.getvalue()

    def test_lists_missing_texts_and_exits_1(self):
        kq = k.kiem(self.goc)
        self.assertEqual(kq.loi, [])
        # chữ trong textarea, chuỗi chỉ để so sánh, ô điều kiện và docstring không tính
        self.assertEqual(kq.so, 5)
        self.assertEqual([(noi, loai, chu) for noi, loai, chu, _ in kq.thieu],
                         [("web/index.html:3", "chữ", "Chưa dịch"), ("may_chu.py:3", "máy chủ báo", "Quý khách hàng còn … lượt.")])
        ma, ra = self.chay()
        self.assertEqual(ma, 1)
        self.assertIn("Thiếu bản dịch Nhật, Anh: 2 câu.", ra)
        self.assertIn("web/index.html:3 [chữ] “Chưa dịch”", ra)

    def test_passes_once_translations_are_added(self):
        self.ghi_tu_dien({**self.T, "Chưa dịch": ["未翻訳", "Not translated"]},
                         self.P + [["^Quý khách hàng còn (\\d+) lượt\\.$", "残り{1}回です。", "You have {1} tries left."]])
        self.assertEqual(self.chay(), (0, "Đủ bản dịch: 5 câu tiếng Việt khách thấy đều có trong từ điển Nhật, Anh.\n"))

    def test_stale_version_in_ngon_ngu_is_an_error(self):
        self.ghi_tu_dien(self.T, self.P, v="0123456789")
        kq = k.kiem(self.goc)
        self.assertEqual(len(kq.loi), 1)
        ma, ra = self.chay()
        self.assertEqual(ma, 1)
        self.assertTrue(ra.startswith("Lỗi: ngon-ngu.js tải /tu-dien.js?v=0123456789"), ra)


class DichNhuNgonNguTests(unittest.TestCase):
    """TuDien làm đúng như dich() trong web/ngon-ngu.js; từ điển sai thì báo lỗi."""

    def test_exact_text_then_first_matching_pattern(self):
        tu = k.TuDien({"Xin chào": ["こんにちは", "Hello"], "Mẫu 1": ["サンプル1", "Sample 1"]},
                      [(re.compile(r"^Chọn (.+)$"), "{1}を選択", "Choose {1}"), (re.compile(r"^Chọn (.+) ngay$"), "-", "-")])
        self.assertEqual(tu.dich("  Xin \n chào ", "ja"), "こんにちは")          # gộp khoảng trắng trước khi tra
        self.assertEqual(tu.dich("Chọn  Mẫu 1", "en"), "Choose Sample 1")       # phần ghép vào mẫu tra trong T
        self.assertEqual(tu.dich("Chọn Ảnh khác", "en"), "Choose Ảnh khác")     # không có trong T thì giữ nguyên
        self.assertEqual(tu.dich("Chọn Mẫu 1 ngay", "ja"), "Mẫu 1 ngayを選択")  # mẫu đứng trước được dùng trước
        self.assertEqual(tu.dich("Không có", "en"), "Không có")
        self.assertEqual(tu.dich("  ", "en"), "  ")

    def test_verbatim_parts_are_never_looked_up(self):
        """Nhóm ghi trong phần tử thứ tư của mẫu ([mẫu, Nhật, Anh, [1]]) giữ nguyên văn (tên khách, tên studio, chữ khách gõ), kể cả
        khi trùng một câu có trong T; nhóm khác vẫn tra T."""
        tu = k.TuDien({"Nam": ["男性", "Men"], "Sản phẩm": ["商品", "Products"]},
                      [(re.compile(r"^Kính gửi (.+), phiếu (.+)\.$"), "{1} 様（{2}）", "Dear {1} ({2})", [1])])
        self.assertEqual(tu.dich("Kính gửi Nam, phiếu Sản phẩm.", "en"), "Dear Nam (Products)")
        self.assertEqual(tu.dich("Kính gửi Nam, phiếu Sản phẩm.", "ja"), "Nam 様（商品）")
        self.assertIsNone(tu.thieu("Kính gửi Nguyễn Thị Ánh, phiếu Sản phẩm."))    # tên có dấu không cần bản dịch
        self.assertEqual(tu.thieu("Kính gửi Ánh, phiếu Video mới."), "Video mới")     # phần {2} thì vẫn cần
        # Nhóm giữ nguyên văn lớn hơn số nhóm, phần tử thứ tư không phải danh sách số, hay dùng dạng {=1} (ngon-ngu.js bản trước
        # 05/12/2026 in nguyên chữ "{=1}" ra trang): báo lỗi.
        for p in ('["^(a) (b)$","{1}","{2}",[3]]', '["^(a)$","{1}","{1}",["1"]]', '["^(a)$","{=1}","{1}"]', '["^(a)$","{1}","{1}",[1],1]'):
            _, loi = k.doc_tu_dien(f'window.BP_TU_DIEN={{T:{{}},P:[{p}]}};\n')
            self.assertEqual(len(loi), 1, (p, loi))
        tu, loi = k.doc_tu_dien('window.BP_TU_DIEN={T:{"Nam":["男性","Men"]},P:[["^Chào (.+)$","{1}さん","Hi {1}",[1]],["^Hỏi (.+)$","{1}?","{1}?"]]};\n')
        self.assertEqual((loi, tu.dich("Chào Nam", "en"), tu.dich("Hỏi Nam", "en")), ([], "Hi Nam", "Men?"))
        # ngon-ngu.js làm cùng một luật (công cụ kiểm này chỉ là bản chép lại của dich() trong đó).
        js = doc(WEB / "ngon-ngu.js")
        self.assertIn("for (const [re, ja, en, giu] of P) {", js)
        self.assertIn(".replace(/\\{(\\d)\\}/g, (_, i) => { const g = m[i] || \"\"; if (giu.includes(+i)) return g;", js)
        self.assertIn("P = (d.P || []).map(([r, ja, en, giu]) => [new RegExp(r), ja, en, Array.isArray(giu) ? giu : []]);", js)

    def test_dictionary_still_works_with_the_previous_language_layer(self):
        """Trình duyệt có thể còn ngon-ngu.js bản trước 05/12/2026 (giữ cả năm, hay trang mở đúng lúc chuyển sang bản mới) mà nhận
        tu-dien.js mới: bản đó chỉ thay {n} (tra T) và bỏ qua phần tử thứ tư. Từ điển không được có chỗ nào bản đó in nguyên
        ra trang (như "{=1}"): mọi bản dịch chỉ có {số} trong phạm vi nhóm của mẫu."""
        src = doc(WEB / "tu-dien.js")
        dau = src.index("window.BP_TU_DIEN={T:") + len("window.BP_TU_DIEN={T:")
        _, i = json.JSONDecoder().raw_decode(src, dau)
        P, _ = json.JSONDecoder().raw_decode(src, i + 3)
        self.assertTrue(any(len(p) == 4 for p in P))
        for p in P:
            for chu in p[1:3]:
                self.assertEqual(re.findall(r"\{[^}]*\}", chu), re.findall(r"\{\d\}", chu), p)
                self.assertLessEqual({int(x) for x in re.findall(r"\{(\d)\}", chu)}, set(range(1, re.compile(p[0]).groups + 1)), p)
        # Như ngon-ngu.js cũ dịch câu chào trên link xem lại: không còn dấu ngoặc nhọn nào trên trang.
        tu = tu_dien_that()
        cu = k.TuDien(tu.T, [(mau, ja, en) for mau, ja, en, _ in tu.P])
        cau = ("Kính gửi Lan. Dưới đây là thông tin B PRODUCTIONS đã ghi nhận từ phiếu “Sản phẩm, dịch vụ” Quý khách hàng gửi lúc "
               "18:30 ngày 19/12/2026 (giờ Việt Nam), cùng phần chúng tôi ghi thêm sau khi trao đổi. Xin Quý khách hàng xem lại rồi "
               "cho chúng tôi biết thông tin đã đúng chưa.")
        for nn in ("ja", "en"):
            self.assertNotIn("{", cu.dich(cau, nn))
            self.assertIn("Lan", cu.dich(cau, nn))

    def test_plain_object_names_are_not_dictionary_entries(self):
        """Chữ trùng tên sẵn có của đối tượng JavaScript ("constructor", "toString", "__proto__"): ngon-ngu.js từng lấy nhầm hàm sẵn
        có và hiện "undefined" (ví dụ khách ghi sản phẩm là "constructor"). T của ngon-ngu.js không có đối tượng gốc."""
        js = doc(WEB / "ngon-ngu.js")
        self.assertIn("let T = Object.create(null), P = [];", js)
        self.assertIn("T = Object.assign(Object.create(null), d.T);", js)
        tu = tu_dien_that()
        for chu in ("constructor", "toString", "__proto__", "hasOwnProperty"):
            self.assertEqual(tu.dich(chu, "en"), chu)

    @unittest.skipUnless(shutil.which("node"), "Không có Node.js để chạy ngon-ngu.js")
    def test_page_translator_gives_what_this_checker_gives(self):
        """Chạy dich() thật của web/ngon-ngu.js (bằng Node) với từ điển thật: ra đúng như công cụ kiểm này, kể cả tên khách giữ
        nguyên văn ("Nam" không thành "Men", "男性") và chữ trùng tên đối tượng JavaScript không thành "undefined". Các phép thử
        khác chỉ soát chuỗi mã nguồn của ngon-ngu.js: đổi thứ tự tra (tra T trước khi xét nhóm giữ nguyên văn) mà giữ nguyên các
        chuỗi đó thì không phép thử nào hỏng."""
        tu = tu_dien_that()
        mo_dau = ("Kính gửi Nam. Dưới đây là thông tin Nam đã ghi nhận từ phiếu “Sản phẩm, dịch vụ” Quý khách hàng gửi lúc {} "
                  "(giờ Việt Nam), cùng phần chúng tôi ghi thêm sau khi trao đổi. Xin Quý khách hàng xem lại rồi cho chúng tôi biết "
                  "thông tin đã đúng chưa.")
        bao_gia = "Chúng tôi sẽ gửi phương án và báo giá cho {} qua Zalo trong một ngày làm việc."
        cau = ["Nam", "Nam ghi thêm:", "Tôi đồng ý gửi thông tin này để Nam tư vấn và liên hệ lại.", bao_gia.format("Nam"),
               bao_gia.format("constructor"), "constructor", "toString", "__proto__", "Mẫu Quý khách hàng quan tâm",
               "Giới thiệu món ăn", "Loại video", "Không có trong từ điển"]
        ngay = {"ja": "2026年12月19日 18:30", "en": "19 December 2026 at 18:30"}
        with tempfile.TemporaryDirectory() as thu_muc:
            chay = Path(thu_muc) / "chay_dich.js"
            chay.write_text(CHAY_DICH_JS, encoding="utf-8")
            for nn in ("ja", "en"):
                ds = cau + [mo_dau.format(ngay[nn])]
                tep = Path(thu_muc) / f"cau-{nn}.json"
                tep.write_text(json.dumps(ds, ensure_ascii=False), encoding="utf-8")
                r = subprocess.run([shutil.which("node"), str(chay), str(WEB), nn, str(tep)], capture_output=True, timeout=60)
                self.assertEqual(r.returncode, 0, r.stderr.decode("utf-8", "replace"))
                ra = json.loads(r.stdout.decode("utf-8"))
                self.assertEqual(ra, [tu.dich(c, nn) for c in ds], nn)
                self.assertEqual(ra[0], {"ja": "男性", "en": "Men"}[nn])             # "Nam" đứng riêng là lựa chọn giới tính
                self.assertNotIn({"ja": "男性", "en": "Men"}[nn], "".join(ra[1:]))
                self.assertNotIn("undefined", "".join(ra))
                self.assertEqual(ra[5:8], ["constructor", "toString", "__proto__"])
        self.assertEqual(ra[3], "We'll send a plan and quote for Nam via Zalo within one business day.")
        self.assertTrue(ra[-1].startswith("Dear Nam, below is the information Nam recorded"), ra[-1])

    def test_missing_part_is_named(self):
        tu = k.TuDien({"Ảnh": ["画像", "Photo"]}, [(re.compile(r"^Còn (\d+) (.+)$"), "残り{1}{2}", "{1} {2} left")])
        self.assertIsNone(tu.thieu("Còn 3 Ảnh"))
        self.assertEqual(tu.thieu("Còn 3 Video mới"), "Video mới")    # ngon-ngu.js chỉ tra T cho phần ghép vào mẫu
        self.assertIsNone(tu.thieu(f"Còn {AN} Ảnh"))                    # chỗ chạy mới biết: thử với giá trị mẫu
        self.assertEqual(tu.thieu(f"Đã gửi {AN} ảnh"), "Đã gửi … ảnh")
        self.assertEqual(tu.thieu("Đã  gửi "), "Đã gửi")
        self.assertIsNone(tu.thieu(f"{AN} MB"))                         # không có chữ tiếng Việt

    def test_dictionary_mistakes_are_reported(self):
        src = ('window.BP_TU_DIEN={T:{"Một bản":["x"]," Thừa khoảng trắng":["a","b"],"Đúng":["正しい","Right"]},'
               'P:[["(","a","b"],["^(x)$","{2}","{1}"],["^thiếu$","a"]]};\n')
        tu, loi = k.doc_tu_dien(src)
        self.assertEqual(len(loi), 5, loi)
        self.assertEqual(list(tu.T), ["Đúng"])
        for hong in ("không phải từ điển", "window.BP_TU_DIEN={T:{},P:[]};thừa"):
            tu, loi = k.doc_tu_dien(hong)
            self.assertEqual((tu.T, tu.P, len(loi)), ({}, [], 1), hong)

    def test_version_must_match_dictionary_file(self):
        b = "window.BP_TU_DIEN={T:{},P:[]};\n".encode()
        ma = hashlib.md5(b).hexdigest()[:12]
        self.assertEqual(len(k.kiem_phien_ban(f's.src = "/tu-dien.js?v={ma[:10]}";', b)), 1)    # mã 10 ký tự như trước 05/12/2026
        self.assertEqual(k.kiem_phien_ban(f's.src = "/tu-dien.js?v={ma}";', b), [])
        loi = k.kiem_phien_ban('s.src = "/tu-dien.js?v=0000000000";', b)
        self.assertEqual(len(loi), 1)
        self.assertIn(f"đổi ?v= thành {ma}", loi[0])
        self.assertEqual(len(k.kiem_phien_ban('s.src = "/tu-dien.js";', b)), 1)


class DocNguonTests(unittest.TestCase):
    """Lấy đúng những chữ ngon-ngu.js dịch, không lấy chữ khách không thấy."""

    def test_page_texts_like_ngon_ngu(self):
        html = ('<!DOCTYPE html><html><head><title>Tiêu đề trang</title><meta name="description" content="Mô tả trang">'
                '<meta name="keywords" content="Từ khóa"></head><body aria-label="Thân trang">\n'
                '<p title="Gợi ý">Chữ thường <b>đậm</b></p>\n'
                '<div data-khong-dich aria-label="Nhãn không dịch"><p>Tên khách</p><input placeholder="Ô không dịch"></div>\n'
                '<textarea placeholder="Ví dụ: ghi chú">Chữ khách gõ</textarea>\n'
                '<script>var a = "Chuỗi trong script";</script><style>/* Kiểu chữ */</style>\n'
                '<img alt="Ảnh mẫu"><input data-nhan="Nhãn nút" data-goi-y="Gợi ý nhập" value="Giá trị">\n'
                '<p>B PRODUCTIONS</p>\n</body></html>\n')
        self.assertEqual([(loai, chu.strip()) for _, loai, chu in k.chu_trong_trang(html)], [
            ("<title>", "Tiêu đề trang"), ("meta description", "Mô tả trang"), ("aria-label", "Thân trang"),
            ("title", "Gợi ý"), ("chữ", "Chữ thường"), ("chữ", "đậm"), ("placeholder", "Ví dụ: ghi chú"),
            ("alt", "Ảnh mẫu"), ("data-nhan", "Nhãn nút"), ("data-goi-y", "Gợi ý nhập")])

    def test_js_branches_and_prepared_variables_become_separate_texts(self):
        src = "\n".join([
            'const thu = n > 1 ? ` ${i} trên ${n}` : "";',
            "nut.textContent = `Đang gửi ảnh${thu}…`;",
            'const loi = du.loi || "Chưa gửi được.";',
            'function a() { const t = "Câu một"; return `${t}!`; }',
            "function b() { const t = 5; return `Số ${t}`; }",
        ])
        self.assertEqual(k.chu_trong_js(src), [
            (2, [f"Đang gửi ảnh {AN} trên {AN}…", "Đang gửi ảnh…"]),
            (3, ["Chưa gửi được."]),
            (4, ["Câu một!"]),
            (5, [f"Số {AN}"]),
        ])

    def test_js_texts_only_compared_or_looked_up_are_skipped(self):
        src = "\n".join([
            'if (tt === "Đã gửi") x = 1;',
            'switch (a) { case "Nháp": break; }',
            'const NHAN = { "Khóa tiếng Việt": 1, b: "Giá trị hiện" };',
            "document.querySelector('[data-ten=\"Tên chọn\"]');",
            'if (ds.includes("Có trong danh sách") || "Thuộc tính" in o) {}',
            '// "Chú thích dòng"',
            '/* "Chú thích khối" */',
            'const re = /"[^"]*"/g, chu = "Sau biểu thức chính quy";',
        ])
        self.assertEqual(k.chu_trong_js(src), [(3, ["Giá trị hiện"]), (8, ["Sau biểu thức chính quy"])])

    def test_server_messages_for_customers(self):
        src = ('def f(n):\n'
               '    """Quý khách hàng: chú thích hàm, không hiện cho khách."""\n'
               '    a = "Quý khách hàng vui lòng thử lại."\n'
               '    b = f"Quý khách hàng còn {n} lượt."\n'
               '    c = "Lỗi nội bộ cho nhân viên."\n'
               '    return a, b, c\n')
        self.assertEqual(k.chu_may_chu(src), [(3, "Quý khách hàng vui lòng thử lại."), (4, f"Quý khách hàng còn {AN} lượt.")])

    def test_condition_fields_in_data_are_skipped(self):
        du = [{"hoi": "Tên sản phẩm?", "lua_chon": ["Có", "Không"], "bo_qua_neu": {"cau": "Loại", "la": "Khác"},
               "chi_khi": "Điều kiện", "hien_khi": ["Ẩn"], "ma": "abc"}]
        self.assertEqual(k.chu_trong_du_lieu(du), ["Tên sản phẩm?", "Có", "Không"])


class TrangXemLaiTests(unittest.TestCase):
    """Trang khách xem lại thông tin (web/xem-lai.html, xem-lai.js) đổi được sang tiếng Nhật, Anh."""

    def test_page_loads_language_layer_and_same_switch_as_other_pages(self):
        html = doc(WEB / "xem-lai.html")
        self.assertLess(html.index('<script src="/ngon-ngu.js" defer>'), html.index('<script src="/xem-lai.js" defer>'))
        nut = re.compile(r'<div class="doi-nn".*?</div>', re.S)
        for trang in ("index.html", "chinh-sach.html"):
            self.assertEqual(nut.search(html).group(), nut.search(doc(WEB / trang)).group(), trang)
        self.assertEqual(re.findall(r'data-doi-nn="(\w+)"', html), ["vi", "ja", "en"])
        # điều cần sửa khách tự gõ hiện lại đúng nguyên văn, không đem đi dịch
        self.assertRegex(html, r'<blockquote id="xl-xong-gop-y" data-khong-dich[ >]')

    def test_page_waits_for_dictionary_before_showing_content(self):
        # Chờ từ điển nhưng có giới hạn: tệp từ điển treo (mạng chậm) thì sau 4 giây trang vẫn hiện bằng tiếng Việt, từ điển đến
        # sau thì dựng lại theo lần trả lời mới nhất của máy chủ: khách đã gửi trả lời trong lúc đó thì vẫn là phần cảm ơn (ngày giờ
        # trong đó nay cũng được dịch; trước đây giữ tiếng Việt giữa câu tiếng Nhật); link hết hiệu lực lúc gửi thì giữ hộp báo,
        # không hiện lại nội dung và nút gửi bên dưới.
        js = doc(WEB / "xem-lai.js")
        # Cả dòng: bọc thêm (ví dụ Promise.all([cho, …])) là lại chờ từ điển không giới hạn.
        self.assertIn('const kipDich = cho ? Promise.race([cho, new Promise(xong => setTimeout(xong, 4000, "het-gio"))]) : true;', js)
        self.assertIn("const [du, kip] = await Promise.all([goi(), kipDich]);", js)
        self.assertIn("moiNhat = du; ve(du);", js)
        self.assertIn('if (kip === "het-gio") cho.then(co => { if (co && !daHetHan) ve(moiNhat); });', js)
        self.assertIn('gop_y: chon.value === "can-sua" ? gopY : "" }); moiNhat = du; veXong(du, true); }', js)
        self.assertIn("function hetHieuLuc(chu) {\n    daHetHan = true;", js)
        self.assertNotIn("daGuiTrongTrang", js)
        # Lần trả lời sau khi gửi có đủ nội dung để dựng lại trang (máy chủ trả cả trang xem lại, không chỉ phần đã trả lời).
        may_chu = doc(GOC / "may_chu.py")
        gui = may_chu[may_chu.index("async def xn_gui(request):"):may_chu.index("async def trang_xem_lai(request):")]
        self.assertIn("return _xn_xem(chay, hs, ma_link)", gui)

    @unittest.skipUnless(shutil.which("node"), "Không có Node.js để chạy xem-lai.js")
    def test_running_page_waits_at_most_4_seconds_for_dictionary(self):
        """Chạy thật web/ngon-ngu.js và web/xem-lai.js bằng Node (trang, đồng hồ, máy chủ đều giả). Phép thử trên chỉ soát chuỗi mã
        nguồn: chen thêm một dòng như `if (cho) await cho;` (chờ từ điển không giới hạn) thì vẫn đạt, mà tệp từ điển treo là trang
        trắng mãi. Khách chọn tiếng Anh, tiếng Nhật: trang chờ từ điển, chậm nhất 4 giây thì hiện bằng tiếng Việt; từ điển đến sau
        thì dựng lại đúng một lần (ngày giờ theo tiếng khách chọn); đến trước thì dựng một lần; không tải được thì không dựng lại;
        link hết hiệu lực thì báo ngay, không chờ; khách đã gửi trả lời, hay link hết hiệu lực lúc gửi, thì từ điển đến sau vẫn giữ
        phần cảm ơn, hay hộp báo. Tiếng Việt không tải từ điển, không hẹn giờ."""
        xem = {"studio": "B PRODUCTIONS", "lien_he": "Zalo B PRODUCTIONS", "lien_he_url": "", "ten": "Nam",
               "loai": "Sản phẩm, dịch vụ", "gui_luc": "2026-12-19 18:30:00", "het_han": "2027-01-02 18:30:00", "da_tra_loi": None,
               "cau": [{"so": 1, "cau": "Tên sản phẩm", "tra_loi": "Trà sen", "phan": [{"nhan": "", "chon": [], "rieng": ["Trà sen"]}],
                        "ghi_them": "Nam", "can_hoi": ""},
                       {"so": 2, "cau": "Loại video", "tra_loi": "Video AI", "phan": [{"nhan": "", "chon": ["Video AI"], "rieng": []}],
                        "ghi_them": "", "can_hoi": ""},
                       {"so": 3, "cau": "Số lượng video", "tra_loi": "", "phan": [], "ghi_them": "",
                        "can_hoi": "Quý khách hàng cần mấy video?"}]}
        da_gui = dict(xem, da_tra_loi={"luc": "2026-12-19 18:45:00", "ket_qua": "dung", "gop_y": ""})
        het = [404, {"loi": {"ma": "HET_HIEU_LUC", "thong_bao": "Link này không còn hiệu lực."}}]
        kich_ban = {   # tiếng khách chọn, máy chủ trả lời lúc mở trang (GET) và lúc gửi (POST), các bước sau lúc mở trang
            "treo": ("en", [[200, xem]], [], [["cho", 3999], ["cho", 1], ["tu-dien"]]),
            "den-truoc-4-giay": ("en", [[200, xem]], [], [["tu-dien"], ["cho", 4000]]),
            "tieng-nhat": ("ja", [[200, xem]], [], [["tu-dien"]]),
            "tieng-viet": ("vi", [[200, xem]], [], [["cho", 4000]]),
            "khong-tai-duoc": ("en", [[200, xem]], [], [["tu-dien-loi"], ["cho", 4000]]),
            "khong-tai-duoc-sau-4-giay": ("en", [[200, xem]], [], [["cho", 4000], ["tu-dien-loi"]]),
            "het-han": ("en", [het], [], [["cho", 4000], ["tu-dien"]]),
            "gui-roi-tu-dien-moi-den": ("en", [[200, xem]], [[200, da_gui]], [["cho", 4000], ["gui"], ["tu-dien"]]),
            "het-han-khi-gui": ("en", [[200, xem]], [het], [["cho", 4000], ["gui"], ["tu-dien"]]),
        }
        vao = {"the": CacThe(doc(WEB / "xem-lai.html")).the,
               "kich_ban": {ten: {"nn": nn, "get": g, "post": p, "buoc": b} for ten, (nn, g, p, b) in kich_ban.items()}}
        with tempfile.TemporaryDirectory() as thu_muc:
            chay = Path(thu_muc) / "chay_xem_lai.js"
            chay.write_text(CHAY_XEM_LAI_JS, encoding="utf-8")
            tep = Path(thu_muc) / "vao.json"
            tep.write_text(json.dumps(vao, ensure_ascii=False), encoding="utf-8")
            r = subprocess.run([shutil.which("node"), str(chay), str(WEB), str(tep)], capture_output=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr.decode("utf-8", "replace"))
        kq = json.loads(r.stdout.decode("utf-8"))

        def gio(chu):                                   # ngày giờ trong câu "… lúc <ngày giờ> (giờ Việt Nam) …"
            m = re.search(r"lúc (.+?) \(giờ Việt Nam\)", chu)
            return m and m.group(1)
        cho, form, cam_on, bao = ["xl-trang-thai"], ["xl-noi-dung", "xl-form"], ["xl-noi-dung", "xl-xong"], ["xl-loi"]
        vi, en, ja = "18:30 ngày 19/12/2026", "19 December 2026 at 18:30", "2026年12月19日 18:30"
        # (phần đang hiện, số lần dựng danh sách câu, ngày giờ gửi phiếu trong câu mở đầu) lúc mở trang, rồi sau từng bước
        mong = {
            "treo": [(cho, 0, None), (cho, 0, None), (form, 1, vi), (form, 2, en)],
            "den-truoc-4-giay": [(cho, 0, None), (form, 1, en), (form, 1, en)],
            "tieng-nhat": [(cho, 0, None), (form, 1, ja)],
            "tieng-viet": [(form, 1, vi), (form, 1, vi)],
            "khong-tai-duoc": [(cho, 0, None), (form, 1, vi), (form, 1, vi)],
            "khong-tai-duoc-sau-4-giay": [(cho, 0, None), (form, 1, vi), (form, 1, vi)],
            "het-han": [(bao, 0, None)] * 3,
            "gui-roi-tu-dien-moi-den": [(cho, 0, None), (form, 1, vi), (cam_on, 1, vi), (cam_on, 2, en)],
            "het-han-khi-gui": [(cho, 0, None), (form, 1, vi), (bao, 1, vi), (bao, 1, vi)],
        }
        for ten, ds in mong.items():
            self.assertEqual([(s["hien"], s["lan_ve"], gio(s["mo_dau"])) for s in kq[ten]], ds, ten)
        t = kq["treo"]
        self.assertEqual(t[0]["hen_gio"], [[4000, "het-gio"]])
        self.assertEqual((t[2]["hen_gio"], t[2]["so_cau"]), ([], 3))
        self.assertTrue(t[0]["tu_dien"].startswith("/tu-dien.js?v="), t[0]["tu_dien"])
        self.assertEqual((kq["tieng-viet"][0]["hen_gio"], kq["tieng-viet"][0]["tu_dien"]), ([], None))
        lay = ["GET", "/api/xac-nhan/ma-thu", None]
        self.assertEqual((kq["het-han"][0]["api"], kq["het-han"][0]["loi_chu"]), ([lay], "Link này không còn hiệu lực."))
        g = kq["gui-roi-tu-dien-moi-den"]
        self.assertEqual(g[2]["api"], [lay, ["POST", "/api/xac-nhan/ma-thu", {"ket_qua": "dung", "gop_y": ""}]])
        self.assertEqual([gio(s["xong_chu"]) for s in g[2:]], ["18:45 ngày 19/12/2026", "19 December 2026 at 18:45"])
        self.assertEqual(kq["het-han-khi-gui"][3]["loi_chu"], "Link này không còn hiệu lực.")

    def test_quick_request_confirmation_keeps_the_product_name(self):
        """Tư vấn nhanh: tên sản phẩm khách gõ ("Video AI", "Nam") không đem tra từ điển, ở câu xác nhận ngay dưới form (mẫu P giữ
        nguyên văn nhóm 1) lẫn ô cảm ơn (#tv-san-pham-da-gui không dịch). Trước đây hiện "báo giá cho Realistic," hay "for Men"."""
        tu = tu_dien_that()
        for sp in ("Nam", "Video AI"):
            cau = f"Chúng tôi sẽ gửi phương án và báo giá cho {sp} qua Zalo trong một ngày làm việc."
            self.assertEqual(tu.dich(cau, "en"), f"We'll send a plan and quote for {sp} via Zalo within one business day.")
            self.assertIn(f"「{sp}」", tu.dich(cau, "ja"))
        self.assertIn('<strong id="tv-san-pham-da-gui" data-khong-dich></strong>', doc(WEB / "index.html"))
        # Mẫu đã chọn trong form tư vấn nhanh: tên mẫu là mẩu riêng nên dịch được như trên thẻ mẫu (chuỗi ghép "ST025 · Giới
        # thiệu món ăn" thì không tra được, trước đây hiện tiếng Việt trên trang Nhật, Anh).
        self.assertIn('$("tv-mau-ten").replaceChildren(`${m.ma} · `, tao("span", "", m.ten));', doc(WEB / "app.js"))
        for m in json.loads(doc(GOC / "mau.json")):
            for nn in ("ja", "en"):
                self.assertNotEqual(tu.dich(m["ten"], nn), m["ten"], (nn, m["ten"]))

    def test_japanese_separators_are_full_width(self):
        """Trang xem lại và trang cảm ơn ghép nhãn ô, lựa chọn bằng các mẩu ": ", ", ", "; " riêng: tiếng Nhật đổi thành dấu toàn
        khổ không kèm khoảng trắng (trước đây "年齢: 18歳未満, 18〜24歳; 性別: 男性"), như dấu chấm đứng riêng đổi thành "。"."""
        js = doc(WEB / "ngon-ngu.js")
        self.assertIn('const DAU_NHAT = new Map([[".", "。"], [":", "："], [",", "、"], [";", "；"]]);', js)
        self.assertIn('const dau = nn === "ja" && DAU_NHAT.get(gon(s));', js)
        self.assertIn("if (dau && s !== dau) n.nodeValue = dau;", js)
        for ten, ngan in (("xem-lai.js", 'p.append("; ")'), ("app.js", 'dd.append("; ")')):
            self.assertIn(ngan, doc(WEB / ten))

    def test_customer_and_staff_words_are_shown_as_written(self):
        """Chữ khách tự gõ và chữ nhân viên ghi không đem tra từ điển: một ghi chú "Nam" không thành "Men"."""
        js = doc(WEB / "xem-lai.js")
        self.assertIn('const nguyenVan = chu => { const s = tao("span", "", chu); s.dataset.khongDich = ""; return s; };', js)
        for chu in ("nguyenVan(c.ghi_them)", "nguyenVan(c.can_hoi)", "...(o.rieng || []).map(nguyenVan)"):
            self.assertIn(chu, js)
        for ten in ("xem-lai.js", "app.js"):                 # gắn chính phần tử đánh dấu, không gắn chữ của nó (sẽ bị dịch)
            self.assertNotRegex(doc(WEB / ten), r"nguyenVan\([^()]*\)\s*\.")
        # Nhãn ô và lựa chọn (chữ của bộ câu hỏi) là từng mẩu riêng để tra từ điển; dấu ngăn cũng là mẩu riêng.
        self.assertIn('if (o.nhan) p.append(tao("span", "", o.nhan), ": ");', js)
        self.assertIn('(o.chon || []).map(x => tao("span", "", x))', js)

    def test_thank_you_summary_is_translated_piece_by_piece(self):
        """Trang cảm ơn hiện câu trả lời như trang xem lại: số câu và câu hỏi là hai mẩu riêng (cả chuỗi "12. Câu hỏi" thì không tra
        được từ điển), nhãn ô và lựa chọn là từng mẩu, chữ khách gõ giữ nguyên văn; máy chủ cũ không gửi "phan" thì như trước."""
        js = doc(WEB / "app.js")
        self.assertIn('const nguyenVan = chu => { const s = tao("span", "", chu); s.dataset.khongDich = ""; return s; };', js)
        for chu in ('if (d.so != null) dt.append(`${d.so}. `);', 'dt.append(tao("span", "", d.cau));',
                    'if (o.nhan) dd.append(tao("span", "", o.nhan), ": ");', '(o.chon || []).map(x => tao("span", "", x))',
                    '...(o.rieng || []).map(nguyenVan)', '} else dd.textContent = d.tra_loi;',
                    '$("tom-tat").replaceChildren(...dong.map(dongTomTat));'):
            self.assertIn(chu, js)
        tu = tu_dien_that()
        cau = "Xin cho biết tên và cách chúng tôi nên liên hệ với Quý khách hàng."
        self.assertEqual(tu.dich(cau, "en"), "Please tell us your name and how we should contact you.")

    def test_names_stay_as_written(self):
        """Tên khách và tên studio ghép vào câu giữ nguyên văn (nhóm ghi ở phần tử thứ tư của mẫu P): "Nam" đứng riêng là lựa chọn
        giới tính có trong từ điển, nhưng tên khách "Nam" không được thành "Men" hay "男性"."""
        tu = tu_dien_that()
        self.assertEqual((tu.dich("Nam", "ja"), tu.dich("Nam", "en")), ("男性", "Men"))
        mo_dau = ("Kính gửi Nam. Dưới đây là thông tin Nam đã ghi nhận từ phiếu “Sản phẩm, dịch vụ” Quý khách hàng gửi lúc {} "
                  "(giờ Việt Nam), cùng phần chúng tôi ghi thêm sau khi trao đổi. Xin Quý khách hàng xem lại rồi cho chúng tôi biết "
                  "thông tin đã đúng chưa.")
        ja = tu.dich(mo_dau.format("2026年12月19日 18:30"), "ja")
        en = tu.dich(mo_dau.format("19 December 2026 at 18:30"), "en")
        self.assertTrue(ja.startswith("Nam 様　"), ja)
        self.assertIn("「商品・サービス」のフォームをもとにNamが記録した", ja)          # loại video vẫn dịch, tên studio giữ nguyên
        self.assertTrue(en.startswith("Dear Nam, below is the information Nam recorded from the “Products and services” form"), en)
        self.assertNotIn("男性", ja)
        self.assertNotIn("Men", en)
        self.assertEqual((tu.dich("Nam ghi thêm:", "ja"), tu.dich("Nam ghi thêm:", "en")), ("Namからの補足：", "Note from Nam:"))
        self.assertEqual(tu.dich("Tôi đồng ý gửi thông tin này để Nam tư vấn và liên hệ lại.", "en"),
                         "I agree to send this information so that Nam can advise me and get back to me.")

    def test_fixed_texts_have_real_translations(self):
        tu = tu_dien_that()
        chu = [c for _, _, c in k.chu_trong_trang(doc(WEB / "xem-lai.html"))]
        chu += [c for _, cac in k.chu_trong_js(doc(WEB / "xem-lai.js")) for c in cac if AN not in c]
        self.assertGreater(len(chu), 20)
        for c in chu:
            for nn in ("ja", "en"):
                ra = tu.dich(c, nn)
                self.assertFalse(k.co_chu_viet(ra), f"{nn}: {c!r} -> {ra!r}")

    def test_dates_are_written_the_customer_way_for_every_month(self):
        tu = tu_dien_that()
        thang = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
                 "November", "December")
        for so, ten in enumerate(thang, 1):
            self.assertEqual(tu.dich(f"07:05 ngày 9/{so}/2027", "ja"), f"2027年{so}月9日 07:05")
            self.assertEqual(tu.dich(f"07:05 ngày 9/{so}/2027", "en"), f"9 {ten} 2027 at 07:05")

    def test_sentences_with_runtime_parts_keep_the_translated_date(self):
        # xem-lai.js dịch ngày trước (ngayGio) rồi ghép vào câu; ngon-ngu.js dịch câu theo mẫu P, giữ nguyên phần ghép vào
        tu = tu_dien_that()
        cau = [c for _, cac in k.chu_trong_js(doc(WEB / "xem-lai.js")) for c in cac if AN in c]
        mau_ngay = f"{AN}:{AN} ngày {AN}/{AN}/{AN}"
        self.assertIn(mau_ngay, cau)                              # ngayGio() viết ngày đúng dạng các mẫu ngày trong P
        cau.remove(mau_ngay)
        self.assertGreaterEqual(len(cau), 6)
        for nn, ngay in (("ja", "2026年12月19日 18:30"), ("en", "19 December 2026 at 18:30")):
            self.assertEqual(tu.dich("18:30 ngày 19/12/2026", nn), ngay)
            for c in cau:
                ra = tu.dich(c.replace(AN, ngay), nn)
                self.assertIn(ngay, ra, c)
                self.assertFalse(k.co_chu_viet(ra), f"{nn}: {ra}")


class ChinhSachTests(unittest.TestCase):
    def test_policy_says_unsent_forms_are_deleted_after_30_days(self):
        html = doc(WEB / "chinh-sach.html")
        dau = html.index('<h2 id="ban-nhap">')
        muc = html[dau:html.index("<h2", dau + 1)]
        cau = [k.gon(re.sub(r"<[^>]+>", "", p)) for p in re.findall(r"<p>(.*?)</p>", muc, re.S) if "30 ngày" in p]
        self.assertEqual(len(cau), 1, muc)
        for y in ("Phiếu chưa gửi", "tự động xóa", "ảnh đính kèm"):
            self.assertIn(y, cau[0])
        self.assertNotIn("cho đến khi studio xóa", html)      # câu cũ: không nói khi nào phiếu chưa gửi bị xóa
        ja, en = tu_dien_that().T[cau[0]]
        self.assertIn("30日", ja)
        self.assertIn("自動", ja)
        self.assertIn("30 days", en)
        self.assertIn("deleted automatically", en)


if __name__ == "__main__":
    unittest.main()
