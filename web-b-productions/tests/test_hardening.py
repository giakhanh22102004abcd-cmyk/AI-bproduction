"""Các điểm tìm thấy khi rà soát tháng 12/2026: dữ liệu lạ không làm sập trang, khóa gửi Xưởng không rời địa chỉ đã cấu hình,
giới hạn tính đúng người. Chạy trên cơ sở dữ liệu tạm, không đọc hoặc sửa dữ liệu đang vận hành."""
import asyncio
import concurrent.futures
from contextlib import contextmanager, redirect_stderr
import copy
from datetime import datetime, timedelta
import http.server
import importlib.util
import io
import json
import os
from pathlib import Path
import re
import sqlite3
import sys
import tempfile
import threading
import time
import types
from unittest.mock import AsyncMock, patch
import unittest

from PIL import Image
from openpyxl import load_workbook
from starlette.datastructures import Headers
from starlette.requests import Request
from starlette.testclient import TestClient

_TMP = tempfile.TemporaryDirectory()
os.environ.update(DATA_DIR=_TMP.name, DATABASE_URL='', ADMIN_PASSWORD='test-password', STUDIO_CONTACT='studio@example.test')
# Chạy thử như trên máy: không theo nơi chạy (Cloud Run, Vercel, Render), máy trung gian, hạn giữ phiếu dở hay mã duyệt của máy
# đang chạy thử. Đặt rỗng chứ không bỏ biến: may_chu nạp tệp .env bằng setdefault, bỏ biến thì giá trị trong .env quay lại.
BIEN_NOI_CHAY = ('K_SERVICE', 'K_REVISION', 'K_CONFIGURATION', 'VERCEL', 'RENDER', 'TRUST_PROXY', 'PROXY_HOPS', 'COOKIE_SECURE',
                 'DRAFT_DAYS', 'APPROVER_PASSWORD')
for _bien in BIEN_NOI_CHAY:
    os.environ[_bien] = ''
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import may_chu as m

BANG = ('anh', 'phieu', 'luot_xem', 'bo_cau_hoi', 'mau_video', 'anh_mau', 'lich_su_phieu', 'dang_nhap', 'ho_so', 'ban_chot', 'quyet_dinh', 'link_khach',
        'nhap_ma_duyet', 'phien_thu_hoi', 'phieu_do_da_xoa')
# Lỗi khi người khác (bản máy chủ khác) vừa lưu: sua-cau-hoi.js, sua-video-mau.js bắt mã 409 này để mời tải lại bản mới nhất.
DA_CO_BAN_MOI = {
    'bo': {'ma': 'DA_CO_BAN_MOI', 'thong_bao': 'Bộ câu hỏi vừa được người khác sửa. Anh chị tải lại để xem bản mới rồi sửa tiếp.'},
    'khoi_phuc': {'ma': 'DA_CO_BAN_MOI', 'thong_bao': 'Bộ câu hỏi vừa được người khác sửa. Anh chị tải lại để xem bản mới.'},
    'mau': {'ma': 'DA_CO_BAN_MOI', 'thong_bao': 'Danh sách video mẫu vừa được người khác sửa. Anh chị tải lại để xem bản mới rồi sửa tiếp.'},
}


class _XuongGia(http.server.BaseHTTPRequestHandler):
    """Máy chủ đứng thay Xưởng: ghi lại yêu cầu nhận được rồi trả lời theo kịch bản của từng phép thử."""

    def log_message(self, *a):
        pass

    def _tra(self):
        dai = int(self.headers.get('Content-Length') or 0)
        if dai:
            self.rfile.read(dai)
        self.server.nhan.append((self.command, self.path, self.headers.get('Authorization')))
        self.server.kich_ban(self)

    do_GET = do_POST = _tra


def xuong_gia(kich_ban):
    may = http.server.ThreadingHTTPServer(('127.0.0.1', 0), _XuongGia)
    may.nhan, may.kich_ban = [], kich_ban
    threading.Thread(target=may.serve_forever, daemon=True).start()
    return may


def tra_json(than, ma=200, dau=()):
    def kich_ban(h):
        h.send_response(ma)
        for ten, gia_tri in (('Content-Type', 'application/json'), ('Content-Length', str(len(than))), *dau):
            h.send_header(ten, gia_tri)
        h.end_headers()
        h.wfile.write(than)
    return kich_ban


class HardeningTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(m.app)
        m._dem.clear()
        for table in BANG:
            m.sql('DELETE FROM ' + table)
        m.dam_bao_bo(ngay=True)
        m.dam_bao_mau(ngay=True)

    def tearDown(self):
        self.client.close()

    # ----- tiện ích -----
    def answers(self):
        a = {}
        for c in m.CAU_CUA_BO[m.BO_MAC_DINH]:
            if not m.dang_hien(a, c):
                continue
            for t in c['truong']:
                if not t.get('bat_buoc'):
                    continue
                if t['kieu'] in ('chu', 'doan'):
                    v = 'Kiểm thử'
                else:
                    v = m.ten_lua_chon(t['lua_chon'][0])
                    if t['kieu'] == 'nhieu':
                        v = [v]
                a[f"{c['so']}.{t['id']}"] = v
        a['19.dia_chi'] = '0901234567'
        return a

    def image(self, color='green'):
        out = io.BytesIO()
        Image.new('RGB', (40, 60), color).save(out, format='PNG')
        return out.getvalue()

    def new(self):
        r = self.client.post('/api/phieu', json={'dong_y_luu': True})
        self.assertEqual(r.status_code, 201, r.text)
        return r.json()['id']

    def sent(self, extra=None):
        ma = self.new()
        r = self.client.post(f'/api/phieu/{ma}/gui', json={'dong_y': True, 'tra_loi': {**self.answers(), **(extra or {})}})
        self.assertEqual(r.status_code, 200, r.text)
        return ma

    def login(self, client=None):
        r = (client or self.client).post('/api/nhan-vien/dang-nhap', json={'mat_khau': 'test-password'})
        self.assertEqual(r.status_code, 200, r.text)

    def approved(self):
        """Một hồ sơ đã duyệt ở cổng 01; trả mã phiếu."""
        ma = self.sent()
        self.login()
        post = lambda viec, **than: self.client.post(f'/api/nhan-vien/ho-so/{ma}/{viec}', json=than)
        h = self.client.get(f'/api/nhan-vien/ho-so/{ma}').json()
        h = post('xac-nhan', phien_ban=h['phien_ban'], tat_ca=True, tt='xac-nhan', nguoi='Lan').json()
        c = post('gui-duyet', phien_ban=h['phien_ban'], nguoi='Lan').json()['ban_chot'][0]
        r = post('quyet-dinh', ban_chot=c['id'], bam=c['bam'], quyet_dinh='duyet', nguoi='Chị Hà', ghi_chu='')
        self.assertEqual(r.status_code, 200, r.text)
        return ma

    def waiting_for_approval(self):
        """Một hồ sơ đang chờ duyệt ở cổng 01; trả hàm gửi quyết định "duyệt" kèm mã duyệt, từ một địa chỉ mạng."""
        ma = self.sent()
        self.login()
        post = lambda viec, **than: self.client.post(f'/api/nhan-vien/ho-so/{ma}/{viec}', json=than)
        h = self.client.get(f'/api/nhan-vien/ho-so/{ma}').json()
        h = post('xac-nhan', phien_ban=h['phien_ban'], tat_ca=True, tt='xac-nhan', nguoi='Lan').json()
        c = post('gui-duyet', phien_ban=h['phien_ban'], nguoi='Lan').json()['ban_chot'][0]

        def decide(ma_duyet, dia_chi='203.0.113.7'):
            m._dem.clear()                   # như một bản máy chủ khác, hoặc máy chủ vừa khởi động lại: bộ đếm trong bộ nhớ trống
            with patch.multiple(m, SAU_PROXY=True, SO_PROXY=1):
                return self.client.post(f'/api/nhan-vien/ho-so/{ma}/quyet-dinh', headers={'x-forwarded-for': dia_chi},
                                        json={'ban_chot': c['id'], 'bam': c['bam'], 'quyet_dinh': 'duyet', 'nguoi': 'Chị Hà', 'ma_duyet': ma_duyet})
        return decide

    # ----- dữ liệu lạ của khách -----
    def test_control_characters_in_an_answer_do_not_break_the_excel_export(self):
        """Ký tự điều khiển (dán từ PDF, từ ứng dụng khác) nằm giữa câu trả lời từng làm openpyxl báo lỗi: một phiếu như vậy
        khiến mọi lần xuất Excel có phiếu đó trả lỗi 500."""
        ma = self.sent({'1.san_pham': 'Serum\x0bLam\x00 Ngọc\x1f 30 ml', '52.diem_manh': 'Thấm nhanh\x0c\nkhông nhờn\tdính'})
        da_luu = m.lay_phieu(ma)['tra_loi']
        self.assertEqual(da_luu['1.san_pham'], 'SerumLam Ngọc 30 ml')
        self.assertEqual(da_luu['52.diem_manh'], 'Thấm nhanh\nkhông nhờn\tdính')       # xuống dòng và tab là chữ bình thường
        self.login()
        r = self.client.get('/api/nhan-vien/xuat-excel')
        self.assertEqual(r.status_code, 200, r.text[:300])
        chu = ' '.join(str(o.value) for trang in load_workbook(io.BytesIO(r.content)).worksheets for dong in trang.iter_rows() for o in dong if o.value)
        self.assertIn('SerumLam Ngọc 30 ml', chu)
        # Phiếu đã lưu từ trước khi có bước lọc này vẫn xuất được: ô Excel tự bỏ ký tự không ghi được.
        self.assertEqual(m.an_toan_excel('a\x0bb\x00c'), 'abc')
        self.assertEqual(m.an_toan_excel('=1+1'), "'=1+1")

    def test_odd_json_is_refused_and_never_a_server_error(self):
        ma = self.new()
        r = self.client.put(f'/api/phieu/{ma}', json={'tra_loi': {'_bo': [], '1.san_pham': 'Trà'}})
        self.assertEqual(r.status_code, 200, r.text)                     # "_bo" sai kiểu: coi như chưa chọn loại video
        self.assertEqual(m.lay_phieu(ma)['tra_loi'], {'1.san_pham': 'Trà'})
        r = self.client.put(f'/api/phieu/{ma}', json={'tra_loi': {'_bo': {'a': 1}}})
        self.assertEqual(r.status_code, 200, r.text)
        sau = b'{"tra_loi":' + b'[' * 60_000 + b']' * 60_000 + b'}'       # lồng rất sâu: json báo RecursionError
        r = self.client.put(f'/api/phieu/{ma}', content=sau, headers={'Content-Type': 'application/json'})
        self.assertEqual((r.status_code, r.json()['loi']['ma']), (400, 'SAI_DU_LIEU'))

    def test_a_strange_session_cookie_is_simply_not_signed_in(self):
        """"²".isdigit() là True nhưng int("²") báo lỗi; hmac.compare_digest không nhận chuỗi có dấu. Cả hai từng thành lỗi 500.
        Hạn quá 4300 chữ số: int() của Python 3.11 cũng báo lỗi."""
        for gia_tri in ('²', '²³.abc', '9999999999.chữ-ký-có-dấu', '9999999999.', '.', '',
                        '²³.ab.abc', '9999999999.ab.chữ-ký-có-dấu', '9999999999.mã.abc', '9999999999..', '..', '9' * 5000 + '.ab.cd'):
            try:                         # máy chủ đọc tiêu đề theo latin-1, nên "²" phải đi đúng một byte 0xB2 như kẻ thử gửi
                tho = f'{m.TEN_COOKIE}={gia_tri}'.encode('latin-1')
            except UnicodeEncodeError:
                tho = f'{m.TEN_COOKIE}={gia_tri}'.encode('utf-8')
            with TestClient(m.app) as khach:
                r = khach.get('/api/nhan-vien/phieu', headers=[(b'cookie', tho)])
                self.assertEqual(r.status_code, 401, (gia_tri, r.text[:200]))

    # ----- giới hạn -----
    def test_a_correct_password_is_not_counted_as_a_wrong_guess(self):
        """Một văn phòng dùng chung địa chỉ mạng: nhiều người đăng nhập đúng liên tiếp không bị báo "nhập sai quá nhiều lần"."""
        for _ in range(m.SAI_MOT_MAY + 4):
            with TestClient(m.app) as nguoi:
                self.login(nguoi)
        # Đoán sai vẫn bị chặn như trước.
        for _ in range(m.SAI_MOT_MAY):
            self.assertEqual(self.client.post('/api/nhan-vien/dang-nhap', json={'mat_khau': 'sai'}).status_code, 401)
        r = self.client.post('/api/nhan-vien/dang-nhap', json={'mat_khau': 'test-password'})
        self.assertEqual((r.status_code, r.json()['loi']['ma']), (429, 'QUA_NHIEU'))

    def test_wrong_approver_codes_are_counted_in_the_database(self):
        """Mã duyệt sai từng chỉ đếm trong bộ nhớ của từng bản máy chủ: Cloud Run chạy nhiều bản thì số lần đoán nhân lên, máy chủ
        khởi động lại thì đếm lại từ đầu. Nay đếm trong cơ sở dữ liệu: bộ nhớ trống (bản máy chủ khác) vẫn bị chặn."""
        self.addCleanup(m.sql, 'DELETE FROM nhap_ma_duyet')
        with patch.object(m, 'MA_DUYET', 'ma-duyet-rieng'), patch('may_chu.asyncio.sleep', new=AsyncMock()):
            decide = self.waiting_for_approval()
            for _ in range(m.MA_DUYET_SAI_MOT_MAY):
                r = decide('sai')
                self.assertEqual((r.status_code, r.json()['loi']['ma']), (403, 'SAI_MA_DUYET'))
            r = decide('ma-duyet-rieng')                 # mã đúng cũng phải chờ, không thì cứ đoán tới khi trúng
            self.assertEqual((r.status_code, r.json()['loi']),
                             (429, {'ma': 'QUA_NHIEU', 'thong_bao': 'Nhập sai mã duyệt quá nhiều lần. Hãy thử lại sau 15 phút.'}))
            r = decide('ma-duyet-rieng', '198.51.100.4')   # địa chỉ khác không bị chặn
            self.assertEqual((r.status_code, r.json()['trang_thai']), (200, 'da-duyet'), r.text)
        dong = m.sql('SELECT ip_bam, thanh_cong FROM nhap_ma_duyet', lay='tat')
        self.assertEqual(sorted(d[1] for d in dong), [0] * m.MA_DUYET_SAI_MOT_MAY + [1])
        self.assertEqual({d[0] for d in dong}, {m.bam_ip('203.0.113.7'), m.bam_ip('198.51.100.4')})   # chỉ lưu mã băm của địa chỉ

    def test_approver_code_guesses_from_many_addresses_share_one_limit(self):
        self.addCleanup(m.sql, 'DELETE FROM nhap_ma_duyet')
        with patch.multiple(m, MA_DUYET='ma-duyet-rieng', MA_DUYET_SAI_TAT_CA=3), patch('may_chu.asyncio.sleep', new=AsyncMock()):
            decide = self.waiting_for_approval()
            self.assertEqual([decide('sai', f'203.0.113.{i}').status_code for i in (1, 2, 3)], [403] * 3)
            r = decide('ma-duyet-rieng', '198.51.100.4')   # địa chỉ này chưa sai lần nào, nhưng cả trang đã sai quá nhiều
            self.assertEqual((r.status_code, r.json()['loi']['ma']), (429, 'QUA_NHIEU'))
            m.sql("UPDATE nhap_ma_duyet SET luc='2020-01-01 00:00:00'")       # lần sai cũ hơn 15 phút không tính
            self.assertEqual(decide('ma-duyet-rieng', '198.51.100.4').status_code, 200)

    def test_a_correct_approver_code_is_not_counted_as_a_wrong_guess(self):
        """Như mật khẩu: nhập đúng mã nhiều lần không bị chặn, và nhập đúng thì các lần gõ sai trước đó của địa chỉ này thôi tính
        (văn phòng dùng chung một địa chỉ). Các lần sai ấy vẫn nằm trong nhật ký và vẫn tính cho giới hạn chung của cả trang."""
        self.addCleanup(m.sql, 'DELETE FROM nhap_ma_duyet')
        with patch.multiple(m, MA_DUYET='ma-duyet-rieng', MA_DUYET_SAI_MOT_MAY=3), patch('may_chu.asyncio.sleep', new=AsyncMock()):
            decide = self.waiting_for_approval()
            self.assertEqual([decide('sai').status_code for _ in range(2)], [403, 403])
            self.assertEqual(decide('ma-duyet-rieng').status_code, 200)
            # Đúng mã nhưng bản đã có quyết định: qua được bước mã duyệt (409, không phải 429) dù quá số lần cho phép.
            self.assertEqual([decide('ma-duyet-rieng').status_code for _ in range(4)], [409] * 4)
            self.assertEqual([decide('sai').status_code for _ in range(4)], [403] * 3 + [429])
            with patch.object(m, 'MA_DUYET_SAI_TAT_CA', 5):
                self.assertEqual(decide('sai', '198.51.100.4').status_code, 429)
        dem = dict(m.sql('SELECT thanh_cong, COUNT(*) FROM nhap_ma_duyet GROUP BY thanh_cong', lay='tat'))
        self.assertEqual(dem, {0: 5, 1: 5})

    def test_the_picture_limit_is_checked_before_the_picture_is_decoded(self):
        ma = self.new()
        giai_ma = []
        that = m.chuan_hoa_anh
        def dem(du_lieu):
            giai_ma.append(len(du_lieu))
            return that(du_lieu)
        with patch.object(m, 'chuan_hoa_anh', dem):
            for mau in ('green', 'red', 'blue', 'yellow', 'purple', 'orange', 'pink', 'brown')[:m.ANH_TOI_DA]:
                r = self.client.post(f'/api/phieu/{ma}/anh', files={'anh': (f'{mau}.png', self.image(mau), 'image/png')})
                self.assertEqual(r.status_code, 201, r.text)
            self.assertEqual(len(giai_ma), m.ANH_TOI_DA)
            r = self.client.post(f'/api/phieu/{ma}/anh', files={'anh': ('them.png', self.image('white'), 'image/png')})
            self.assertEqual((r.status_code, r.json()['loi']['ma']), (400, 'DU_ANH'))
            self.assertEqual(len(giai_ma), m.ANH_TOI_DA)                 # ảnh thừa bị từ chối trước khi tốn CPU giải mã
            # ô logo có giới hạn riêng nên vẫn nhận
            r = self.client.post(f'/api/phieu/{ma}/anh', files={'anh': ('logo.png', self.image('black'), 'image/png')}, data={'vai_tro': 'logo'})
            self.assertEqual(r.status_code, 201, r.text)
            r = self.client.post(f'/api/phieu/{ma}/anh', files={'anh': ('logo2.png', self.image('black'), 'image/png')}, data={'vai_tro': 'logo'})
            self.assertEqual((r.status_code, r.json()['loi']['ma']), (400, 'DU_LOGO'))
            self.assertEqual(len(giai_ma), m.ANH_TOI_DA + 1)

    def test_picture_uploads_are_limited_per_address(self):
        ma = self.new()
        with patch.object(m, 'ANH_MOI_GIO', 5):
            ket_qua = []
            for i in range(7):
                r = self.client.post(f'/api/phieu/{ma}/anh', files={'anh': (f'{i}.png', self.image(), 'image/png')})
                ket_qua.append(r.status_code)
                anh = (r.json().get('anh') or [{}])[0].get('id')
                if anh:
                    self.client.delete(f'/api/phieu/{ma}/anh/{anh}')
        self.assertEqual(ket_qua, [201] * 5 + [429] * 2)

    def test_the_client_address_can_be_read_from_the_hop_the_proxy_appended(self):
        """Proxy nối địa chỉ thật vào CUỐI X-Forwarded-For (Cloud Run): phần đầu do khách tự đặt nên không tin được."""
        class YeuCau:
            def __init__(self, dau):
                self.headers, self.client = Headers(headers=dau), type('C', (), {'host': '10.0.0.9'})()
        gia = YeuCau({'x-forwarded-for': '192.0.2.4, 198.51.100.8, 203.0.113.7'})
        with patch.multiple(m, SAU_PROXY=True, SO_PROXY=0):
            self.assertEqual(m.dia_chi_khach(gia), '192.0.2.4')          # như trước: phần tử đầu (proxy ghi đè cả tiêu đề)
        with patch.multiple(m, SAU_PROXY=True, SO_PROXY=1):
            self.assertEqual(m.dia_chi_khach(gia), '203.0.113.7')
            self.assertEqual(m.dia_chi_khach(YeuCau({'x-forwarded-for': '203.0.113.7'})), '203.0.113.7')
            self.assertEqual(m.dia_chi_khach(YeuCau({})), '10.0.0.9')
        with patch.multiple(m, SAU_PROXY=True, SO_PROXY=2):
            self.assertEqual(m.dia_chi_khach(gia), '198.51.100.8')
            self.assertEqual(m.dia_chi_khach(YeuCau({'x-forwarded-for': '203.0.113.7'})), '203.0.113.7')   # thiếu chặng: lấy phần tử đầu
        with patch.multiple(m, SAU_PROXY=False, SO_PROXY=1):
            self.assertEqual(m.dia_chi_khach(gia), '10.0.0.9')

    def test_qr_images_are_limited_per_address(self):
        """Mỗi lần gọi, máy chủ vẽ lại ảnh mã QR; bản in 2480 × 3100 (?co=in) nặng nhất nên có giới hạn riêng, nhỏ hơn."""
        ve = []

        def png(url, co, **chu):
            ve.append(co)
            return b'png'
        with patch.object(m.the_qr, 'png', png), patch.multiple(m, QR_IN_MOI_GIO=2, QR_MOI_GIO=3, SAU_PROXY=True, SO_PROXY=1):
            lay = lambda duong, dia_chi='203.0.113.7': self.client.get(duong, headers={'x-forwarded-for': dia_chi})
            r = [lay('/ma-qr.png?tai=1&co=in') for _ in range(3)]
            self.assertEqual([x.status_code for x in r], [200, 200, 429])
            self.assertEqual(r[2].json()['loi']['ma'], 'QUA_NHIEU')
            self.assertEqual(ve, ['in', 'in'])                              # lần bị chặn không vẽ ảnh
            self.assertEqual(r[0].headers['cache-control'], 'public, max-age=3600')
            self.assertNotIn('public', r[2].headers['cache-control'])      # câu báo lỗi không được giữ lại như ảnh
            self.assertEqual(lay('/ma-qr.png?co=in', '198.51.100.4').status_code, 200)   # địa chỉ khác không bị chặn
            # Bản gửi Zalo và SVG tính riêng với bản in.
            self.assertEqual([lay(d).status_code for d in ('/ma-qr.png', '/ma-qr.svg', '/ma-qr.png?loai=su-kien', '/ma-qr.svg')],
                             [200, 200, 200, 429])
        self.assertGreaterEqual(m.QR_IN_MOI_GIO, 20)                       # nhân viên dùng bình thường không chạm tới
        self.assertGreaterEqual(m.QR_MOI_GIO, 200)

    def raw_cover_upload(self, khuc, dai=None):
        """Gọi thẳng ứng dụng như một máy gửi ảnh bìa theo từng khúc: TestClient đọc hết thân rồi mới gửi một lần, nên không thử
        được việc máy chủ ngừng đọc giữa chừng. Trả (mã trạng thái, thân trả lời, số khúc máy chủ đã đọc)."""
        self.login()
        dau = [(b'host', b'testserver'), (b'content-type', b'multipart/form-data; boundary=ranh-gioi'),
               (b'cookie', f'{m.TEN_COOKIE}={self.client.cookies.get(m.TEN_COOKIE)}'.encode())]
        if dai is not None:
            dau.append((b'content-length', str(dai).encode()))
        scope = {'type': 'http', 'asgi': {'version': '3.0'}, 'http_version': '1.1', 'method': 'POST', 'scheme': 'http',
                 'path': '/api/nhan-vien/mau/anh', 'raw_path': b'/api/nhan-vien/mau/anh', 'query_string': b'ma=ST900',
                 'root_path': '', 'headers': dau, 'client': ('203.0.113.7', 50000), 'server': ('testserver', 80)}
        da_doc, ra = [], {'than': b''}

        async def nhan():
            if len(da_doc) == len(khuc):
                return {'type': 'http.disconnect'}
            da_doc.append(khuc[len(da_doc)])
            return {'type': 'http.request', 'body': da_doc[-1], 'more_body': len(da_doc) < len(khuc)}

        async def gui(tin):
            if tin['type'] == 'http.response.start':
                ra['trang_thai'] = tin['status']
            elif tin['type'] == 'http.response.body':
                ra['than'] += tin.get('body', b'')
        asyncio.run(m.app(scope, nhan, gui))
        return ra['trang_thai'], json.loads(ra['than']), len(da_doc)

    def test_an_oversized_cover_picture_is_refused_before_it_is_read(self):
        """Ảnh bìa nhân viên tải lên: thân yêu cầu từng được đọc hết dù lớn bao nhiêu (bộ phân tích chép vào tệp tạm, trên Cloud Run
        nằm trong bộ nhớ). Nay báo quá nặng theo Content-Length mà không đọc thân; gửi từng khúc không kèm độ dài thì ngừng đọc
        ngay khi vượt mức. Không giải mã ảnh nào."""
        mo_dau = (b'--ranh-gioi\r\nContent-Disposition: form-data; name="anh"; filename="a.jpg"\r\n'
                  b'Content-Type: image/jpeg\r\n\r\n')
        khuc = [mo_dau] + [b'\xff' * 16_384] * 100                     # 1,6 MB, từng khúc 16 KB
        giai_ma = []
        with patch.object(m, 'THAN_ANH_TOI_DA', 50_000), patch.object(m, 'lam_anh_mau', giai_ma.append):
            for dai in (sum(map(len, khuc)), '9' * 5000):                # độ dài quá mức, hoặc dài tới mức int() báo lỗi
                trang_thai, than, so_khuc = self.raw_cover_upload(khuc, dai)
                self.assertEqual((trang_thai, than['loi'], so_khuc),
                                 (413, {'ma': 'ANH_QUA_NANG', 'thong_bao': f'Ảnh nặng quá {m.MB_ANH} MB.'}, 0))
            trang_thai, than, so_khuc = self.raw_cover_upload(khuc)
            self.assertEqual((trang_thai, than['loi']['ma']), (413, 'ANH_QUA_NANG'))
            self.assertEqual(so_khuc, 5)                                    # mở đầu và 4 khúc: vừa vượt 50 000 byte là dừng
            r = self.client.post('/api/nhan-vien/mau/anh?ma=ST900', files={'anh': ('a.jpg', b'\xff' * 60_000, 'image/jpeg')})
            self.assertEqual((r.status_code, r.json()['loi']['ma']), (413, 'ANH_QUA_NANG'))
        self.assertEqual(giai_ma, [])
        self.assertEqual(m.sql('SELECT COUNT(*) FROM anh_mau', lay='mot')[0], 0)

    # ----- ô bẫy máy tự động -----
    def quick(self, **them):
        return {'san_pham': 'Trà sen', 'lien_he': '0901 234 567', 'kenh': 'Zalo', 'ma_gui': 'a' * 48, 'dong_y': True, **them}

    def test_a_filled_trap_sent_too_fast_is_dropped_on_both_forms(self):
        """Ô bẫy có chữ VÀ trang báo gửi chưa tới GIAY_GUI_NHANH giây sau khi mở: máy tự động. Trả lời như đã nhận, nhưng không
        lưu, không ghi lịch sử. Một dấu hiệu thì chưa đủ: gửi nhanh mà ô bẫy trống vẫn được nhận như thường."""
        r = self.client.post('/api/tu-van', json=self.quick(trang_web='https://quang-cao.example', giay_tren_trang=1))
        self.assertEqual((r.status_code, r.json()), (201, {'da_gui': True}))
        self.assertIsNone(m.lay_phieu('tv_' + 'a' * 48))
        ma = self.new()
        r = self.client.post(f'/api/phieu/{ma}/gui', json={'dong_y': True, 'tra_loi': self.answers(), 'trang_web': 'x', 'giay_tren_trang': 0})
        self.assertEqual((r.status_code, r.json()), (200, {'da_gui': True, 'tom_tat': []}))
        self.assertIsNone(m.lay_phieu(ma)['gui_luc'])
        r = self.client.post('/api/tu-van', json=self.quick(ma_gui='b' * 48, trang_web='', giay_tren_trang=0))
        self.assertEqual(r.status_code, 201, r.text)
        self.assertIsNotNone(m.lay_phieu('tv_' + 'b' * 48))
        r = self.client.post(f'/api/phieu/{ma}/gui', json={'dong_y': True, 'tra_loi': self.answers(), 'trang_web': '', 'giay_tren_trang': 0})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertIsNotNone(m.lay_phieu(ma)['gui_luc'])
        self.assertEqual(m.sql('SELECT COUNT(*) FROM lich_su_phieu', lay='mot')[0], 0)

    def test_a_filled_trap_alone_keeps_the_request_and_flags_it_for_staff(self):
        """Trình duyệt, trình quản lý mật khẩu có thể tự điền ô ẩn: ô bẫy có chữ mà gửi chậm như người thật (hoặc trang cũ chưa
        báo số giây) thì vẫn nhận yêu cầu, chỉ ghi lịch sử "nghi-may" để nhân viên xem lại. Chữ trong ô bẫy không được lưu."""
        bay = 'ten-dang-nhap@example.test'
        for so, giay in enumerate((45, None, True, '1', -2), 1):       # trang cũ không gửi số giây; giá trị lạ không tính là nhanh
            ma_gui = str(so) * 48
            du = self.quick(ma_gui=ma_gui, trang_web=bay, **({} if giay is None else {'giay_tren_trang': giay}))
            r = self.client.post('/api/tu-van', json=du)
            self.assertEqual((r.status_code, r.json()), (201, {'da_gui': True}), giay)
            self.assertEqual([(x['viec'], x['ten_viec'], x['ghi_chu']) for x in m.lich_su_cua(['tv_' + ma_gui])['tv_' + ma_gui]],
                             [('nghi-may', m.VIEC_PHIEU['nghi-may'], m.GHI_CHU_NGHI_MAY)], giay)
        r = self.client.post('/api/tu-van', json=self.quick(ma_gui='1' * 48, trang_web=bay, giay_tren_trang=45))
        self.assertEqual(r.status_code, 200, r.text)                       # gửi lại đúng yêu cầu ấy: không thêm dòng cảnh báo
        self.assertEqual(len(m.lich_su_cua(['tv_' + '1' * 48])['tv_' + '1' * 48]), 1)
        ma = self.new()
        r = self.client.post(f'/api/phieu/{ma}/gui', json={'dong_y': True, 'tra_loi': self.answers(), 'trang_web': bay,
                                                           'giay_tren_trang': 600, 'tu_van': '1' * 48})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertTrue(r.json()['tom_tat'])
        self.assertIsNotNone(m.lay_phieu(ma)['gui_luc'])
        # Phiếu chi tiết gộp yêu cầu tư vấn nhanh cùng số điện thoại: cảnh báo của cả hai theo về một phiếu, nhân viên thấy.
        self.assertEqual([x['viec'] for x in m.lich_su_cua([ma])[ma]], ['nghi-may', 'nghi-may'])
        self.login()
        p = next(p for p in self.client.get('/api/nhan-vien/phieu').json()['phieu'] if p['id'] == ma)
        self.assertEqual([x['ten_viec'] for x in p['lich_su']], [m.VIEC_PHIEU['nghi-may']] * 2)
        for bang, cot in (('phieu', 'tra_loi'), ('lich_su_phieu', 'ghi_chu')):
            self.assertNotIn(bay, str(m.sql(f'SELECT {cot} FROM {bang}', lay='tat')))

    def test_the_trap_fields_give_autofill_nothing_to_recognise(self):
        """Ô bẫy từng có nhãn "Trang web" (bản dịch "Website") và mã trang-web: trình duyệt, trình quản lý mật khẩu nhận ra là ô
        địa chỉ trang web và tự điền. Nay không nhãn, tên không mang nghĩa, vẫn ở ngoài màn hình (không display:none)."""
        trang = self.client.get('/').text
        o_bay = re.findall(r'<label class="an-di" aria-hidden="true">(<input [^>]*>)</label>', trang)
        self.assertEqual(len(o_bay), 2, o_bay)
        for the in o_bay:
            for thuoc_tinh in ('type="text"', 'tabindex="-1"', 'autocomplete="off"', 'data-lpignore="true"',
                               'data-1p-ignore="true"', 'data-bwignore="true"', 'data-form-type="other"'):
                self.assertIn(thuoc_tinh, the)
            ten = re.search(r' id="([^"]+)"', the).group(1)
            self.assertIn(f' name="{ten}"', the)
            self.assertNotRegex(ten, r'web|url|site|mail|name|ten|phone|dien|dia')
        css = (m.WEB / 'style.css').read_text(encoding='utf-8')
        self.assertRegex(css, r'\.an-di \{ position: absolute; left: -9999px;')
        app = (m.WEB / 'app.js').read_text(encoding='utf-8')
        self.assertNotIn('"Trang web"', app)
        for ten in ('o-bay', 'tv-o-bay'):                                   # ô app.js đọc phải có trong trang
            self.assertIn(f' id="{ten}"', trang)
            self.assertIn(f'$("{ten}")?.value', app)
        self.assertEqual(app.count('giay_tren_trang: Math.floor(performance.now() / 1000)'), 2)   # phiếu chi tiết và tư vấn nhanh
        # app.js bản trước 05/12/2026 đọc $("trang-web").value, $("tv-trang-web").value: trang mới giữ hai ô ẩn (trình duyệt
        # không tự điền ô ẩn) để một lần tải trang lúc đang chuyển bản (trang mới, app.js cũ) không lỗi khi gửi phiếu, tư vấn nhanh.
        for ten in ('trang-web', 'tv-trang-web'):
            self.assertEqual(trang.count(f' id="{ten}"'), 1)
            self.assertIn(f'<input type="hidden" id="{ten}" value="">', trang)
            self.assertNotIn(f'"{ten}"', app)

    # ----- đăng xuất, dọn nhật ký -----
    def test_signing_out_revokes_the_session_on_the_server(self):
        """Đăng xuất từng chỉ xóa cookie trên máy: ai đã chép được cookie vẫn vào được trang nhân viên tới khi cookie hết hạn."""
        with TestClient(m.app) as may_a, TestClient(m.app) as may_b, TestClient(m.app) as ke_chep:
            self.login(may_a)
            self.login(may_b)                                     # cùng một giây với máy A vẫn là một phiên khác
            cookie = may_a.cookies.get(m.TEN_COOKIE)
            self.assertNotEqual(cookie, may_b.cookies.get(m.TEN_COOKIE))
            ban_chep = {'cookie': f'{m.TEN_COOKIE}={cookie}'}
            self.assertEqual(ke_chep.get('/api/nhan-vien/phieu', headers=ban_chep).status_code, 200)
            self.assertEqual(may_a.post('/api/nhan-vien/dang-xuat', json={}).json(), {'da_dang_xuat': True})
            self.assertIsNone(may_a.cookies.get(m.TEN_COOKIE))
            self.assertEqual(ke_chep.get('/api/nhan-vien/phieu', headers=ban_chep).status_code, 401)
            self.assertEqual(ke_chep.get('/api/nhan-vien/bao-mat', headers=ban_chep).status_code, 401)
            self.assertEqual(may_b.get('/api/nhan-vien/phieu').status_code, 200)             # phiên khác vẫn dùng được
            self.login(may_a)                                     # đăng nhập lại ngay: phiên mới, không dính phiên đã thu hồi
            self.assertEqual(may_a.get('/api/nhan-vien/phieu').status_code, 200)
            # Đăng xuất lại bằng bản chép, hay bằng cookie bịa: không thêm dòng nào
            self.assertEqual(ke_chep.post('/api/nhan-vien/dang-xuat', json={}, headers=ban_chep).status_code, 200)
            bia = {'cookie': f'{m.TEN_COOKIE}=9999999999.{"a" * 16}.{"0" * 64}'}
            self.assertEqual(ke_chep.post('/api/nhan-vien/dang-xuat', json={}, headers=bia).status_code, 200)
        dong = m.sql('SELECT bam, het_han FROM phien_thu_hoi', lay='tat')
        self.assertEqual([d[0] for d in dong], [m.bam_phien(cookie)])
        self.assertNotIn(cookie.split('.')[-1], str(dong))                  # không lưu cookie, chỉ lưu mã băm
        self.assertGreater(dong[0][1], m.bay_gio())                            # giữ tới khi cookie hết hạn

    def test_old_approver_code_entries_and_expired_sign_outs_are_purged(self):
        """Nhật ký nhập mã duyệt giữ 90 ngày như nhật ký đăng nhập; phiên đã đăng xuất chỉ cần nhớ tới khi cookie hết hạn."""
        self.addCleanup(m.sql, 'DELETE FROM nhap_ma_duyet')
        them = 'INSERT INTO nhap_ma_duyet (id, luc, ip_bam, thanh_cong) VALUES (?,?,?,?)'
        m.sql(them, ('1', '2020-01-01 00:00:00', 'cu', 0))
        m.sql(them, ('2', m.bay_gio(), 'moi', 0))
        with TestClient(m.app) as may:
            self.login(may)
            con_han = m.bam_phien(may.cookies.get(m.TEN_COOKIE))
            self.assertEqual(may.post('/api/nhan-vien/dang-xuat', json={}).status_code, 200)
        m.sql('INSERT INTO phien_thu_hoi (bam, het_han, luc) VALUES (?,?,?)', ('het-han', '2020-01-01 12:00:00', '2020-01-01 00:00:00'))
        m._lan_don[0] = 0
        m.don_thung_rac()
        self.assertEqual(m.sql('SELECT ip_bam FROM nhap_ma_duyet', lay='tat'), [('moi',)])
        self.assertEqual(m.sql('SELECT bam FROM phien_thu_hoi', lay='tat'), [(con_han,)])     # cookie còn hạn: vẫn phải chặn

    def test_signing_out_clears_this_device_even_when_the_server_cannot_record_it(self):
        """Cơ sở dữ liệu lỗi đúng lúc đăng xuất: trước đây báo lỗi 500 và giữ nguyên cookie, máy dùng chung vẫn đăng nhập. Nay thử
        ghi lại một lần, vẫn lỗi thì vẫn xóa cookie ở máy này và báo rõ máy chủ chưa thu hồi được phiên (503 CHUA_THU_HOI); chỉ in
        tên lỗi, không in cookie. Lời báo nói đúng cách thu hồi: bản chép của cookie vẫn dùng được tới hạn, đăng nhập rồi đăng xuất
        lại không thu hồi được nó (mỗi lần đăng nhập là một phiên mới), đổi ADMIN_PASSWORD thì được. Lời báo cũ khuyên đăng nhập
        rồi đăng xuất lại: làm theo thì bản chép vẫn vào được."""
        loi = io.StringIO()
        with TestClient(m.app) as may, TestClient(m.app) as ke_chep:
            self.login(may)
            cookie = may.cookies.get(m.TEN_COOKIE)
            ban_chep = {'cookie': f'{m.TEN_COOKIE}={cookie}'}
            with patch.object(m, 'thu_hoi_phien', side_effect=sqlite3.OperationalError(cookie)) as ghi, redirect_stderr(loi):
                r = may.post('/api/nhan-vien/dang-xuat', json={})
            self.assertEqual(ghi.call_count, 2)
            self.assertEqual((r.status_code, r.json()['loi']['ma']), (503, 'CHUA_THU_HOI'))
            bao = r.json()['loi']['thong_bao']
            han = datetime.fromtimestamp(m.han_phien(cookie), m.GIO_VN).strftime('%H:%M ngày %d/%m/%Y')
            for y in (f'vẫn dùng được tới {han} (giờ Việt Nam)', 'Đăng nhập rồi đăng xuất lại không thu hồi được', 'đổi ADMIN_PASSWORD'):
                self.assertIn(y, bao)
            self.assertIn('Max-Age=0', r.headers['set-cookie'])
            self.assertIsNone(may.cookies.get(m.TEN_COOKIE))
            self.assertEqual(may.get('/api/nhan-vien/phieu').status_code, 401)
            self.assertEqual(m.sql('SELECT COUNT(*) FROM phien_thu_hoi', lay='mot')[0], 0)
            # Đúng như lời báo: bản chép còn vào được, đăng nhập rồi đăng xuất lại không đổi điều đó, đổi mật khẩu thì chặn được.
            self.assertEqual(ke_chep.get('/api/nhan-vien/phieu', headers=ban_chep).status_code, 200)
            self.login(may)
            self.assertEqual(may.post('/api/nhan-vien/dang-xuat', json={}).status_code, 200)
            self.assertEqual(ke_chep.get('/api/nhan-vien/phieu', headers=ban_chep).status_code, 200)
            with patch.object(m, 'MAT_KHAU_NHAN_VIEN', m.MAT_KHAU_NHAN_VIEN + '-moi'):
                self.assertEqual(ke_chep.get('/api/nhan-vien/phieu', headers=ban_chep).status_code, 401)
        self.assertIn('OperationalError', loi.getvalue())
        self.assertNotIn(cookie, loi.getvalue())
        self.assertNotIn(m.bam_phien(cookie), [d[0] for d in m.sql('SELECT bam FROM phien_thu_hoi', lay='tat')])
        # Trang nhân viên tải lại (khung đăng nhập) rồi mới báo lỗi, ở khung đăng nhập hoặc trên danh sách nếu chưa đăng xuất được;
        # mất mạng thì danh sách đã ghi đúng câu đó nên không báo lần hai.
        js = (m.WEB / 'nhan-vien.js').read_text(encoding='utf-8')
        self.assertIn('try { await goi("/api/nhan-vien/dang-xuat", { method: "POST", body: "{}" }); } catch (e) { loi = e.message; }', js)
        self.assertIn('if (loi) { if ($("bang").hidden) { $("loi-dang-nhap").textContent = loi;', js)
        self.assertIn('const daBao = !$("loi-tai").hidden && $("loi-tai").textContent === loi;', js)
        self.assertIn('else if (!daBao) bao(loi, true);', js)
        nut = js[js.index('$("dang-xuat").addEventListener'):]
        nut = nut[:nut.index('\n  });')]
        self.assertLess(nut.index('await tai();'), nut.index('const daBao'))          # tải lại trước, rồi mới báo
        self.assertLess(nut.index('await tai();'), nut.index('if (loi) {'))
        # Lời báo nằm ở thẻ danh sách: đang ở thẻ khác thì mở thẻ danh sách trước khi báo.
        self.assertIn('if (loi && !$("bang").hidden && $("khu-phieu").hidden) moThe(cacThe.find(b => b.getAttribute("aria-controls") === "khu-phieu"));', js)
        trang = (m.WEB / 'nhan-vien.html').read_text(encoding='utf-8')
        khu, sau = trang.index('<div id="khu-phieu"'), trang.index('<div id="khu-cau-hoi"')
        self.assertTrue(khu < trang.index('id="loi-tai"') < sau and khu < trang.index('id="nv-bao"') < sau)

    def test_signing_out_retries_once_when_the_database_hiccups(self):
        """Lỗi cơ sở dữ liệu thoáng qua đúng lúc đăng xuất: lần ghi thứ hai được thì phiên vẫn bị thu hồi như thường (200), bản
        chép của cookie không vào được nữa."""
        ghi_that = m.thu_hoi_phien
        lan = []

        def chap_chon(*a):
            lan.append(a)
            if len(lan) == 1:
                raise sqlite3.OperationalError('database is locked')
            return ghi_that(*a)
        with TestClient(m.app) as may, TestClient(m.app) as ke_chep:
            self.login(may)
            ban_chep = {'cookie': f'{m.TEN_COOKIE}={may.cookies.get(m.TEN_COOKIE)}'}
            with patch.object(m, 'thu_hoi_phien', side_effect=chap_chon):
                r = may.post('/api/nhan-vien/dang-xuat', json={})
            self.assertEqual((r.status_code, r.json(), len(lan)), (200, {'da_dang_xuat': True}, 2))
            self.assertEqual(ke_chep.get('/api/nhan-vien/phieu', headers=ban_chep).status_code, 401)

    def test_a_changed_or_expired_session_cookie_is_refused_and_never_recorded(self):
        """Đổi phần mã phiên giữa cookie (giữ chữ ký) hay dùng cookie đúng chữ ký nhưng đã hết hạn: không vào được, và đăng xuất
        bằng cookie đó không ghi dòng nào (không thu hồi được phiên thật của người khác, không làm phình bảng)."""
        with TestClient(m.app) as may, TestClient(m.app) as ke_doi:
            self.login(may)
            han, ma, chu_ky = may.cookies.get(m.TEN_COOKIE).split('.')
            doi = {'cookie': f'{m.TEN_COOKIE}={han}.{"e" * 16 if ma != "e" * 16 else "f" * 16}.{chu_ky}'}
            self.assertEqual(ke_doi.get('/api/nhan-vien/phieu', headers=doi).status_code, 401)
            self.assertEqual(ke_doi.post('/api/nhan-vien/dang-xuat', json={}, headers=doi).status_code, 200)
            self.assertEqual(may.get('/api/nhan-vien/phieu').status_code, 200)
            self.assertEqual(m.sql('SELECT COUNT(*) FROM phien_thu_hoi', lay='mot')[0], 0)
            self.assertEqual(may.post('/api/nhan-vien/dang-xuat', json={}).status_code, 200)
            self.assertEqual(ke_doi.get('/api/nhan-vien/phieu', headers=doi).status_code, 401)
            het = int(time.time()) - 5
            cu = {'cookie': f'{m.TEN_COOKIE}={het}.{"a" * 16}.{m.ky(het, "a" * 16)}'}
            self.assertEqual(ke_doi.get('/api/nhan-vien/phieu', headers=cu).status_code, 401)
            self.assertEqual(ke_doi.post('/api/nhan-vien/dang-xuat', json={}, headers=cu).status_code, 200)
        self.assertEqual(m.sql('SELECT COUNT(*) FROM phien_thu_hoi', lay='mot')[0], 1)           # chỉ phiên thật đã đăng xuất

    def test_a_second_x_forwarded_for_line_is_read_too(self):
        """Khách tự gửi X-Forwarded-For: Cloud Run nối địa chỉ thật vào dòng tiêu đề cuối nhưng Starlette chỉ đọc dòng đầu (do khách
        đặt), nên ai cũng đổi được địa chỉ để né giới hạn đoán mật khẩu. Nhiều dòng là một danh sách (RFC 9110 mục 5.3)."""
        with patch.multiple(m, SAU_PROXY=True, SO_PROXY=1):
            hai_dong = Request({**pham_vi(), 'headers': [(b'x-forwarded-for', b'198.51.100.23, 198.51.100.24'),
                                                         (b'x-forwarded-for', b'203.0.113.7')]})
            self.assertEqual(m.dia_chi_khach(hai_dong), '203.0.113.7')
            with patch('may_chu.asyncio.sleep', new=AsyncMock()):
                ket_qua = [self.client.post('/api/nhan-vien/dang-nhap', json={'mat_khau': 'sai'},
                                            headers=[('x-forwarded-for', f'198.51.100.{i}'), ('x-forwarded-for', '203.0.113.7')]).status_code
                           for i in range(m.SAI_MOT_MAY + 1)]
        self.assertEqual(ket_qua, [401] * m.SAI_MOT_MAY + [429])

    def test_wrong_approver_codes_older_than_15_minutes_no_longer_count(self):
        self.addCleanup(m.sql, 'DELETE FROM nhap_ma_duyet')
        with patch.object(m, 'MA_DUYET', 'ma-duyet-rieng'), patch('may_chu.asyncio.sleep', new=AsyncMock()):
            decide = self.waiting_for_approval()
            self.assertEqual([decide('sai').status_code for _ in range(m.MA_DUYET_SAI_MOT_MAY + 1)],
                             [403] * m.MA_DUYET_SAI_MOT_MAY + [429])
            self.assertEqual(m.sql('SELECT COUNT(*) FROM nhap_ma_duyet', lay='mot')[0], m.MA_DUYET_SAI_MOT_MAY)   # bị chặn: không ghi
            m.sql("UPDATE nhap_ma_duyet SET luc='2020-01-01 00:00:00'")
            r = decide('ma-duyet-rieng')
            self.assertEqual((r.status_code, r.json()['trang_thai']), (200, 'da-duyet'), r.text)

    def test_on_postgresql_an_approver_code_is_checked_under_its_own_lock(self):
        """PostgreSQL: khóa tư vấn riêng (2026120501, khác khóa lưu bộ câu hỏi, danh sách video mẫu) giữ tới hết giao dịch, trước
        khi đếm lần sai; đếm, so mã và ghi nằm trong cùng giao dịch đó."""
        lenh = []

        class KetQua:
            def fetchone(self):
                return (0,)

        @contextmanager
        def giao_dich_gia():
            def chay(cau, tham_so=()):
                lenh.append(cau)
                return KetQua()
            yield chay
        with patch.multiple(m, LA_POSTGRES=True, giao_dich=giao_dich_gia, MA_DUYET='ma-duyet-rieng'):
            self.assertEqual(m.thu_ma_duyet('203.0.113.7', 'sai'), 'sai')
        self.assertNotIn(2026120501, (m.KHOA_LUU_BO, m.KHOA_LUU_MAU))
        self.assertEqual(lenh[0], 'SELECT pg_advisory_xact_lock(2026120501)')
        self.assertTrue(lenh[1].startswith('SELECT COUNT(*) FROM nhap_ma_duyet WHERE thanh_cong=0 AND luc>=? AND ip_bam=? '), lenh[1])
        self.assertEqual(lenh[2], 'SELECT COUNT(*) FROM nhap_ma_duyet WHERE thanh_cong=0 AND luc>=?')
        self.assertTrue(lenh[3].startswith('INSERT INTO nhap_ma_duyet '), lenh[3])
        self.assertEqual(len(lenh), 4)

    # ----- phiếu dở không thay đổi quá 30 ngày thì tự xóa cùng ảnh -----
    def ago(self, ngay):
        return (datetime.now(m.GIO_VN) - timedelta(days=ngay)).strftime('%Y-%m-%d %H:%M:%S')

    def draft(self, ngay, tra_loi=None, nhom='san-pham', anh=0):
        """Một phiếu dở mở, sửa lần cuối (lưu câu trả lời, gửi anh ảnh) cách đây ngay ngày. Trả mã phiếu."""
        self.addCleanup(m.sql, 'DELETE FROM phieu_do_da_xoa')     # các tệp kiểm thử khác không xóa bảng này
        ma = self.new()
        if tra_loi is not None:
            self.assertEqual(self.client.put(f'/api/phieu/{ma}', json={'tra_loi': tra_loi, 'nhom': nhom}).status_code, 200)
        for i in range(anh):
            self.assertEqual(self.client.post(f'/api/phieu/{ma}/anh', files={'anh': (f'a{i}.png', self.image())}).status_code, 201)
        luc = self.ago(ngay)
        m.sql('UPDATE phieu SET tao_luc=?, sua_luc=? WHERE id=?', (luc, luc, ma))
        m.sql('UPDATE anh SET tao_luc=? WHERE phieu_id=?', (luc, ma))
        return ma

    def test_an_untouched_draft_is_deleted_with_its_photos_and_still_counted(self):
        """Phiếu chưa gửi không có thay đổi nào quá NGAY_GIU_PHIEU_DO ngày: xóa hẳn cùng ảnh và mọi dòng đi kèm, đúng như trang
        /chinh-sach nói. Thống kê trên trang nhân viên không đổi: phiếu vẫn là phiếu đã bắt đầu, dừng ở phần đó; chỉ giữ số đếm."""
        self.assertEqual(m.NGAY_GIU_PHIEU_DO, 30)
        self.assertIn(f'không có thay đổi nào trong {m.NGAY_GIU_PHIEU_DO} ngày sẽ được tự động xóa cùng ảnh',
                      self.client.get('/chinh-sach').text)
        cu = self.draft(31, {'1.san_pham': 'Trà sen', '19.ten': 'Nguyễn Thị Lan', '19.dia_chi': '0901234567'}, anh=2)
        trong = self.draft(40)                 # mở rồi bỏ, chưa trả lời câu nào: xóa, nhưng chưa từng tính là đã bắt đầu
        dang_lam = self.draft(29, {'1.san_pham': 'Cà phê'}, nhom='muc-dich')
        gui = self.sent()
        luc_cu = self.ago(40)                  # mọi dòng đi kèm (lịch sử cũ, hồ sơ, bản chốt, quyết định, link) cũng phải đi
        for cau, tham_so in (('INSERT INTO lich_su_phieu (id, phieu_id, luc, viec) VALUES (?,?,?,?)', (cu + '-1', cu, luc_cu, 'khoi-phuc')),
                             ('INSERT INTO ho_so (phieu_id, phien_ban, trang_thai, sua_luc) VALUES (?,?,?,?)', (cu, 1, 'dang-soan', luc_cu)),
                             ('INSERT INTO ban_chot (id, phieu_id, phien_ban, bam, bam_du_lieu, noi_dung, tao_luc) VALUES (?,?,?,?,?,?,?)',
                              (cu + '-1', cu, 1, 'b', 'd', '{}', luc_cu)),
                             ('INSERT INTO quyet_dinh (id, phieu_id, ban_chot_id, quyet_dinh, luc) VALUES (?,?,?,?,?)',
                              (cu + '-1', cu, cu + '-1', 'duyet', luc_cu)),
                             ('INSERT INTO link_khach (id, ma, phieu_id, tao_luc, het_han) VALUES (?,?,?,?,?)',
                              (cu + '-1', cu + '-ma', cu, luc_cu, luc_cu))):
            m.sql(cau, tham_so)
        self.assertEqual(m.sql('SELECT COUNT(*) FROM anh WHERE phieu_id=?', (cu,), 'mot')[0], 2)
        truoc = m.thong_ke()
        self.assertEqual(m.don_phieu_do(), 2)
        self.assertIsNone(m.lay_phieu(cu))
        self.assertIsNone(m.lay_phieu(trong))
        self.assertIsNotNone(m.lay_phieu(dang_lam))
        self.assertIsNotNone(m.lay_phieu(gui))
        for bang in ('anh', 'lich_su_phieu', 'ho_so', 'ban_chot', 'quyet_dinh', 'link_khach'):
            self.assertEqual(m.sql(f'SELECT COUNT(*) FROM {bang} WHERE phieu_id IN (?,?)', (cu, trong), 'mot')[0], 0, bang)
        sau = m.thong_ke()
        for khoa in ('bat_dau', 'da_gui', 'dung_o_nhom'):
            self.assertEqual(sau[khoa], truoc[khoa], khoa)
        self.assertEqual((truoc['do_tu_xoa'], sau['do_tu_xoa']), (0, 1))
        self.assertEqual(sau['bat_dau'], sau['da_gui'] + sum(d['so'] for d in sau['dung_o_nhom']))
        # Chỉ còn số phiếu theo ngày mở và phần khách đang dừng: không mã phiếu, không câu trả lời, không cách liên hệ.
        self.assertEqual([d[1] for d in m.sql('PRAGMA table_info(phieu_do_da_xoa)', lay='tat')], ['ngay', 'nhom', 'so'])
        self.assertEqual(m.sql('SELECT ngay, nhom, so FROM phieu_do_da_xoa', lay='tat'), [(self.ago(31)[:10], 'san-pham', 1)])
        # Khách quay lại phiếu đã xóa: phiếu không còn (404), không phải "đã gửi" (409, trang khách sẽ xóa bản nháp trên máy).
        self.assertEqual(self.client.get(f'/api/phieu/{cu}').status_code, 404)
        self.assertEqual(self.client.put(f'/api/phieu/{cu}', json={'tra_loi': {'1.san_pham': 'Trà sen'}}).status_code, 404)
        self.assertEqual(self.client.post(f'/api/phieu/{cu}/anh', files={'anh': ('a.png', self.image())}).status_code, 404)
        self.assertEqual(self.client.post(f'/api/phieu/{cu}/gui', json={'dong_y': True, 'tra_loi': self.answers()}).status_code, 404)
        self.assertEqual(m.don_phieu_do(), 0)                    # chạy lại: không xóa, không đếm thêm
        self.assertEqual(m.thong_ke()['bat_dau'], truoc['bat_dau'])

    def test_a_recent_save_or_photo_keeps_an_old_draft(self):
        """Lưu câu trả lời, gửi ảnh, bỏ ảnh đều là thay đổi, kể cả ảnh gửi qua bản máy chủ cũ chưa ghi lúc sửa phiếu: phiếu mở
        đã lâu vẫn được giữ. Phiếu chưa quá 30 ngày cũng giữ."""
        luu = self.draft(45, {'1.san_pham': 'Trà sen'})
        self.assertEqual(self.client.put(f'/api/phieu/{luu}', json={'tra_loi': {'1.san_pham': 'Trà sen Huế'}}).status_code, 200)
        them_anh = self.draft(45, {'1.san_pham': 'Trà sen'})
        self.assertEqual(self.client.post(f'/api/phieu/{them_anh}/anh', files={'anh': ('a.png', self.image())}).status_code, 201)
        bo_anh = self.draft(45, {'1.san_pham': 'Trà sen'}, anh=1)
        anh = self.client.get(f'/api/phieu/{bo_anh}').json()['anh'][0]['id']
        self.assertEqual(self.client.delete(f'/api/phieu/{bo_anh}/anh/{anh}').json(), {'anh': []})
        ban_cu = self.draft(45, {'1.san_pham': 'Trà sen'})
        m.sql('INSERT INTO anh (id, phieu_id, ten, kieu, kich_thuoc, du_lieu, tao_luc) VALUES (?,?,?,?,?,?,?)',
              ('anh-ban-cu', ban_cu, 'a.png', 'image/png', 3, b'png', m.bay_gio()))
        chua_toi = self.draft(29, {'1.san_pham': 'Trà sen'})
        for ma in (luu, them_anh, bo_anh):                     # lưu, gửi ảnh, bỏ ảnh đều ghi lúc sửa phiếu
            self.assertGreater(m.lay_phieu(ma)['sua_luc'], self.ago(1), ma)
        self.assertEqual(m.don_phieu_do(), 0)
        for ma in (luu, them_anh, bo_anh, ban_cu, chua_toi):
            self.assertIsNotNone(m.lay_phieu(ma), ma)
        self.assertEqual(m.sql('SELECT COUNT(*) FROM anh WHERE phieu_id IN (?,?)', (them_anh, ban_cu), 'mot')[0], 2)
        self.assertEqual(m.thong_ke()['do_tu_xoa'], 0)

    def test_sent_forms_and_quick_requests_are_never_deleted_as_drafts(self):
        self.addCleanup(m.sql, 'DELETE FROM phieu_do_da_xoa')
        gui = self.sent()
        self.assertEqual(self.client.post('/api/tu-van', json=self.quick()).status_code, 201)
        rat_cu = self.ago(400)
        m.sql('UPDATE phieu SET tao_luc=?, sua_luc=?, gui_luc=?', (rat_cu, rat_cu, rat_cu))
        self.assertEqual((m.don_phieu_do(), m.don_phieu_do(1)), (0, 0))
        self.assertIsNotNone(m.lay_phieu(gui))
        self.assertIsNotNone(m.lay_phieu('tv_' + 'a' * 48))
        self.assertEqual(m.thong_ke()['do_tu_xoa'], 0)

    def test_the_trash_keeps_its_own_rules_for_old_drafts(self):
        """Phiếu dở nhân viên đã xóa theo luật thùng rác (khôi phục được 30 ngày), không bị xóa sớm vì đã cũ. Khôi phục là một
        thay đổi: phiếu được giữ thêm 30 ngày. Thùng rác tự xóa hẳn thì không tính vào phiếu dở đã tự xóa."""
        rac, khoi_phuc = self.draft(100, {'1.san_pham': 'Trà sen'}), self.draft(100, {'1.san_pham': 'Cà phê'})
        self.login()
        m._lan_don[0] = time.time()                           # mở danh sách lúc này không chạy việc dọn
        self.assertEqual(self.client.post('/api/nhan-vien/phieu/xoa-nhieu', json={'ma': [rac, khoi_phuc], 'xac_nhan': True}).json(),
                         {'da_xoa': 2})
        self.assertEqual(m.don_phieu_do(), 0)
        self.assertEqual(m.sql('SELECT COUNT(*) FROM phieu WHERE xoa_luc IS NOT NULL', lay='mot')[0], 2)
        r = self.client.post('/api/nhan-vien/phieu/khoi-phuc', json={'ma': [khoi_phuc], 'xac_nhan': True})
        self.assertEqual(r.json(), {'da_khoi_phuc': 1})
        self.assertEqual(m.don_phieu_do(), 0)
        self.assertIsNotNone(m.lay_phieu(khoi_phuc))
        m.sql('UPDATE phieu SET xoa_luc=? WHERE id=?', (self.ago(31), rac))
        m._lan_don[0] = 0
        self.assertEqual(m.don_thung_rac(), 1)
        self.assertEqual(m.sql('SELECT id FROM phieu', lay='tat'), [(khoi_phuc,)])
        self.assertEqual(m.thong_ke()['do_tu_xoa'], 0)

    def test_drafts_are_kept_when_auto_delete_is_turned_off(self):
        cu = self.draft(400, {'1.san_pham': 'Trà sen'}, anh=1)
        self.assertEqual(m.don_phieu_do(0), 0)
        with patch.object(m, 'NGAY_GIU_PHIEU_DO', 0):             # DRAFT_DAYS=0
            m._lan_don[0] = 0
            self.assertEqual((m.don_thung_rac(), m.don_phieu_do()), (0, 0))
        self.assertEqual(m.don_phieu_do(500), 0)
        self.assertIsNotNone(m.lay_phieu(cu))
        for gia_tri, so_ngay in (('0', 0), (' 45 ', 45), ('', 30), ('abc', 30), ('-1', 30), ('1.5', 30), ('²', 30), ('99999', 3650)):
            with patch.dict(os.environ, {'DRAFT_DAYS': gia_tri}):
                self.assertEqual(m.ngay_tu_bien('DRAFT_DAYS', 30), so_ngay, gia_tri)
        self.assertEqual(m.don_phieu_do(365), 1)
        self.assertIsNone(m.lay_phieu(cu))
        self.assertEqual(m.sql('SELECT COUNT(*) FROM anh', lay='mot')[0], 0)

    def test_many_old_drafts_are_deleted_in_batches_and_counted_by_day_and_section(self):
        self.addCleanup(m.sql, 'DELETE FROM phieu_do_da_xoa')
        ngay = [self.ago(60), self.ago(45)]
        with m.giao_dich() as chay:
            for i in range(205):                                  # nhóm đã bỏ khỏi bộ câu hỏi: thống kê tính vào nhóm đầu
                chay('INSERT INTO phieu (id, tao_luc, sua_luc, nhom_dang_dung, tra_loi) VALUES (?,?,?,?,?)',
                     (f'do-{i:022}', ngay[i % 2], ngay[i % 2], 'lien-he' if i < 200 else 'nhom-da-bo', json.dumps({'1.san_pham': f'SP {i}'})))
        truoc = m.thong_ke()
        self.assertEqual(m.don_phieu_do(), 205)
        self.assertEqual(m.sql('SELECT COUNT(*) FROM phieu', lay='mot')[0], 0)
        sau = m.thong_ke()
        self.assertEqual((sau['bat_dau'], sau['dung_o_nhom'], sau['do_tu_xoa']), (truoc['bat_dau'], truoc['dung_o_nhom'], 205))
        self.assertEqual(sorted(m.sql('SELECT ngay, nhom, so FROM phieu_do_da_xoa', lay='tat')),
                         sorted([(ngay[0][:10], 'lien-he', 100), (ngay[1][:10], 'lien-he', 100),
                                 (ngay[0][:10], 'nhom-da-bo', 3), (ngay[1][:10], 'nhom-da-bo', 2)]))

    def test_a_customer_opening_the_page_runs_the_cleanup_at_most_every_six_hours(self):
        """Cloud Run chỉ chạy khi có yêu cầu: lượt khách mở trang cũng chạy việc dọn, tối đa 6 giờ một lần mỗi tiến trình. Dọn
        lỗi thì lượt xem vẫn được ghi; chỉ in tên lỗi, không in gì của phiếu."""
        cu = self.draft(31, {'1.san_pham': 'Trà sen'})
        m._lan_don[0] = 0
        self.assertEqual(self.client.post('/api/luot-xem', json={'nguon': 'zalo'}).status_code, 204)
        self.assertIsNone(m.lay_phieu(cu))
        cu = self.draft(31, {'1.san_pham': 'Trà sen'})
        self.assertEqual(self.client.post('/api/luot-xem', json={'nguon': 'zalo'}).status_code, 204)
        self.assertIsNotNone(m.lay_phieu(cu))                     # chưa tới 6 giờ: không dọn lại
        loi = io.StringIO()
        with patch.object(m, 'don_thung_rac', side_effect=RuntimeError(cu)), redirect_stderr(loi):
            self.assertEqual(self.client.post('/api/luot-xem', json={'nguon': 'zalo'}).status_code, 204)
        self.assertIn('RuntimeError', loi.getvalue())
        self.assertNotIn(cu, loi.getvalue())
        self.assertEqual(m.sql('SELECT so FROM luot_xem WHERE nguon=?', ('zalo',), 'mot')[0], 3)

    def test_a_draft_deleted_mid_request_is_reported_as_gone_not_as_sent(self):
        """Phiếu bị xóa (tự xóa, chuyển vào thùng rác) giữa lúc đọc và lúc khóa phiếu: báo 404 như phiếu không còn, không báo
        "đã gửi" (409), vì trang khách gặp 409 thì xóa luôn bản nháp trên máy. Trang khách gặp 404 khi đang lưu, gửi ảnh, bỏ ảnh
        hay gửi phiếu thì mời tải lại trang để khôi phục bản nháp thành phiếu mới."""
        ma = self.new()
        phieu = m.lay_phieu(ma)
        m.xoa_cac_phieu([ma])
        with patch.object(m, 'lay_phieu', return_value=phieu):
            r = self.client.put(f'/api/phieu/{ma}', json={'tra_loi': {'1.san_pham': 'Trà sen'}})
            self.assertEqual((r.status_code, r.json()['loi']['ma']), (404, 'KHONG_THAY'))
            r = self.client.post(f'/api/phieu/{ma}/anh', files={'anh': ('a.png', self.image())})
            self.assertEqual((r.status_code, r.json()['loi']['ma']), (404, 'KHONG_THAY'))
        self.assertEqual(m.sql('SELECT COUNT(*) FROM anh', lay='mot')[0], 0)
        app = (m.WEB / 'app.js').read_text(encoding='utf-8')
        self.assertIn('const PHIEU_MAT = "Phiếu không còn trên máy chủ. Tải lại trang để khôi phục bản nháp.";', app)
        self.assertIn('$("tien-do-luu").textContent = PHIEU_MAT;', app)
        self.assertEqual(app.count('loiPhieu(e)'), 3)            # bỏ ảnh, gửi ảnh, gửi phiếu

    def test_a_device_draft_outlives_its_deleted_form_until_a_new_form_starts(self):
        """Phiếu dở đã tự xóa mà thiết bị còn bản nháp: giữ bản nháp và mã phiếu cũ trên thiết bị tới khi khách bấm bắt đầu (phiếu
        mới điền sẵn bản nháp). Trước đây chỉ lần tải đầu được đề nghị khôi phục, lần sau phiếu mới ghi đè bản nháp. Trang /phieu
        (mã QR) không có phần mở đầu nên lời nhắn hiện cả trong khung bắt đầu; khung ghi loại video của bản nháp."""
        app = (m.WEB / 'app.js').read_text(encoding='utf-8')
        self.assertIn('if (!nhap) { nho.xoa(KHOA_PHIEU); return; }', app)
        # Nhánh 404 của khoiPhuc chỉ xóa mã phiếu trên thiết bị khi không còn bản nháp; còn bản nháp thì giữ cả hai.
        nhanh = app[app.index('async function khoiPhuc()'):]
        nhanh = nhanh[nhanh.index('if (e.trangThai === 404) {'):nhanh.index('canTaiPhieu = true;')]
        self.assertEqual(nhanh.count('nho.xoa('), 1)
        self.assertNotIn('xoaBanNhap', nhanh)
        self.assertNotIn('localStorage', nhanh)          # xóa thẳng (localStorage.removeItem) cũng bỏ mất mã phiếu cũ
        self.assertIn('["dang-do", "bat-dau-nhap"].forEach(id => {', app)
        self.assertIn('nho.ghi(KHOA_PHIEU, maPhieu); $("bat-dau-nhap").hidden = true;', app)
        # Phiếu vừa gửi: khung ghi loại của phiếu mới sẽ mở (theo link, hay loại mặc định khi khách đến từ một kiểu video), không
        # ghi loại phiếu đã gửi; không đánh dấu sẵn ô đồng ý lưu nháp thay cho người dùng máy sau.
        self.assertIn('const loai = daGui ? boTuLink || (kieuCho ? cauHinh.bo_cau_hoi.bo_mac_dinh : "") : boDangChon || boTuLink;', app)
        self.assertIn('if (cheDoPhieu) { if (maPhieu && !daGui) $("dong-y-luu").checked = true; hienKhungBatDau();', app)
        # Phiếu mới thay phiếu cũ đã tự xóa: lời "Phiếu cũ không còn…" đổi thành lời đang điền dở, nút ghi "Tiếp tục điền phiếu".
        self.assertIn('if (!$("dang-do").hidden) baoDangDo();', app)
        self.assertEqual(app.count('baoDangDo()'), 3)                     # định nghĩa, khôi phục bản nháp, phiếu mới thay phiếu cũ
        trang = (m.WEB / 'index.html').read_text(encoding='utf-8')
        self.assertLess(trang.index('id="bat-dau-hop"'), trang.index('<p class="dang-do" id="bat-dau-nhap" hidden></p>'))
        # Trang nhân viên nói rõ số phiếu đã bắt đầu có cả phiếu dở đã tự xóa (lớn hơn tổng danh sách "Tất cả").
        self.assertIn('tk.do_tu_xoa ? `gồm ${new Intl.NumberFormat("vi-VN").format(tk.do_tu_xoa)} phiếu dở đã tự xóa',
                      (m.WEB / 'nhan-vien.js').read_text(encoding='utf-8'))

    def test_removing_a_photo_from_a_sent_or_missing_form_says_which(self):
        """Bỏ ảnh của phiếu đã gửi: báo "đã gửi" (409) như lưu phiếu, tải ảnh; trước đây báo "không thấy" (404), trang khách mời tải
        lại trang để khôi phục bản nháp. Phiếu không còn: 404. Ảnh của phiếu đã gửi vẫn giữ."""
        ma = self.new()
        anh = self.client.post(f'/api/phieu/{ma}/anh', files={'anh': ('a.png', self.image())}).json()['anh'][0]['id']
        self.assertEqual(self.client.post(f'/api/phieu/{ma}/gui', json={'dong_y': True, 'tra_loi': self.answers()}).status_code, 200)
        r = self.client.delete(f'/api/phieu/{ma}/anh/{anh}')
        self.assertEqual((r.status_code, r.json()['loi']), (409, {'ma': 'DA_GUI', 'thong_bao': 'Phiếu này đã được gửi.'}))
        self.assertEqual(m.sql('SELECT COUNT(*) FROM anh WHERE phieu_id=?', (ma,), 'mot')[0], 1)
        do = self.new()
        anh = self.client.post(f'/api/phieu/{do}/anh', files={'anh': ('a.png', self.image())}).json()['anh'][0]['id']
        m.xoa_cac_phieu([do])
        r = self.client.delete(f'/api/phieu/{do}/anh/{anh}')
        self.assertEqual((r.status_code, r.json()['loi']['ma']), (404, 'KHONG_THAY'))
        do = self.new()
        anh = self.client.post(f'/api/phieu/{do}/anh', files={'anh': ('a.png', self.image())}).json()['anh'][0]['id']
        self.assertEqual(self.client.delete(f'/api/phieu/{do}/anh/{anh}').json(), {'anh': []})

    def test_a_failed_cleanup_never_breaks_the_staff_list(self):
        self.login()
        self.addCleanup(m._lan_don.__setitem__, 0, m._lan_don[0])     # không để lại cổng dọn "đến hạn" cho phép thử sau
        m._lan_don[0] = 0.0
        loi = io.StringIO()
        with patch.object(m, 'don_thung_rac', side_effect=RuntimeError('ma-phieu-rieng')), redirect_stderr(loi):
            r = self.client.get('/api/nhan-vien/phieu')
        self.assertEqual(r.status_code, 200, r.text)
        self.assertIn('RuntimeError', loi.getvalue())
        self.assertNotIn('ma-phieu-rieng', loi.getvalue())

    def test_deleted_draft_counts_are_written_in_one_fixed_order(self):
        """Hai bản máy chủ dọn cùng lúc trên PostgreSQL khóa các dòng đếm theo cùng một thứ tự (ngày, phần), không theo thứ tự phiếu
        tìm thấy: không chờ chéo nhau (deadlock). Mỗi giao dịch (mỗi đợt 200 phiếu) đều ghi theo thứ tự đó."""
        self.addCleanup(m.sql, 'DELETE FROM phieu_do_da_xoa')
        ngay, phan = [self.ago(40), self.ago(60), self.ago(50)], ['san-pham', 'lien-he', 'muc-dich', 'nhom-da-bo']
        sua = self.ago(35)
        with m.giao_dich() as chay:
            for i in range(202):                                 # sửa cùng lúc: đợt dọn lấy theo mã phiếu, ngày và phần xen kẽ
                chay('INSERT INTO phieu (id, tao_luc, sua_luc, nhom_dang_dung, tra_loi) VALUES (?,?,?,?,?)',
                     (f'do-{i:022}', ngay[i % 3], sua, phan[i % 4], json.dumps({'1.san_pham': f'SP {i}'})))
        that, ghi = m.giao_dich, []

        @contextmanager
        def ghi_lai():
            with that() as chay:
                mot = []
                ghi.append(mot)

                def chay_ghi(cau, tham_so=()):
                    if cau.startswith('INSERT INTO phieu_do_da_xoa '):
                        mot.append(tuple(tham_so[:2]))
                    return chay(cau, tham_so)
                yield chay_ghi
        with patch.object(m, 'giao_dich', ghi_lai):
            self.assertEqual(m.don_phieu_do(), 202)
        self.assertEqual([len(x) for x in ghi], [12, 2])
        for mot in ghi:
            self.assertEqual(mot, sorted(mot))
        self.assertEqual(sum(d[0] for d in m.sql('SELECT so FROM phieu_do_da_xoa', lay='tat')), 202)

    def test_cleanup_never_runs_on_a_cloud_run_test_address(self):
        """AGENTS.md: bản mới chạy thử ở địa chỉ gắn nhãn (<nhãn>---<dịch vụ>…run.app), dùng chung cơ sở dữ liệu với trang thật. Mở
        trang hay danh sách phiếu ở đó không được xóa hẳn phiếu dở, phiếu trong thùng rác khi chủ trang chưa chuyển khách sang bản
        mới, và không tính là đã dọn: lượt đầu ở địa chỉ thật vẫn dọn."""
        cu = self.draft(31, {'1.san_pham': 'Trà sen'})
        thu = 'thu---dich-vu-mau.a.run.app'
        m._lan_don[0] = 0.0
        with TestClient(m.app, base_url=f'https://{thu}') as may_thu:
            self.assertEqual(may_thu.post('/api/luot-xem', json={'nguon': 'zalo'}).status_code, 204)
            self.login(may_thu)
            self.assertEqual(may_thu.get('/api/nhan-vien/phieu').status_code, 200)
        self.assertIsNotNone(m.lay_phieu(cu))
        self.assertEqual(m._lan_don[0], 0.0)
        for may, la_thu in ((thu, True), (thu.upper() + ':443', True), ('dich-vu-mau.a.run.app', False),
                            ('trang.example.test', False), ('thu---trang.example.test', False), ('thu---x.run.app.example.test', False)):
            self.assertEqual(m.la_ban_thu(Request(pham_vi(host=may))), la_thu, may)
        self.assertEqual(self.client.post('/api/luot-xem', json={'nguon': 'zalo'}).status_code, 204)
        self.assertIsNone(m.lay_phieu(cu))
        self.assertGreater(m._lan_don[0], 0)
        self.assertEqual(m.sql('SELECT so FROM phieu_do_da_xoa', lay='tat'), [(1,)])

    def test_a_versioned_file_is_kept_for_a_year_only_when_the_version_matches(self):
        """?v= là mã nội dung tệp. Lúc chuyển khách sang bản mới (hay quay lại bản cũ), trang của bản này có thể xin tệp ở bản kia:
        mã không khớp tệp đang trả thì trình duyệt phải hỏi lại (no-cache), không giữ cả năm một tệp không đúng với trang. Mã dài
        12 ký tự: bản trước 05/12/2026 cho giữ một năm mọi ?v= 10 ký tự, kể cả mã không khớp, nên mã của bản này không được rơi vào
        luật đó (trang mới xin tệp mà bản cũ trả thì trình duyệt giữ nhầm tệp cũ cả năm); mã 10 ký tự của trang cũ xin ở bản này
        thì chỉ được giữ như tệp thường."""
        trang = self.client.get('/').text
        nam = 'public, max-age=31536000, immutable'
        luat_ban_cu = re.compile(rb"(^|&)v=[0-9a-f]{10}($|&)")              # may_chu.py trước 05/12/2026
        cac_ma = []
        for ten in ('app.js', 'ngon-ngu.js', 'goi.css', 'xem-lai.js'):
            nguon = trang if ten != 'xem-lai.js' else self.client.get('/xac-nhan/khong-co').text
            ma = re.search(rf'/{re.escape(ten)}\?v=([0-9a-f]{{12}})"', nguon).group(1)
            cac_ma.append(ma)
            self.assertEqual(self.client.get(f'/{ten}?v={ma}').headers['cache-control'], nam, ten)
            self.assertEqual(self.client.get(f'/{ten}?v=000000000000').headers['cache-control'], 'no-cache', ten)
            self.assertEqual(self.client.get(f'/{ten}?v={ma[:10]}').headers['cache-control'],
                             'public, max-age=0, must-revalidate, s-maxage=86400', ten)
        ma = re.search(r'/tu-dien\.js\?v=([0-9a-f]{12})"', (m.WEB / 'ngon-ngu.js').read_text(encoding='utf-8')).group(1)
        cac_ma.append(ma)
        self.assertEqual(self.client.get(f'/tu-dien.js?v={ma}').headers['cache-control'], nam)
        self.assertEqual(self.client.get('/tu-dien.js?v=dcd2474e00').headers['cache-control'],      # mã của trang bản trước
                         'public, max-age=0, must-revalidate, s-maxage=86400')
        self.assertEqual(self.client.get('/app.js').headers['cache-control'], 'public, max-age=0, must-revalidate, s-maxage=86400')
        for ma in cac_ma:
            self.assertIsNone(luat_ban_cu.search(f'v={ma}'.encode()), ma)
            self.assertIsNotNone(m.MA_V.search(f'v={ma}'.encode()), ma)
        self.assertEqual(len(m.goi_css()['ma']), m.DO_DAI_MA)

    # ----- gửi sang Xưởng -----
    def test_the_workshop_key_is_never_carried_along_a_redirect(self):
        """XUONG_URL trả 302: trước đây urllib đi theo và gửi luôn tiêu đề Authorization (khóa XUONG_TOKEN) tới nơi được chuyển tới."""
        dich = xuong_gia(tra_json(b'{"project": "bp-hs-la-v1"}'))
        nguon = xuong_gia(tra_json(b'', 302, (('Location', f'http://127.0.0.1:{dich.server_address[1]}/workshop/intake'),)))
        try:
            with patch.multiple(m, CO_XUONG=True, XUONG_URL=f'http://127.0.0.1:{nguon.server_address[1]}', XUONG_TOKEN='khoa-thu'):
                self.assertEqual(m._goi_xuong(b'zip'), (302, {}))
                self.assertEqual(nguon.nhan, [('POST', '/workshop/intake', 'Bearer khoa-thu')])
                self.assertEqual(dich.nhan, [])
                ma = self.approved()
                r = self.client.post(f'/api/nhan-vien/ho-so/{ma}/gui-xuong', json={'nguoi': 'Lan'})
                self.assertEqual((r.status_code, r.json()['loi']['ma']), (502, 'XUONG_LOI'))
                self.assertIn('chuyển hướng', r.json()['loi']['thong_bao'])
                self.assertEqual(dich.nhan, [])
        finally:
            nguon.shutdown(); dich.shutdown()

    def test_a_strange_reply_from_the_workshop_is_a_clear_error(self):
        def cat_ngang(h):                # báo 100 byte rồi đóng kết nối sau 5 byte
            h.send_response(200)
            h.send_header('Content-Type', 'application/json'); h.send_header('Content-Length', '100')
            h.end_headers()
            h.wfile.write(b'{"pro')
        for kich_ban, mong in ((tra_json(b'[1, 2]'), (200, {})), (tra_json(b'"chu"', 201), (201, {})), (tra_json(b'khong phai json'), (0, {})),
                               (tra_json(b'[]', 422), (422, {})), (cat_ngang, (0, {}))):
            may = xuong_gia(kich_ban)
            try:
                with patch.multiple(m, CO_XUONG=True, XUONG_URL=f'http://127.0.0.1:{may.server_address[1]}', XUONG_TOKEN='khoa-thu'):
                    self.assertEqual(m._goi_xuong(b'zip'), mong)
            finally:
                may.shutdown()
        may = xuong_gia(tra_json(b'[1, 2]'))
        try:
            with patch.multiple(m, CO_XUONG=True, XUONG_URL=f'http://127.0.0.1:{may.server_address[1]}', XUONG_TOKEN='khoa-thu'):
                ma = self.approved()
                r = self.client.post(f'/api/nhan-vien/ho-so/{ma}/gui-xuong', json={'nguoi': 'Lan'})
                self.assertEqual((r.status_code, r.json()['loi']['ma']), (502, 'XUONG_LOI'))
                self.assertNotIn('hs-gui-xuong', [x['viec'] for x in m.lich_su_cua([ma])[ma]])
        finally:
            may.shutdown()

    def test_staff_see_when_the_workshop_link_is_not_encrypted(self):
        self.login()
        ten = 'Hồ sơ gửi sang Xưởng đi qua HTTPS'
        def muc():
            return next((c for c in self.client.get('/api/nhan-vien/bao-mat').json()['cai_dat'] if c['ten'] == ten), None)
        self.assertIsNone(muc())                                          # chưa nối Xưởng: không có gì để báo
        for dia_chi, dat in (('https://xuong.example.test', True), ('http://127.0.0.1:8767', True), ('http://localhost:8767', True),
                             ('http://xuong.example.test', False), ('http://203.0.113.7:8767', False)):
            with patch.multiple(m, CO_XUONG=True, XUONG_URL=dia_chi, XUONG_TOKEN='k'):
                self.assertEqual(muc()['dat'], dat, dia_chi)

    # ----- trang -----
    def test_pages_show_one_contact_and_templates_are_not_served_raw(self):
        for duong in ('/', '/phieu', '/chinh-sach'):
            trang = self.client.get(duong).text
            self.assertNotIn('938248891', trang, duong)                   # số ghi cứng ở chân trang, lệch với STUDIO_CONTACT
            self.assertNotIn('__', trang.split('<script type="application/json" id="cau-hinh">')[0], duong)
            self.assertIn('studio@example.test', trang, duong)
        with patch.multiple(m, LIEN_HE_STUDIO='0901234567', LIEN_HE_HIEN_THI='0901 234 567', LINK_LIEN_HE='tel:+84901234567'):
            self.assertIn('<a href="tel:+84901234567">+84 901 234 567</a>', self.client.get('/').text)
        for duong in ('/index.html', '/chinh-sach.html', '/xem-lai.html'):
            r = self.client.get(duong, follow_redirects=False)
            self.assertNotIn('__', r.text.split('<script type="application/json" id="cau-hinh">')[0], duong)
        self.assertEqual(self.client.get('/index.html', follow_redirects=False).headers.get('location'), '/')

    def test_the_approver_code_ignores_stray_spaces_like_the_page_does(self):
        self.assertEqual(m.ma_duyet_tu(' ma-duyet \n'), 'ma-duyet')
        self.assertEqual(m.ma_duyet_tu(''), '')

    # ----- hai người, hai bản máy chủ cùng sửa bộ câu hỏi, danh sách video mẫu -----
    def bank(self, client=None):
        r = (client or self.client).get('/api/nhan-vien/bo-cau-hoi')
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()['bo']

    def save_bank(self, bo, phien_ban, cau5, client=None):
        """Lưu bộ câu hỏi bo đã đổi chữ câu 5 thành cau5 (ghi chú cũng là cau5), nói là sửa từ bản phien_ban."""
        bo = copy.deepcopy(bo)
        next(c for c in bo['cau_hoi'] if c['so'] == 5)['cau'] = cau5
        return (client or self.client).put('/api/nhan-vien/bo-cau-hoi', json={'bo': bo, 'phien_ban': phien_ban, 'ghi_chu': cau5})

    def restore_bank(self, ma, phien_ban):
        return self.client.post('/api/nhan-vien/bo-cau-hoi/khoi-phuc', json={'ma': ma, 'phien_ban': phien_ban})

    def samples(self, client=None):
        r = (client or self.client).get('/api/nhan-vien/mau')
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()

    def save_samples(self, ds, phien_ban, ten, client=None):
        """Lưu danh sách video mẫu ds đã đổi tên video ST011 thành ten (ghi chú cũng là ten), nói là sửa từ bản phien_ban."""
        ds = copy.deepcopy(ds)
        next(x for x in ds if x['ma'] == 'ST011')['ten'] = ten
        return (client or self.client).put('/api/nhan-vien/mau', json={'mau': ds, 'phien_ban': phien_ban, 'ghi_chu': ten})

    def another_server_saves(self, bang, noi_dung):
        """Một bản máy chủ khác vừa lưu: dòng mới đã nằm trong cơ sở dữ liệu, bản trong bộ nhớ của máy chủ này không đổi.
        Mã dòng đặt như máy chủ đặt, để dòng xếp đúng thứ tự thời gian với các dòng khác. Trả mã dòng."""
        ma = datetime.now(m.GIO_VN).strftime('%Y%m%d%H%M%S%f') + '-khac00'
        m.sql(f'INSERT INTO {bang} (id, tao_luc, noi_dung, ghi_chu) VALUES (?, ?, ?, ?)', (ma, m.bay_gio(), noi_dung, 'máy chủ khác'))
        return ma

    def refused(self, r, viec):
        """Bị từ chối đúng như trước: mã 409 và đúng câu báo mà trang nhân viên bắt để mời tải lại bản mới."""
        self.assertEqual(r.status_code, 409, r.text[:300])
        self.assertEqual(r.json()['loi'], DA_CO_BAN_MOI[viec])

    def test_a_later_save_from_the_same_question_bank_version_is_refused(self):
        """Lan và Hà mở cùng một bản bộ câu hỏi, Lan lưu trước. Bản Hà lưu sau bị từ chối, không thay bản của Lan; Hà tải lại
        rồi lưu được. Khôi phục một bản trong lịch sử theo cùng luật."""
        self.login()
        bo = self.bank(); dau = bo['phien_ban']
        r = self.save_bank(bo, dau, 'Bản của Lan?')
        self.assertEqual(r.status_code, 200, r.text)
        self.refused(self.save_bank(bo, dau, 'Bản của Hà?'), 'bo')
        self.assertEqual(m.CAU_THEO_SO[5]['cau'], 'Bản của Lan?')
        self.assertEqual(m.sql('SELECT ghi_chu FROM bo_cau_hoi', lay='tat'), [('Bản của Lan?',)])
        bo = self.bank()                                      # Hà tải lại: thấy bản của Lan, sửa tiếp và lưu được
        r = self.save_bank(bo, bo['phien_ban'], 'Bản của Hà?')
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(m.CAU_THEO_SO[5]['cau'], 'Bản của Hà?')
        ban_lan = next(b['id'] for b in r.json()['lich_su'] if b['ghi_chu'] == 'Bản của Lan?')
        moi = r.json()['bo']['phien_ban']
        for cu in (dau, bo['phien_ban']):                     # khôi phục từ một bản đã cũ: bị từ chối như khi lưu
            self.refused(self.restore_bank(ban_lan, cu), 'khoi_phuc')
        r = self.restore_bank(ban_lan, moi)
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(m.CAU_THEO_SO[5]['cau'], 'Bản của Lan?')
        self.refused(self.restore_bank('goc', moi), 'khoi_phuc')     # người thứ hai cũng khôi phục từ bản đó
        self.assertEqual(m.sql('SELECT COUNT(*) FROM bo_cau_hoi', lay='mot')[0], 3)

    def test_a_server_holding_an_old_question_bank_checks_saves_against_the_database(self):
        """Cloud Run chạy nhiều bản máy chủ: bản máy chủ khác vừa lưu, máy chủ này vẫn giữ bộ cũ trong bộ nhớ. Người đã tải bản
        mới (từ máy chủ kia) lưu được ở máy chủ này; người còn giữ bản cũ bị từ chối, khi lưu cũng như khi khôi phục."""
        self.login()
        bo = self.bank()
        khac = copy.deepcopy(bo)
        next(c for c in khac['cau_hoi'] if c['so'] == 5)['cau'] = 'Máy chủ khác đã sửa?'
        ma = self.another_server_saves('bo_cau_hoi', json.dumps({k: v for k, v in khac.items() if k != 'phien_ban'}, ensure_ascii=False))
        self.assertEqual(m.BO_CAU_HOI['phien_ban'], bo['phien_ban'])               # máy chủ này chưa biết bản mới
        r = self.save_bank(khac, f'{ma}.{m.BO_GOC["phien_ban"]}', 'Sửa từ bản mới?')
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(m.CAU_THEO_SO[5]['cau'], 'Sửa từ bản mới?')
        da_luu = r.json()['bo']['phien_ban']
        ma = self.another_server_saves('bo_cau_hoi', '')                           # máy chủ khác khôi phục bản gốc
        self.assertEqual(m.BO_CAU_HOI['phien_ban'], da_luu)
        self.refused(self.save_bank(khac, da_luu, 'Sửa từ bản cũ?'), 'bo')
        self.refused(self.restore_bank('goc', da_luu), 'khoi_phuc')
        self.assertEqual(m.BO_CAU_HOI['phien_ban'], f'{ma}.{m.BO_GOC["phien_ban"]}')   # máy chủ này đã nạp bản mới nhất
        self.assertEqual(m.CAU_THEO_SO[5]['cau'], next(c for c in m.BO_GOC['cau_hoi'] if c['so'] == 5)['cau'])
        self.assertEqual(m.sql('SELECT COUNT(*) FROM bo_cau_hoi', lay='mot')[0], 3)

    def test_sample_list_saves_follow_the_same_rule(self):
        """Danh sách video mẫu như bộ câu hỏi: cùng sửa từ một bản thì người lưu sau bị từ chối, tải lại thì lưu được; máy chủ còn
        giữ danh sách cũ trong bộ nhớ vẫn so với cơ sở dữ liệu."""
        self.login()
        du = self.samples()
        self.assertEqual(du['phien_ban'], 'goc')
        self.assertEqual(self.save_samples(du['mau'], 'goc', 'Bản của Lan').status_code, 200)
        self.refused(self.save_samples(du['mau'], 'goc', 'Bản của Hà'), 'mau')
        du = self.samples()                                   # Hà tải lại: thấy bản của Lan, sửa tiếp và lưu được
        self.assertEqual(next(x['ten'] for x in du['mau'] if x['ma'] == 'ST011'), 'Bản của Lan')
        r = self.save_samples(du['mau'], du['phien_ban'], 'Bản của Hà')
        self.assertEqual(r.status_code, 200, r.text)
        # Bản máy chủ khác vừa lưu, máy chủ này còn giữ danh sách cũ: người đã tải bản mới lưu được.
        khac, da_luu = copy.deepcopy(r.json()['mau']), r.json()['phien_ban']
        next(x for x in khac if x['ma'] == 'ST011')['ten'] = 'Máy chủ khác đã sửa'
        ma = self.another_server_saves('mau_video', json.dumps(khac, ensure_ascii=False))
        self.assertEqual(m.MAU_PHIEN_BAN, da_luu)
        r = self.save_samples(khac, ma, 'Sửa từ bản mới')
        self.assertEqual(r.status_code, 200, r.text)
        # Lại một bản máy chủ khác lưu: người còn giữ bản trước đó bị từ chối.
        da_luu = r.json()['phien_ban']
        ma = self.another_server_saves('mau_video', json.dumps(khac, ensure_ascii=False))
        self.assertEqual(m.MAU_PHIEN_BAN, da_luu)
        self.refused(self.save_samples(khac, da_luu, 'Sửa từ bản cũ'), 'mau')
        self.assertEqual(m.MAU_PHIEN_BAN, ma)
        self.assertEqual(m.sql('SELECT COUNT(*) FROM mau_video', lay='mot')[0], 5)

    def test_a_save_that_lands_between_the_check_and_the_write_is_not_overwritten(self):
        """Bước so bản và lệnh ghi từng rời nhau: bản máy chủ khác lưu xen vào giữa (sau khi máy chủ này nạp bản mới nhất và so
        bản, trước khi ghi) thì bản lưu sau lặng lẽ thay bản lưu trước. Nay việc so với dòng mới nhất trong cơ sở dữ liệu và việc
        ghi nằm trong cùng một giao dịch có khóa."""
        def xen_vao(ham, bang, noi_dung):
            """Máy chủ khác lưu ngay sau lần đầu máy chủ này nạp bản mới nhất (ngay=True), tức sau bước nạp, trước bước so bản."""
            that, da_luu = getattr(m, ham), []
            def nap(ngay=False):
                that(ngay)
                if ngay and not da_luu:
                    da_luu.append(self.another_server_saves(bang, noi_dung))
            return patch.object(m, ham, nap)
        self.login()
        bo = self.bank()
        khac = copy.deepcopy(bo)
        next(c for c in khac['cau_hoi'] if c['so'] == 5)['cau'] = 'Máy chủ khác lưu trước?'
        with xen_vao('dam_bao_bo', 'bo_cau_hoi', json.dumps({k: v for k, v in khac.items() if k != 'phien_ban'}, ensure_ascii=False)):
            self.refused(self.save_bank(bo, bo['phien_ban'], 'Lưu sau?'), 'bo')
        self.assertEqual(m.sql('SELECT ghi_chu FROM bo_cau_hoi', lay='tat'), [('máy chủ khác',)])   # bản lưu trước còn nguyên
        self.assertEqual(m.CAU_THEO_SO[5]['cau'], 'Máy chủ khác lưu trước?')                       # máy chủ này đã nạp bản đó
        with xen_vao('dam_bao_bo', 'bo_cau_hoi', ''):
            self.refused(self.restore_bank('goc', m.BO_CAU_HOI['phien_ban']), 'khoi_phuc')
        self.assertEqual(m.sql('SELECT ghi_chu FROM bo_cau_hoi', lay='tat'), [('máy chủ khác',)] * 2)
        bo = self.bank()
        self.assertEqual(self.save_bank(bo, bo['phien_ban'], 'Tải lại rồi lưu?').status_code, 200)
        du = self.samples()
        khac = copy.deepcopy(du['mau'])
        next(x for x in khac if x['ma'] == 'ST011')['ten'] = 'Máy chủ khác lưu trước'
        with xen_vao('dam_bao_mau', 'mau_video', json.dumps(khac, ensure_ascii=False)):
            self.refused(self.save_samples(du['mau'], du['phien_ban'], 'Lưu sau'), 'mau')
        self.assertEqual(m.sql('SELECT ghi_chu FROM mau_video', lay='tat'), [('máy chủ khác',)])
        self.assertEqual(next(x['ten'] for x in m.MAU if x['ma'] == 'ST011'), 'Máy chủ khác lưu trước')
        du = self.samples()
        self.assertEqual(self.save_samples(du['mau'], du['phien_ban'], 'Tải lại rồi lưu').status_code, 200)

    def test_two_saves_at_the_same_moment_keep_exactly_one(self):
        """Hai người bấm lưu cùng lúc từ cùng một bản: cả hai qua bước so bản trước khi ai kịp ghi (trước đây cả hai đều được lưu,
        bản lưu sau thay bản lưu trước). Nay chỉ một bản được lưu; người kia nhận câu báo "vừa được người khác sửa" như thường."""
        def cung_luc(ham):
            that, cho = getattr(m, ham), threading.Barrier(2, timeout=10)
            def kiem(*a, **k):
                ra = that(*a, **k)
                cho.wait()                                    # cả hai đã qua bước so bản, chưa ai ghi
                return ra
            return patch.object(m, ham, kiem)
        with TestClient(m.app) as lan, TestClient(m.app) as ha, concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            self.login(lan); self.login(ha)
            bo, ten = self.bank(lan), ('Bản của Lan?', 'Bản của Hà?')
            with cung_luc('kiem_bo'):
                kq = list(pool.map(lambda nguoi, cau5: self.save_bank(bo, bo['phien_ban'], cau5, nguoi), (lan, ha), ten))
            self.assertEqual(sorted(r.status_code for r in kq), [200, 409], [r.text[:200] for r in kq])
            self.refused(next(r for r in kq if r.status_code == 409), 'bo')
            thang = ten[[r.status_code for r in kq].index(200)]
            self.assertEqual(m.sql('SELECT ghi_chu FROM bo_cau_hoi', lay='tat'), [(thang,)])
            self.assertEqual(m.CAU_THEO_SO[5]['cau'], thang)
            du, ten = self.samples(lan), ('Bản của Lan', 'Bản của Hà')
            with cung_luc('kiem_mau'):
                kq = list(pool.map(lambda nguoi, t: self.save_samples(du['mau'], du['phien_ban'], t, nguoi), (lan, ha), ten))
            self.assertEqual(sorted(r.status_code for r in kq), [200, 409], [r.text[:200] for r in kq])
            self.refused(next(r for r in kq if r.status_code == 409), 'mau')
            thang = ten[[r.status_code for r in kq].index(200)]
            self.assertEqual(m.sql('SELECT ghi_chu FROM mau_video', lay='tat'), [(thang,)])
            self.assertEqual(next(x['ten'] for x in m.MAU if x['ma'] == 'ST011'), thang)

    def test_on_postgresql_a_save_locks_before_reading_the_latest_version(self):
        """PostgreSQL không có BEGIN IMMEDIATE: lần lưu giữ khóa tư vấn riêng của từng bảng (tới hết giao dịch) trước khi đọc dòng
        mới nhất, nên hai bản máy chủ lưu cùng lúc phải lần lượt; bản đã cũ thì không ghi gì."""
        lenh = []

        class KetQua:
            def fetchone(self):
                return ('20261205000000000000-abcdef',)

        @contextmanager
        def giao_dich_gia():
            def chay(cau, tham_so=()):
                lenh.append(cau)
                return KetQua()
            yield chay
        with patch.multiple(m, LA_POSTGRES=True, giao_dich=giao_dich_gia):
            self.assertIsNone(m.them_ban_moi('mau_video', m.KHOA_LUU_MAU, m.ma_ban_mau, '[]', 'x', 'goc'))
            self.assertIsNotNone(m.them_ban_moi('bo_cau_hoi', m.KHOA_LUU_BO, m.ma_ban_bo, '', 'x',
                                                f'20261205000000000000-abcdef.{m.BO_GOC["phien_ban"]}'))
        self.assertNotEqual(m.KHOA_LUU_BO, m.KHOA_LUU_MAU)
        self.assertEqual(lenh[0], f'SELECT pg_advisory_xact_lock({m.KHOA_LUU_MAU})')
        self.assertTrue(lenh[1].startswith('SELECT id FROM mau_video '), lenh[1])
        self.assertEqual(lenh[2], f'SELECT pg_advisory_xact_lock({m.KHOA_LUU_BO})')
        self.assertTrue(lenh[3].startswith('SELECT id FROM bo_cau_hoi '), lenh[3])
        self.assertTrue(lenh[4].startswith('INSERT INTO bo_cau_hoi '), lenh[4])
        self.assertEqual(len(lenh), 5)                        # bản đã cũ: không ghi gì vào mau_video

    def test_on_postgresql_the_draft_cleanup_skips_forms_that_are_being_changed(self):
        """PostgreSQL: đợt dọn phiếu dở khóa các phiếu sắp xóa và bỏ qua phiếu đang bị khóa (khách đang lưu, đang tải ảnh; bản
        máy chủ khác đang dọn), rồi xóa phiếu, mọi dòng đi kèm và cộng số đếm trong cùng một giao dịch."""
        lenh, giao_dich = [], []

        class KetQua:
            def fetchall(self):
                return [('ma-1', '2026-10-02 08:00:00', 'san-pham', True), ('ma-2', '2026-10-03 09:00:00', '', False)]

        @contextmanager
        def giao_dich_gia():
            giao_dich.append(len(lenh))
            def chay(cau, tham_so=()):
                lenh.append((cau, tuple(tham_so)))
                return KetQua()
            yield chay
        with patch.multiple(m, LA_POSTGRES=True, giao_dich=giao_dich_gia):
            self.assertEqual(m.don_phieu_do(30), 2)
        self.assertEqual(giao_dich, [0])                      # hai phiếu: một đợt, một giao dịch
        self.assertTrue(lenh[0][0].startswith('SELECT p.id, p.tao_luc, p.nhom_dang_dung, '), lenh[0][0])
        self.assertIn(' WHERE p.gui_luc IS NULL AND p.xoa_luc IS NULL AND p.sua_luc < ? ', lenh[0][0])
        self.assertTrue(lenh[0][0].endswith(' LIMIT 200 FOR UPDATE SKIP LOCKED'), lenh[0][0])
        self.assertEqual([c for c, _ in lenh[1:8]], [f'DELETE FROM {b} WHERE phieu_id IN (?,?)' for b in
                                                     ('anh', 'lich_su_phieu', 'ho_so', 'ban_chot', 'quyet_dinh', 'link_khach')]
                         + ['DELETE FROM phieu WHERE id IN (?,?)'])
        self.assertTrue(all(t == ('ma-1', 'ma-2') for _, t in lenh[1:8]))
        self.assertTrue(lenh[8][0].startswith('INSERT INTO phieu_do_da_xoa '), lenh[8][0])
        self.assertEqual(lenh[8][1], ('2026-10-02', 'san-pham', 1))      # phiếu chưa trả lời câu nào không được đếm
        self.assertEqual(len(lenh), 9)

    def test_forwarded_proto_and_forwarded_host_are_trusted_separately(self):
        """X-Forwarded-Proto tin khi đứng sau máy trung gian (SAU_PROXY); X-Forwarded-Host chỉ tin khi máy đó tự đặt hoặc ghi đè
        tiêu đề này (TIN_X_FORWARDED_HOST). Trước đây mã QR tin cả hai tiêu đề ở mọi nơi, kể cả khi không có máy trung gian."""
        gia = pham_vi(host='trang.example.test', x_forwarded_host='trang-la.example', x_forwarded_proto='https')
        self.assertEqual((m.TREN_MAY_CHU_THAT, m.SAU_PROXY, m.TIN_X_FORWARDED_HOST), (False, False, False))   # chạy thử trên máy
        for sau_proxy, tin_host, dia_chi in ((False, False, 'http://trang.example.test'),      # không có máy trung gian
                                             (True, False, 'https://trang.example.test'),      # Cloud Run, Render
                                             (True, True, 'https://trang-la.example')):        # Vercel; TRUST_PROXY=true ở máy chủ riêng
            with patch.multiple(m, SAU_PROXY=sau_proxy, TIN_X_FORWARDED_HOST=tin_host):
                self.assertEqual(m.dia_chi_trang(Request(gia)), dia_chi)
                self.assertEqual(m.may_dang_mo(gia)[1], dia_chi.split('://')[1])


