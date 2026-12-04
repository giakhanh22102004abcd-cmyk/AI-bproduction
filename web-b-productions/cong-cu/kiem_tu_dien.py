"""Kiểm từ điển Nhật, Anh của các trang khách (web/tu-dien.js). Chỉ dùng thư viện chuẩn của Python.

Chạy trong thư mục web-b-productions:   python cong-cu/kiem_tu_dien.py

Tìm những câu tiếng Việt khách nhìn thấy mà ngon-ngu.js dịch, chọn chữ đúng như ngon-ngu.js:
  - index.html, chinh-sach.html, xem-lai.html: <title>, <meta name="description">, chữ trong <body> và các thuộc tính
    placeholder, aria-label, title, alt, data-nhan, data-goi-y; bỏ qua script, style, chữ trong textarea (thuộc tính
    của textarea vẫn dịch) và mọi thứ nằm trong phần có data-khong-dich;
  - chuỗi trong app.js, xem-lai.js, ngon-ngu.js. Chuỗi `…${x}…` được thử với vài giá trị mẫu ở chỗ ${x}; nhánh
    "a ? b : c" và biến gán sẵn (const thu = n > 1 ? `…` : "") được tách thành từng câu. Bỏ qua chuỗi chỉ dùng để
    so sánh hay tra cứu (===, case, khóa của đối tượng, querySelector(…), includes(…)…);
  - câu hỏi, lựa chọn, gợi ý trong cau_hoi.json và tên, ngành, phong cách, kiểu trong mau.json (app.js dựng thành chữ
    trên trang), trừ các ô điều kiện bo_qua_neu, chi_khi, hien_khi;
  - câu máy chủ báo cho khách (chuỗi có “Quý khách hàng” trong may_chu.py): app.js và xem-lai.js hiện nguyên văn.
Một câu có bản dịch khi khớp nguyên câu trong T hoặc khớp một mẫu trong P. Với câu cố định, phần được ghép vào mẫu
({1}, {2}…) mà là chữ tiếng Việt cũng phải có trong T, vì ngon-ngu.js chỉ tra T cho phần này; trừ nhóm ghi trong phần tử thứ
tư của mẫu ([mẫu, Nhật, Anh, [1, 2]]: tên khách, tên studio, chữ khách gõ), giữ nguyên văn nên không cần bản dịch.
Cũng kiểm chính từ điển: đọc được, mỗi mục T có đủ hai bản [Nhật, Anh], mẫu P đúng cú pháp (không dùng dạng {=1}, bản
ngon-ngu.js trước 05/12/2026 in nguyên chữ đó ra trang), và ?v= của tu-dien.js trong ngon-ngu.js đúng mã tệp hiện tại
(trình duyệt giữ tệp có ?v= cả năm: quên đổi thì khách không nhận bản dịch mới).
In ra câu còn thiếu; có câu thiếu hoặc từ điển có lỗi thì thoát với mã 1.
"""
import ast
import bisect
import hashlib
import itertools
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

GOC = Path(__file__).resolve().parent.parent          # thư mục web-b-productions
TRANG = ("index.html", "chinh-sach.html", "xem-lai.html")
JS = ("app.js", "xem-lai.js", "ngon-ngu.js")
DU_LIEU = ("cau_hoi.json", "mau.json")
KHOA_DIEU_KIEN = {"bo_qua_neu", "chi_khi", "hien_khi"}  # ô điều kiện trong cau_hoi.json: chỉ để so, không hiện ra
THUOC_TINH = ("placeholder", "aria-label", "title", "alt", "data-nhan", "data-goi-y")   # như THUOC_TINH trong ngon-ngu.js
_DAU = "àáảãạăằắẳẵặâầấẩẫậđèéẻẽẹêềếểễệìíỉĩịòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵ"
CHU_VIET = re.compile(f"[{_DAU}{_DAU.upper()}]")      # câu có chữ mang dấu tiếng Việt
AN = "\ue000"                                         # chỗ chỉ biết lúc chạy: ${x} trong `…`, {x} trong f"…"
GIA_TRI_THU = ("1", "", "Mẫu 1")                     # giá trị đem thử vào chỗ AN: số, rỗng, chữ