# ----- Google Cloud Run -----
TEP_MAY_CHU = Path(__file__).resolve().parents[1] / 'may_chu.py'


def pham_vi(**tieu_de):
    """Phạm vi ASGI của một yêu cầu http:// tới trang như máy trung gian chuyển vào (gạch dưới trong tên tiêu đề thành gạch ngang)."""
    return {'type': 'http', 'http_version': '1.1', 'method': 'GET', 'scheme': 'http', 'path': '/ma-qr.png', 'raw_path': b'/ma-qr.png',
            'query_string': b'', 'root_path': '', 'headers': [(k.replace('_', '-').encode(), v.encode()) for k, v in tieu_de.items()],
            'client': ('169.254.1.1', 40000), 'server': ('trang.example.test', 8080)}


class _KetNoiGia:
    """Kết nối PostgreSQL giả, nhận mọi câu lệnh mà không làm gì: máy chạy thử không cài psycopg, không có PostgreSQL. Chỉ để bước
    tạo bảng lúc nạp bản máy chủ "trên Cloud Run" chạy qua; nạp xong, bản đó chuyển sang SQLite tạm."""

    def cursor(self):
        return self

    def execute(self, *a):
        return self

    def commit(self):
        pass

    def close(self):
        pass


def nap_may_chu(bien, thu_muc=None):
    """Nạp may_chu.py thành một mô-đun MỚI với biến môi trường 'bien', như máy chủ vừa khởi động ở nơi đó. Bản may_chu các phép
    thử khác dùng không đổi; biến môi trường trả lại như cũ sau khi nạp. thu_muc: chuyển bản mới sang SQLite trong thư mục này."""
    spec = importlib.util.spec_from_file_location('may_chu_rieng', TEP_MAY_CHU)
    ban = importlib.util.module_from_spec(spec)
    psycopg_gia = types.ModuleType('psycopg')
    psycopg_gia.connect = lambda *a, **k: _KetNoiGia()
    psycopg_cu = sys.modules.get('psycopg')
    sys.modules['psycopg'] = psycopg_gia
    try:
        with patch.dict(os.environ):
            for ten in BIEN_NOI_CHAY:
                os.environ[ten] = ''         # rỗng như chưa đặt; .env không đặt lại được (setdefault)
            os.environ.update(bien)
            spec.loader.exec_module(ban)
    finally:
        if psycopg_cu is None:
            sys.modules.pop('psycopg', None)
        else:
            sys.modules['psycopg'] = psycopg_cu
    if thu_muc:
        ban.LA_POSTGRES, ban.THU_MUC_DU_LIEU = False, Path(thu_muc)
        ban.tao_bang()
    return ban