def gon(s):
    """Như gon() trong ngon-ngu.js: gộp khoảng trắng, bỏ khoảng trắng hai đầu."""
    return re.sub(r"\s+", " ", s).strip()


def co_chu_viet(s):
    return bool(CHU_VIET.search(s))


def _nhom(m, i):
    """Như m[i] || "" trong JS."""
    return (m.group(i) if i <= m.re.groups else None) or ""


def _cach_thu(n):
    """Các bộ giá trị thử cho n chỗ AN: cùng một giá trị cho mọi chỗ, rồi mọi tổ hợp khi có ít chỗ."""
    yield from ((g,) * n for g in GIA_TRI_THU)
    if 1 < n <= 3:
        yield from itertools.product(GIA_TRI_THU, repeat=n)


# ---------- Từ điển ----------

class TuDien:
    """T: {câu tiếng Việt: [Nhật, Anh]}; P: [(mẫu đã biên dịch, Nhật, Anh, (nhóm giữ nguyên văn…))] theo đúng thứ tự trong
    tu-dien.js. Mục P ba phần tử (không có nhóm giữ nguyên văn) cũng nhận."""

    def __init__(self, T, P):
        self.T = T
        self.P = [(mau, ja, en, tuple(giu[0]) if giu else ()) for mau, ja, en, *giu in P]

    def _khop(self, k):
        for mau, ja, en, giu in self.P:
            m = mau.search(k)            # như k.match(re) trong JS: khớp đầu tiên, mẫu nào đứng trước dùng trước
            if m:
                return m, ja, en, giu
        return None

    def dich(self, s, nn):
        """Giống dich() trong ngon-ngu.js; nn là "ja" hoặc "en"."""
        k = gon(s)
        if not k:
            return s
        vt = 0 if nn == "ja" else 1
        if k in self.T:
            return self.T[k][vt]
        kq = self._khop(k)
        if not kq:
            return s
        m, ja, en, giu = kq

        def thay(o):
            i = int(o.group(1))
            g = _nhom(m, i)
            if i in giu:                # nhóm giữ nguyên văn (tên khách, tên studio, chữ khách gõ), không tra T
                return g
            v = self.T.get(gon(g))
            return v[vt] if v is not None else g
        return re.sub(r"\{(\d)\}", thay, en if vt else ja)

    def thieu(self, s):
        """None nếu câu s dịch được; không thì phần chưa có bản dịch. Chỗ AN được thử với GIA_TRI_THU."""
        if not co_chu_viet(s.replace(AN, "")):
            return None
        if AN in s:
            manh = s.split(AN)
            for bo in _cach_thu(len(manh) - 1):
                k = gon(manh[0] + "".join(v + p for v, p in zip(bo, manh[1:])))
                if k in self.T or self._khop(k):
                    return None
            return gon(s.replace(AN, "…"))
        k = gon(s)
        if k in self.T:
            return None
        kq = self._khop(k)
        if not kq:
            return k
        m, ja, en, giu = kq
        # Chỉ các phần {n} được tra T; nhóm giữ nguyên văn thì không cần bản dịch.
        for i in sorted({int(x) for x in re.findall(r"\{(\d)\}", ja + en)} - set(giu)):
            g = gon(_nhom(m, i))
            if co_chu_viet(g) and g not in self.T:
                return g
        return None


DAU_TU_DIEN = "window.BP_TU_DIEN={T:"