class CloudRunTests(unittest.TestCase):
    """Máy chủ chạy trên Google Cloud Run (Cloud Run tự đặt biến K_SERVICE). Mỗi phép thử nạp một bản may_chu riêng với biến môi
    trường như trên Cloud Run, không đụng bản các phép thử khác dùng."""
    DB = 'postgresql://kiem-thu'     # chỉ để qua bước kiểm tra lúc nạp; nạp xong bản máy chủ dùng SQLite tạm
    XFF_THANG = '198.51.100.23, 203.0.113.7'                  # gọi thẳng: khách tự gửi 198.51.100.23, Cloud Run nối 203.0.113.7
    # Application Load Balancer nối "địa chỉ khách, địa chỉ cân bằng tải" vào sau phần khách tự gửi (tài liệu của Google).
    XFF_QUA_CAN_BANG_TAI = '198.51.100.23, 203.0.113.7, 192.0.2.10'

    def cloud_run(self, sqlite=True, **bien):
        thu_muc = None
        if sqlite:
            tam = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
            self.addCleanup(tam.cleanup)
            thu_muc = tam.name
        return nap_may_chu({'K_SERVICE': 'dich-vu-thu', 'DATABASE_URL': self.DB, **bien}, thu_muc)

    def may_khach(self, ban):
        c = TestClient(ban.app, base_url='https://trang.example.test')
        self.addCleanup(c.close)
        return c

    def test_on_cloud_run_vercel_and_render_the_server_refuses_sqlite_with_a_clear_message(self):
        """Ổ đĩa ở các nơi này không giữ dữ liệu (Cloud Run ghi tệp vào bộ nhớ): dừng ngay thay vì nhận phiếu rồi làm mất."""
        for bien, noi in (({'K_SERVICE': 'dich-vu-thu'}, 'Cloud Run'), ({'VERCEL': '1'}, 'Vercel'), ({'RENDER': 'true'}, 'Render')):
            with self.subTest(noi):
                with self.assertRaises(RuntimeError) as loi:
                    nap_may_chu({**bien, 'DATABASE_URL': ''})
                self.assertEqual(str(loi.exception), f'Chạy trên {noi} cần đặt DATABASE_URL là chuỗi kết nối PostgreSQL. Ổ đĩa ở đó '
                                                     'không giữ dữ liệu: dùng SQLite thì phiếu và ảnh của khách mất mỗi khi máy chủ '
                                                     'khởi động lại.')

    def test_on_cloud_run_the_login_cookie_is_secure_and_named_host_nv(self):
        ban = self.cloud_run()
        self.assertEqual((ban.TREN_CLOUD_RUN, ban.NOI_CHAY, ban.COOKIE_AN_TOAN, ban.TEN_COOKIE), (True, 'Cloud Run', True, '__Host-nv'))
        c = self.may_khach(ban)
        r = c.post('/api/nhan-vien/dang-nhap', json={'mat_khau': 'test-password'})
        self.assertEqual(r.status_code, 200, r.text)
        cookie = r.headers['set-cookie']
        self.assertTrue(cookie.startswith('__Host-nv='), cookie)
        for phan in ('; HttpOnly', '; Path=/', '; SameSite=strict', '; Secure'):
            self.assertIn(phan, cookie)
        self.assertNotIn('domain=', cookie.lower())                       # __Host-: không chia cho tên miền con
        self.assertEqual(r.headers['strict-transport-security'], 'max-age=31536000')
        du = c.get('/api/nhan-vien/bao-mat')                               # trình duyệt gửi lại cookie qua HTTPS
        self.assertEqual(du.status_code, 200, du.text)
        self.assertTrue(next(x for x in du.json()['cai_dat'] if x['ten'].startswith('Cookie'))['dat'])
        r = c.post('/api/nhan-vien/dang-xuat')
        self.assertIn('__Host-nv=', r.headers['set-cookie'])
        self.assertIn('; Secure', r.headers['set-cookie'])

    def test_on_cloud_run_x_forwarded_host_is_never_trusted(self):
        """Cloud Run chuyển nguyên X-Forwarded-Host khách tự gửi: mã QR và lớp chặn yêu cầu từ trang khác dùng Host. Kể cả khi đặt
        TRUST_PROXY=true (bản đang chạy trên Cloud Run có đặt): ở đó Host luôn đúng tên miền khách mở. Render cũng vậy. Nơi khác,
        TRUST_PROXY=true nghĩa là máy trung gian của mình ghi đè tiêu đề này nên mới tin."""
        dn = '/api/nhan-vien/dang-nhap'
        gia = pham_vi(host='trang.example.test', x_forwarded_host='trang-la.example', x_forwarded_proto='https')
        la = {'Origin': 'https://trang-la.example', 'X-Forwarded-Host': 'trang-la.example'}
        for bien in ({}, {'TRUST_PROXY': 'true'}, {'TRUST_PROXY': 'true', 'COOKIE_SECURE': 'true', 'PROXY_HOPS': '1'}):
            with self.subTest(**bien):
                ban = self.cloud_run(**bien)
                self.assertEqual((ban.SAU_PROXY, ban.TIN_X_FORWARDED_HOST), (True, False))
                self.assertEqual(ban.may_dang_mo(gia), ('https', 'trang.example.test'))
                self.assertEqual(ban.dia_chi_trang(Request(gia)), 'https://trang.example.test')   # mã QR: Host, giao thức Cloud Run ghi
                c = self.may_khach(ban)
                r = c.post(dn, json={'mat_khau': 'test-password'}, headers=la)
                self.assertEqual((r.status_code, r.json()['loi']['ma']), (403, 'KHAC_TRANG'))
                r = c.post(dn, json={'mat_khau': 'test-password'}, headers={**la, 'Origin': 'https://trang.example.test'})
                self.assertEqual(r.status_code, 200, r.text)

        render = nap_may_chu({'RENDER': 'true', 'TRUST_PROXY': 'true', 'DATABASE_URL': self.DB})
        self.assertEqual((render.SAU_PROXY, render.TIN_X_FORWARDED_HOST), (True, False))
        self.assertEqual(render.may_dang_mo(gia), ('https', 'trang.example.test'))
        vercel = nap_may_chu({'VERCEL': '1', 'DATABASE_URL': self.DB})
        self.assertEqual(vercel.may_dang_mo(gia), ('https', 'trang-la.example'))             # Vercel tự đặt tiêu đề này
        tu_cai = self.cloud_run(sqlite=True, K_SERVICE='', DATABASE_URL='', TRUST_PROXY='true')  # máy chủ riêng sau proxy của mình
        self.assertEqual((tu_cai.NOI_CHAY, tu_cai.TIN_X_FORWARDED_HOST), ('', True))
        self.assertEqual(tu_cai.may_dang_mo(gia), ('https', 'trang-la.example'))
        r = self.may_khach(tu_cai).post(dn, json={'mat_khau': 'test-password'}, headers=la)
        self.assertEqual(r.status_code, 200, r.text)

    def test_on_cloud_run_the_client_address_comes_from_the_hop_set_by_proxy_hops(self):
        """Gọi thẳng Cloud Run: PROXY_HOPS=1, đọc phần tử cuối. Có Application Load Balancer phía trước: PROXY_HOPS=2. Chưa đặt
        thì như trước (phần tử đầu, khách tự đổi được) và trang Bảo mật báo Cần làm."""
        class YeuCau:
            def __init__(self, xff=None):
                self.headers = Headers(headers={'x-forwarded-for': xff} if xff else {})
                self.client = type('C', (), {'host': '169.254.1.1'})()       # máy trung gian của Cloud Run, mọi khách như nhau
        chua_dat, mot = self.cloud_run(), self.cloud_run(PROXY_HOPS='1')
        hai = self.cloud_run(sqlite=False, PROXY_HOPS='2')
        self.assertEqual([(b.SAU_PROXY, b.SO_PROXY) for b in (chua_dat, mot, hai)], [(True, 0), (True, 1), (True, 2)])
        self.assertEqual(chua_dat.dia_chi_khach(YeuCau(self.XFF_THANG)), '198.51.100.23')
        self.assertEqual(mot.dia_chi_khach(YeuCau(self.XFF_THANG)), '203.0.113.7')
        self.assertEqual(mot.dia_chi_khach(YeuCau('203.0.113.7')), '203.0.113.7')               # khách không tự gửi gì
        self.assertEqual(hai.dia_chi_khach(YeuCau(self.XFF_QUA_CAN_BANG_TAI)), '203.0.113.7')
        self.assertEqual(hai.dia_chi_khach(YeuCau('203.0.113.7, 192.0.2.10')), '203.0.113.7')
        for ban in (chua_dat, mot, hai):
            self.assertEqual(ban.dia_chi_khach(YeuCau()), '169.254.1.1')                       # không có tiêu đề

        # Cả đường đi: đăng nhập rồi xem trang Bảo mật.
        for ban, ip, dat in ((chua_dat, '198.51.100.x', False), (mot, '203.0.113.x', True)):
            with self.subTest(so_chang=ban.SO_PROXY):
                c = self.may_khach(ban)
                r = c.post('/api/nhan-vien/dang-nhap', json={'mat_khau': 'test-password'}, headers={'X-Forwarded-For': self.XFF_THANG})
                self.assertEqual(r.status_code, 200, r.text)
                du = c.get('/api/nhan-vien/bao-mat').json()
                self.assertEqual(du['dang_nhap'][0]['ip'], ip)
                muc = next(x for x in du['cai_dat'] if x['ten'].startswith('Đọc đúng địa chỉ'))
                self.assertEqual(muc['dat'], dat)
                self.assertIn('PROXY_HOPS=1', muc['cach'])
                self.assertIn('PROXY_HOPS=2', muc['cach'])


class CaiDatTests(unittest.TestCase):
    def test_blank_studio_name_or_reply_time_falls_back_to_the_default(self):
        """Tên studio, thời gian hẹn trả lời khai báo mà để trống (bảng biến môi trường cho phép) thì dùng mặc định như
        STUDIO_CONTACT, không để trang khách hiện câu thiếu chữ; đặt giá trị thì dùng giá trị đó (bỏ khoảng trắng hai đầu)."""
        for trong_ten, trong_hen in (('  ', ''), ('', '   ')):
            trong = nap_may_chu({'STUDIO_NAME': trong_ten, 'REPLY_WITHIN': trong_hen})
            self.assertEqual((trong.TEN_STUDIO, trong.HEN_PHAN_HOI), ('B PRODUCTIONS', 'một ngày làm việc'))
        dat = nap_may_chu({'STUDIO_NAME': ' Studio Thử ', 'REPLY_WITHIN': ' hai ngày làm việc '})
        self.assertEqual((dat.TEN_STUDIO, dat.HEN_PHAN_HOI), ('Studio Thử', 'hai ngày làm việc'))

    def test_blank_data_dir_falls_back_to_the_default_folder(self):
        """DATA_DIR khai báo mà để trống (dòng "DATA_DIR=" trong .env, docker -e DATA_DIR=) thì dùng thư mục mặc định du-lieu/
        như chưa đặt. Trước đây Path("") là thư mục đang chạy: máy chủ mở một tệp SQLite trống mới ở đó, phiếu cũ như biến mất.
        Nạp với DATABASE_URL giả (bước tạo bảng lúc nạp đi qua kết nối giả) để không mở tệp dữ liệu nào trên máy."""
        mac_dinh = Path(TEP_MAY_CHU).parent / 'du-lieu'
        for gia_tri in ('', '   '):
            self.assertEqual(nap_may_chu({'DATA_DIR': gia_tri, 'DATABASE_URL': CloudRunTests.DB}).THU_MUC_DU_LIEU, mac_dinh)
        rieng = Path(tempfile.gettempdir()) / 'du-lieu-thu'
        self.assertEqual(nap_may_chu({'DATA_DIR': f' {rieng} ', 'DATABASE_URL': CloudRunTests.DB}).THU_MUC_DU_LIEU, rieng)


if __name__ == '__main__':
    unittest.main()