def doc_tu_dien(src):
    """Đọc nội dung tu-dien.js (window.BP_TU_DIEN={T:{…},P:[…]};). Trả (TuDien, [lỗi])."""
    i = src.find(DAU_TU_DIEN)
    if i < 0:
        return TuDien({}, []), [f"tu-dien.js không có “{DAU_TU_DIEN}”."]
    doc = json.JSONDecoder()
    try:
        T, i = doc.raw_decode(src, i + len(DAU_TU_DIEN))
        if not src.startswith(",P:", i):
            raise ValueError("sau T phải là “,P:”")
        P, i = doc.raw_decode(src, i + 3)
        if src[i:].strip() != "};":
            raise ValueError("sau P phải là “};” rồi hết tệp")
    except ValueError as e:
        return TuDien({}, []), [f"tu-dien.js không đọc được: {e}"]
    if not isinstance(T, dict) or not isinstance(P, list):
        return TuDien({}, []), ["tu-dien.js: T phải là đối tượng, P phải là danh sách."]
    loi, t_dung, p_dung = [], {}, []
    for k, v in T.items():
        if not (isinstance(v, list) and len(v) == 2 and all(isinstance(x, str) for x in v)):
            loi.append(f"T “{k}”: cần đúng hai bản dịch [Nhật, Anh].")
        elif not k or k != gon(k):
            loi.append(f"T “{k}”: khóa phải gọn khoảng trắng (ngon-ngu.js tra bằng câu đã gọn), không thì không bao giờ khớp.")
        else:
            t_dung[k] = v
    for so, muc in enumerate(P, 1):
        if not (isinstance(muc, list) and len(muc) in (3, 4) and all(isinstance(x, str) for x in muc[:3])
                and (len(muc) == 3 or isinstance(muc[3], list) and all(type(x) is int for x in muc[3]))):
            loi.append(f"P thứ {so}: cần đúng [mẫu, Nhật, Anh] hoặc [mẫu, Nhật, Anh, [số nhóm giữ nguyên văn…]].")
            continue
        try:
            mau = re.compile(muc[0])
        except re.error as e:
            loi.append(f"P “{muc[0]}”: mẫu sai cú pháp ({e}).")
            continue
        giu = muc[3] if len(muc) == 4 else []
        if "{=" in muc[1] + muc[2]:
            loi.append(f"P “{muc[0]}”: không dùng {{=số}} (ngon-ngu.js bản trước 05/12/2026 in nguyên chữ đó ra trang); viết {{số}} "
                       "và ghi số nhóm giữ nguyên văn vào phần tử thứ tư.")
        elif any(int(x) > mau.groups for x in re.findall(r"\{(\d)\}", muc[1] + muc[2])) or any(not 1 <= x <= mau.groups for x in giu):
            loi.append(f"P “{muc[0]}”: bản dịch hoặc nhóm giữ nguyên văn dùng số lớn hơn số nhóm trong mẫu.")
        p_dung.append((mau, muc[1], muc[2], giu))
    return TuDien(t_dung, p_dung), loi


def kiem_phien_ban(ngon_ngu, tu_dien):
    """ngon-ngu.js (chữ) phải tải /tu-dien.js?v=<12 ký tự đầu md5 của tu-dien.js (bytes)>, cùng độ dài mã DO_DAI_MA của may_chu.py
    (máy chủ chỉ cho trình duyệt giữ một năm tệp có mã dài đúng như vậy và khớp tệp)."""
    ma = hashlib.md5(tu_dien).hexdigest()[:12]
    m = re.search(r"/tu-dien\.js\?v=(\w+)", ngon_ngu)
    if not m:
        return ["ngon-ngu.js không còn dòng tải /tu-dien.js?v=…"]
    if m.group(1) != ma:
        return [f"ngon-ngu.js tải /tu-dien.js?v={m.group(1)} nhưng tu-dien.js hiện có mã {ma}: đổi ?v= thành {ma} "
                "(trình duyệt giữ tệp có ?v= cả năm, không đổi thì khách không nhận bản dịch mới)."]
    return []


# ---------- Trang HTML ----------

_THE_RONG = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}


class _DocTrang(HTMLParser):
    """Lấy đúng những chữ ngon-ngu.js dịch: document.title, meta description, chữ và 6 thuộc tính trong <body>.
    ra: [(dòng, loại, chữ)] những chữ có dấu tiếng Việt."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.ra, self.ngan = [], []          # ngan: thẻ đang mở trong body: (tên, bỏ chữ, bỏ thuộc tính)
        self.goc = (False, False)            # như ngan nhưng cho chính <body>
        self.trong_body = self.het_body = self.dang_tieu_de = self.da_co_tieu_de = False
        self.tieu_de = []

    def _them(self, loai, chu):
        if co_chu_viet(chu):
            self.ra.append((self.getpos()[0], loai, chu))

    def _thuoc_tinh(self, a):
        for ten in THUOC_TINH:
            if a.get(ten):
                self._them(ten, a[ten])

    def handle_starttag(self, the, attrs):
        a = dict(attrs)
        if self.het_body:
            return
        if not self.trong_body:
            if the == "body":
                self.trong_body = True
                if "data-khong-dich" in a:
                    self.goc = (True, True)
                else:
                    self._thuoc_tinh(a)
            elif the == "title" and not self.da_co_tieu_de:
                self.dang_tieu_de = True
            elif the == "meta" and a.get("name") == "description" and a.get("content"):
                self._them("meta description", a["content"])
            return
        bo_chu, bo_tt = self.ngan[-1][1:] if self.ngan else self.goc
        if "data-khong-dich" in a or the in ("script", "style", "noscript"):
            bo_chu = bo_tt = True
        elif the == "textarea":
            bo_chu = True                    # chữ khách gõ trong ô không dịch; placeholder của ô thì có
        if not bo_tt:
            self._thuoc_tinh(a)
        if the not in _THE_RONG:
            self.ngan.append((the, bo_chu, bo_tt))

    def handle_endtag(self, the):
        if self.dang_tieu_de and the == "title":
            self.dang_tieu_de, self.da_co_tieu_de = False, True
            self._them("<title>", "".join(self.tieu_de))
        elif the == "body":
            self.het_body = True
        else:
            for i in range(len(self.ngan) - 1, -1, -1):
                if self.ngan[i][0] == the:
                    del self.ngan[i:]
                    break

    def handle_data(self, d):
        if self.dang_tieu_de:
            self.tieu_de.append(d)
        elif self.trong_body and not self.het_body and d.strip() and not (self.ngan[-1][1] if self.ngan else self.goc[0]):
            self._them("chữ", d)


def chu_trong_trang(html):
    """[(dòng, loại, chữ)]: chữ tiếng Việt của một trang mà ngon-ngu.js sẽ dịch."""
    p = _DocTrang()
    p.feed(html)
    p.close()
    return p.ra


# ---------- Tệp JS ----------

class Tok:
    __slots__ = ("kieu", "gt", "dong", "vt", "id")

    def __init__(self, kieu, gt, dong, vt, so):
        self.kieu, self.gt, self.dong, self.vt, self.id = kieu, gt, dong, vt, so

    def dau(self, *g):
        return self.kieu == "dau" and self.gt in g


_TU_TRUOC_RE = {"return", "typeof", "case", "do", "else", "in", "of", "new", "delete", "void", "throw", "yield", "await",
                "instanceof"}
_TEN = re.compile(r"[\w$]+")
_DAU_JS = re.compile(r">>>=|\.\.\.|===|!==|\*\*=|<<=|>>=|>>>|&&=|\|\|=|\?\?=|=>|==|!=|<=|>=|&&|\|\||\?\?|\?\.(?!\d)"
                     r"|\+\+|--|\*\*|<<|>>|[-+*/%&|^]=|[^\w\s]")
_THOAT = {"n": "\n", "t": "\t", "r": "\r", "b": "\b", "f": "\f", "v": "\v", "0": "\0"}
_MO, _DONG = ("(", "[", "{"), (")", "]", "}")


def _giai(s):
    """Chữ thật của một chuỗi JS (bỏ dấu thoát \\n, \\u00e0, \\u{1F600}, \\x41, xuống dòng nối dòng)."""
    ra, i = [], 0
    while i < len(s):
        c = s[i]
        if c != "\\":
            ra.append(c)
            i += 1
            continue
        n = s[i + 1]
        if n in _THOAT:
            ra.append(_THOAT[n])
            i += 2
        elif n == "u" and s[i + 2] == "{":
            j = s.index("}", i)
            ra.append(chr(int(s[i + 3:j], 16)))
            i = j + 1
        elif n == "u":
            ra.append(chr(int(s[i + 2:i + 6], 16)))
            i += 6
        elif n == "x":
            ra.append(chr(int(s[i + 2:i + 4], 16)))
            i += 4
        elif n == "\r":
            i += 3 if s[i + 2:i + 3] == "\n" else 2
        elif n in "\n\u2028\u2029":
            i += 2
        else:
            ra.append(n)
            i += 2
    return "".join(ra)


def lex_js(src):
    """Tách mã JS thành token: "chuoi" (chữ đã bỏ dấu thoát), "mau" (chuỗi `…`: (các đoạn chữ, token của từng ${…})),
    "ten" (tên, từ khóa, số), "dau", "re" (biểu thức chính quy). Bỏ chú thích."""
    dau_dong = [0] + [m.end() for m in re.finditer("\n", src)]
    dem = itertools.count()
    n = len(src)

    def tok(kieu, gt, vt):
        return Tok(kieu, gt, bisect.bisect_right(dau_dong, vt), vt, next(dem))

    def cho_re(ra):
        if not ra:
            return True
        t = ra[-1]
        if t.kieu in ("chuoi", "mau", "re"):
            return False
        if t.kieu == "ten":
            return t.gt in _TU_TRUOC_RE
        return t.gt not in _DONG

    def doc(i, trong_mau):
        ra, sau = [], 0
        while i < n:
            c = src[i]
            if c.isspace():
                i += 1
            elif src.startswith("//", i):
                j = src.find("\n", i)
                i = n if j < 0 else j
            elif src.startswith("/*", i):
                i = src.index("*/", i + 2) + 2
            elif c in "'\"":
                j = i + 1
                while src[j] != c:
                    j += 2 if src[j] == "\\" else 1
                ra.append(tok("chuoi", _giai(src[i + 1:j]), i))
                i = j + 1
            elif c == "`":
                t, i = doc_mau(i)
                ra.append(t)
            elif c == "/" and cho_re(ra):
                j, lop = i + 1, False
                while src[j] != "/" or lop:
                    if src[j] == "\\":
                        j += 1
                    elif src[j] == "[":
                        lop = True
                    elif src[j] == "]":
                        lop = False
                    j += 1
                j += 1
                while j < n and src[j].isalpha():
                    j += 1
                ra.append(tok("re", src[i:j], i))
                i = j
            else:
                m = _TEN.match(src, i)
                kieu = "ten" if m else "dau"
                m = m or _DAU_JS.match(src, i)
                if m.group() == "{":
                    sau += 1
                elif m.group() == "}":
                    if trong_mau and sau == 0:
                        return ra, i + 1
                    sau -= 1
                ra.append(tok(kieu, m.group(), i))
                i = m.end()
        return ra, i

    def doc_mau(i):
        j, phan, bt, cur = i + 1, [], [], []
        while src[j] != "`":
            if src[j] == "\\":
                cur.append(src[j:j + 2])
                j += 2
            elif src.startswith("${", j):
                phan.append(_giai("".join(cur)))
                cur = []
                e, j = doc(j + 2, True)
                bt.append(e)
            else:
                cur.append(src[j])
                j += 1
        phan.append(_giai("".join(cur)))
        return tok("mau", (phan, bt), i), j + 1

    return doc(0, False)[0]


def _cap_ngoai(toks):
    """(chỉ số, token) của các token nằm ngoài mọi cặp ngoặc trong danh sách."""
    sau = 0
    for i, t in enumerate(toks):
        if t.dau(*_MO):
            sau += 1
        elif t.dau(*_DONG):
            sau -= 1
        elif sau == 0:
            yield i, t


def _chia_ba_ngoi(toks):
    """(điều kiện, nhánh đúng, nhánh sai) nếu toks là "a ? b : c" ở cấp ngoài cùng."""
    hoi, long = None, 0
    for i, t in _cap_ngoai(toks):
        if t.dau("?"):
            if hoi is None:
                hoi = i
            else:
                long += 1
        elif t.dau(":") and hoi is not None:
            if long == 0:
                return toks[:hoi], toks[hoi + 1:i], toks[i + 1:]
            long -= 1
    return None


def _ve_phai_hoac(toks):
    """Vế phải của "a || b" hay "a ?? b" ở cấp ngoài cùng (giá trị dự phòng), hoặc None."""
    vt = None
    for i, t in _cap_ngoai(toks):
        if t.dau("||", "??"):
            vt = i
    return toks[vt + 1:] if vt is not None else None


def _gop(*ds):
    return list(dict.fromkeys(x for d in ds for x in d))


class _Bien:
    """Biến gán sẵn chuỗi bằng const/let/var trong một tệp JS, tra theo phạm vi khối { … }."""

    def __init__(self, toks):
        self.khai_bao, self._nho = {}, {}
        cha, ngan, het = [], [], {}
        for i, t in enumerate(toks):
            cha.append(ngan[-1] if ngan else None)
            if t.dau("{"):
                ngan.append(i)
            elif t.dau("}") and ngan:
                het[ngan.pop()] = t.vt
        for i, t in enumerate(toks):
            if not (t.kieu == "ten" and t.gt in ("const", "let", "var") and i + 2 < len(toks)
                    and toks[i + 1].kieu == "ten" and toks[i + 2].dau("=")):
                continue
            j, sau = i + 3, 0
            while j < len(toks):
                if toks[j].dau(*_MO):
                    sau += 1
                elif toks[j].dau(*_DONG):
                    if sau == 0:
                        break
                    sau -= 1
                elif sau == 0 and toks[j].dau(";", ","):
                    break
                j += 1
            khoi = cha[i]
            het_khoi = het.get(khoi, float("inf")) if khoi is not None else float("inf")
            self.khai_bao.setdefault(toks[i + 1].gt, []).append((toks[i + 1].vt, het_khoi, toks[i + 3:j]))

    def tra(self, t):
        """(giá trị có thể, id token chuỗi) của biến t tại chỗ dùng, hoặc None nếu không biết."""
        thay = [k for k in self.khai_bao.get(t.gt, ()) if k[0] < t.vt < k[1]]
        if not thay:
            return None
        k = thay[-1]
        if id(k) not in self._nho:
            self._nho[id(k)] = ([AN], set())        # chặn vòng lặp khi biến tự tham chiếu
            self._nho[id(k)] = bien_the(k[2], self)
        return self._nho[id(k)]


def bien_the(toks, bien):
    """(các giá trị có thể của biểu thức, id các token chuỗi đã ghép vào). Chuỗi, `…`, "a ? b : c", "a || b",
    (…) và biến gán sẵn thì tách được; còn lại là AN (chỉ biết lúc chạy)."""
    if len(toks) == 1:
        t = toks[0]
        if t.kieu == "chuoi":
            return [t.gt], {t.id}
        if t.kieu == "mau":
            return bien_the_mau(t, bien)
        if t.kieu == "ten" and bien:
            kq = bien.tra(t)
            if kq:
                return kq
    if len(toks) > 2 and toks[0].dau("(") and toks[-1].dau(")"):
        sau = 0
        for i, t in enumerate(toks):          # (…) bao trọn biểu thức thì xét phần bên trong
            sau += t.dau(*_MO) - t.dau(*_DONG)
            if sau == 0:
                break
        if i == len(toks) - 1:
            return bien_the(toks[1:-1], bien)
    ba = _chia_ba_ngoi(toks)
    if ba:
        a, ia = bien_the(ba[1], bien)
        b, ib = bien_the(ba[2], bien)
        return _gop(a, b), ia | ib
    phai = _ve_phai_hoac(toks)
    if phai:
        b, ib = bien_the(phai, bien)
        return _gop([AN], b), ib
    return [AN], set()


def bien_the_mau(t, bien, toi_da=64):
    """Các câu có thể của một chuỗi `…${…}…` (tối đa toi_da câu) và id các token chuỗi đã ghép vào."""
    phan, bt = t.gt
    ds, ids = [phan[0]], {t.id}
    for p, e in zip(phan[1:], bt):
        gt, i = bien_the(e, bien)
        ids |= i
        ds = [a + b + p for a in ds for b in gt][:toi_da]
    return ds, ids


_SO_SANH = ("===", "!==", "==", "!=")
_HAM_TRA = {"querySelector", "querySelectorAll", "closest", "matches", "getElementById", "includes", "indexOf",
            "lastIndexOf", "startsWith", "endsWith", "has", "get", "delete", "getAttribute", "hasAttribute",
            "removeAttribute"}


def _chi_de_so(ds, i):
    """Chuỗi thứ i trong ds dùng để so sánh hay tra cứu, không hiện lên trang."""
    truoc = ds[i - 1] if i else None
    sau = ds[i + 1] if i + 1 < len(ds) else None
    if truoc and truoc.dau(*_SO_SANH) or sau and sau.dau(*_SO_SANH):
        return True
    if truoc and truoc.kieu == "ten" and truoc.gt == "case" or sau and sau.kieu == "ten" and sau.gt == "in":
        return True
    if sau and sau.dau(":") and (truoc is None or truoc.dau("{", ",")):
        return True                                       # khóa của đối tượng { "…": … }
    return bool(truoc and truoc.dau("(") and i >= 2 and ds[i - 2].kieu == "ten" and ds[i - 2].gt in _HAM_TRA)


def chu_trong_js(src):
    """[(dòng, [câu])]: chuỗi có chữ tiếng Việt mà trang có thể hiện ra. Câu có thể chứa AN."""
    toks = lex_js(src)
    bien = _Bien(toks)
    phang = []

    def duyet(ds):
        for i, t in enumerate(ds):
            phang.append((t, ds, i))
            if t.kieu == "mau":
                for e in t.gt[1]:
                    duyet(e)
    duyet(toks)
    cau, da_ghep = {}, set()
    for t, _, _ in phang:
        if t.kieu == "mau":
            cau[t.id], ids = bien_the_mau(t, bien)
            da_ghep |= ids - {t.id}
    ra = []
    for t, ds, i in phang:
        if t.kieu not in ("chuoi", "mau") or t.id in da_ghep or _chi_de_so(ds, i):
            continue
        cac = [c for c in ([t.gt] if t.kieu == "chuoi" else cau[t.id]) if co_chu_viet(c.replace(AN, ""))]
        if cac:
            ra.append((t.dong, cac))
    return ra


# ---------- Dữ liệu và máy chủ ----------

def chu_trong_du_lieu(du):
    """Các chuỗi tiếng Việt trong dữ liệu JSON, trừ ô điều kiện (KHOA_DIEU_KIEN)."""
    ra = []

    def duyet(x):
        if isinstance(x, dict):
            for k, v in x.items():
                if k not in KHOA_DIEU_KIEN:
                    duyet(v)
        elif isinstance(x, list):
            for v in x:
                duyet(v)
        elif isinstance(x, str) and co_chu_viet(x):
            ra.append(x)
    duyet(du)
    return ra


def chu_may_chu(src):
    """[(dòng, câu)]: câu máy chủ báo cho khách, tức chuỗi (cả f-string, chỗ {…} là AN) có “Quý khách hàng”, trừ docstring."""
    cay = ast.parse(src)
    bo = set()
    for nut in ast.walk(cay):
        if isinstance(nut, ast.Expr) and isinstance(nut.value, ast.Constant):
            bo.add(id(nut.value))
        elif isinstance(nut, ast.JoinedStr):
            bo.update(id(v) for v in nut.values)
    ra = set()
    for nut in ast.walk(cay):
        if isinstance(nut, ast.JoinedStr):
            chu = "".join(v.value if isinstance(v, ast.Constant) else AN for v in nut.values)
        elif isinstance(nut, ast.Constant) and isinstance(nut.value, str) and id(nut) not in bo:
            chu = nut.value
        else:
            continue
        if "Quý khách hàng" in chu:
            ra.add((nut.lineno, chu))
    return sorted(ra)


# ---------- Kiểm cả dự án ----------

class KetQua:
    def __init__(self):
        self.thieu = []      # [(nơi, loại, câu, phần thiếu)]
        self.loi = []        # lỗi của chính từ điển hoặc của ?v=
        self.so = 0          # số câu đã kiểm


def kiem(goc=None):
    """Kiểm cả dự án ở thư mục goc (mặc định GOC)."""
    goc = Path(goc or GOC)
    web = goc / "web"
    kq = KetQua()
    tu_dien, kq.loi = doc_tu_dien((web / "tu-dien.js").read_text(encoding="utf-8"))
    kq.loi += kiem_phien_ban((web / "ngon-ngu.js").read_text(encoding="utf-8"), (web / "tu-dien.js").read_bytes())
    da_xet = set()

    def xet(noi, loai, chu):
        khoa = (noi.split(":")[0], gon(chu))
        if khoa in da_xet:
            return
        da_xet.add(khoa)
        kq.so += 1
        phan = tu_dien.thieu(chu)
        if phan is not None:
            kq.thieu.append((noi, loai, gon(chu.replace(AN, "…")), phan))

    for ten in TRANG:
        for dong, loai, chu in chu_trong_trang((web / ten).read_text(encoding="utf-8")):
            xet(f"web/{ten}:{dong}", loai, chu)
    for ten in JS:
        for dong, cac in chu_trong_js((web / ten).read_text(encoding="utf-8")):
            for chu in cac:
                xet(f"web/{ten}:{dong}", "chuỗi JS", chu)
    for ten in DU_LIEU:
        for chu in chu_trong_du_lieu(json.loads((goc / ten).read_text(encoding="utf-8"))):
            xet(ten, "dữ liệu", chu)
    for dong, chu in chu_may_chu((goc / "may_chu.py").read_text(encoding="utf-8")):
        xet(f"may_chu.py:{dong}", "máy chủ báo", chu)
    return kq


def bao_cao(kq):
    dong = [f"Lỗi: {l}" for l in kq.loi]
    if kq.thieu:
        dong.append(f"Thiếu bản dịch Nhật, Anh: {len(kq.thieu)} câu.")
        for noi, loai, chu, phan in kq.thieu:
            them = "" if phan == chu else f" (chưa có “{phan}” trong T)"
            dong.append(f"  {noi} [{loai}] “{chu}”{them}")
        dong.append("Thêm vào web/tu-dien.js (câu cố định vào T, câu có phần thay đổi vào P), rồi đổi ?v= của tu-dien.js "
                    "trong ngon-ngu.js.")
    if not kq.loi and not kq.thieu:
        dong.append(f"Đủ bản dịch: {kq.so} câu tiếng Việt khách thấy đều có trong từ điển Nhật, Anh.")
    return "\n".join(dong)


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass
    kq = kiem()
    print(bao_cao(kq))
    return 1 if kq.loi or kq.thieu else 0


if __name__ == "__main__":
    sys.exit(main())
