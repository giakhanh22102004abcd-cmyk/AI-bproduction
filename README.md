<div align="center">

# AI-bproduction

**Hệ thống làm video quảng cáo AI: từ phiếu yêu cầu của khách tới phim xuất bản**

[Bài viết đầy đủ trên Notion](https://www.notion.so/42dadf769ce0818b8064dafd9a3b1eed) · [Hồ sơ tác giả](https://github.com/giakhanh22102004abcd-cmyk) · Vai trò: **Lead Bộ phận AI**

| **9** | **32** | **5** | **182** |
|:---:|:---:|:---:|:---:|
| loại video, 3 ngôn ngữ | loại lỗi prompt bị chặn | câu hỏi kiểm định take | kiểm thử web |

</div>

## Tóm tắt

Hệ thống gồm hai ứng dụng: web nhận yêu cầu (phiếu theo 9 loại video, ảnh theo vai trò, cổng duyệt của nhân viên) và xưởng dựng phim (storyboard, khung đầu từ ảnh thật, clip bằng Veo trên Vertex AI, kiểm định take, xuất phim). Nguyên tắc cốt lõi là kiểm soát trước khi trả tiền: prompt được soát theo 32 loại lỗi trước khi gọi mô hình trả phí, và mỗi take phải qua 5 câu hỏi kiểm định trước khi xuất.

## 1. Giới thiệu

**Bài toán.** Thu đủ thông tin của khách mà không nhắn qua lại nhiều lần; giữ đúng hình dáng sản phẩm thật trong video AI; tránh tốn tiền cho những lần gọi mô hình hỏng.

**Mục tiêu.**

1. Phiếu theo 9 loại video, 3 ngôn ngữ, ảnh gắn vai trò.
2. Sản phẩm trong clip đúng với ảnh thật.
3. Chặn lỗi prompt trước khi trả phí.
4. Kiểm định từng take trước khi xuất.

## 2. Phương pháp và kiến trúc

- **Web nhận yêu cầu:** Python, Starlette, SQLite hoặc PostgreSQL, Cloud Run.
- **Xưởng dựng phim:** khung đầu từ ảnh thật, clip Veo/Gemini, dựng từ ảnh thật bằng FFmpeg khi không cần AI.
- **Kiểm soát prompt:** 32 loại lỗi mức chặn hoặc lưu ý; vượt phải ghi lý do.
- **Xuất phim:** chữ ghép (không bao giờ xin mô hình vẽ chữ), chuyển cảnh, logo, 8 mẫu dựng.

## 3. Kết quả

| Hạng mục | Kết quả |
|---|---|
| Phiếu yêu cầu | 9 loại video, tiếng Việt, Nhật, Anh |
| Kiểm soát chi phí | 32 loại lỗi prompt chặn trước khi gọi mô hình |
| Kiểm thử web | 182 đạt, 3 bỏ qua |
| Bản xuất | có dấu vân tay để biết bản nào đã cũ |

## 4. Giới hạn và hướng tiếp theo

**Giới hạn.**

- Prompt mới và AI soi take mới thử bằng bộ giả lập.
- Chưa tự khớp điểm cắt với nhịp nhạc.
- Bản dịch cần người bản ngữ đọc lại.

**Hướng tiếp theo.**

1. Chạy toàn bộ khâu kiểm định trên Vertex AI thật.
2. Khớp điểm cắt với nhịp nhạc.
3. Thu văn bản đồng ý của người xuất hiện.

## 5. Tài liệu tham khảo

1. Google Cloud. *Veo on Vertex AI: video generation model reference.*
2. Google Cloud. *Generate videos from an image.*
3. Google Cloud (2025). *The ultimate prompting guide for Veo 3.1.*
4. Google Cloud (2025). *The ultimate prompting guide for Nano Banana.*
5. calesthio. *OpenMontage.* GitHub.

Đánh giá chi tiết: [docs/DANH_GIA.md](docs/DANH_GIA.md) · Công thức dựng: [docs/CONG_THUC_DUNG.md](docs/CONG_THUC_DUNG.md).

---

## 6. Phụ lục kỹ thuật

Cài đặt, cách dùng, cấu trúc mã nguồn và kiểm thử.

### Tổng quan sản phẩm

<div align="center">

<img src="web-b-productions/web/logo-b-productions.png" alt="B PRODUCTIONS" width="240">


**Hệ thống làm video AI của B PRODUCTIONS: từ phiếu yêu cầu của khách tới phim xuất bản,
có kiểm soát prompt trước khi trả tiền gọi model và kiểm định từng take trước khi xuất.**

[Đánh giá chi tiết](docs/DANH_GIA.md) · [Công thức dựng](docs/CONG_THUC_DUNG.md) ·
[Web nhận yêu cầu](web-b-productions/README.md) · [Hướng dẫn Xưởng dựng phim](OpenMontage/HUONG-DAN-XUONG-DUNG.md)

</div>

![Trang chủ web nhận yêu cầu](docs/screenshots/01-trang-chu.jpg)

### Mục lục

- [Tổng quan](#tổng-quan)
- [Điểm nổi bật](#điểm-nổi-bật)
- [Ảnh giao diện](#ảnh-giao-diện)
- [Kiến trúc](#kiến-trúc)
- [Cấu trúc thư mục](#cấu-trúc-thư-mục)
- [Chạy nhanh](#chạy-nhanh)
- [Cấu hình](#cấu-hình)
- [Quy trình làm một phim](#quy-trình-làm-một-phim)
- [Đầu vào: bộ câu hỏi và vai trò ảnh](#đầu-vào-bộ-câu-hỏi-và-vai-trò-ảnh)
- [Prompt hình ảnh và khâu kiểm soát](#prompt-hình-ảnh-và-khâu-kiểm-soát)
- [Kiểm định, chữ ghép, mẫu dựng](#kiểm-định-chữ-ghép-mẫu-dựng)
- [Kiểm thử](#kiểm-thử)
- [Triển khai](#triển-khai)
- [Chi phí model](#chi-phí-model)
- [Giới hạn và lộ trình](#giới-hạn-và-lộ-trình)
- [Dự án liên quan](#dự-án-liên-quan)
- [Giấy phép](#giấy-phép)
- [Nguồn tham khảo](#nguồn-tham-khảo)

### Tổng quan

Kho mã gồm hai ứng dụng chạy độc lập và nối với nhau bằng một khóa chung:

| Thư mục | Ứng dụng | Công nghệ | Người dùng |
|---|---|---|---|
| [`web-b-productions/`](web-b-productions/) | **Web nhận yêu cầu**: trang giới thiệu, thư viện video mẫu, phiếu yêu cầu theo loại video, trang nhân viên, hồ sơ thông tin có cổng duyệt | Python 3.12, Starlette, SQLite hoặc PostgreSQL; chạy trên Google Cloud Run (hoặc Vercel, Render) | Khách hàng, nhân viên kinh doanh, người duyệt |
| [`OpenMontage/workshop/`](OpenMontage/workshop/) | **Xưởng dựng phim**: storyboard, tạo khung đầu và clip bằng AI, dựng từ ảnh thật, kiểm định take, chữ ghép, mẫu dựng, xuất phim | Python 3.11 trở lên, FFmpeg 7 trở lên, Vertex AI (Gemini, Nano Banana, Veo, Gemini Omni); dựa trên [OpenMontage](https://github.com/calesthio/OpenMontage) | Người dựng phim |

Khách điền phiếu trên web; nhân viên lập hồ sơ, đối chiếu, duyệt rồi bấm **Gửi sang Xưởng**. Xưởng nhận cả câu trả lời lẫn
ảnh (kèm vai trò của từng ảnh), mở sẵn dự án với đề bài sản xuất và danh sách yêu cầu phải có trong phim.

### Điểm nổi bật

- **Phiếu theo 9 loại video**, 3 ngôn ngữ (Việt, Nhật, Anh), lưu nháp, khôi phục khi mất mạng; loại mới
  **"Hướng dẫn, kỹ thuật, khoa học"** hỏi các bước theo đúng thứ tự và người duyệt chuyên môn.
- **Ảnh theo vai trò**: ảnh thật của sản phẩm, logo, ảnh phong cách, ảnh chụp màn hình (tối đa 14 ảnh). Vai trò đi theo hồ sơ
  sang Xưởng, nên logo không bao giờ bị gửi cho model và ảnh phong cách không bị dùng như sản phẩm.
- **Hồ sơ tự đối chiếu** câu trả lời với ảnh đã gửi và nhắc nhân viên hỏi lại khách trước khi sản xuất.
- **Prompt hình ảnh có nhãn**: nói rõ từng ảnh kèm theo là gì, ràng buộc của góc đặt trước, Veo chỉ nhận tiếng Anh, không bao
  giờ xin model vẽ chữ.
- **Kiểm soát trước khi trả tiền**: 32 loại lỗi, mức **chặn** hoặc **lưu ý**; gửi vượt phải ghi lý do và được lưu lại; xem
  trước đúng prompt sẽ gửi.
- **Dựng từ ảnh thật** cho màn hình ứng dụng, tài liệu: không gọi model, không tốn tiền, chữ và giao diện giữ nguyên.
- **Kiểm định take** bằng 5 câu hỏi (sản phẩm, vật lý, chữ do AI vẽ, nhất quán, tiêu chí của góc); xuất phim dừng khi có take
  không đạt.
- **Chữ ghép, chuyển cảnh, logo, màn kết** làm ở bước xuất phim; **8 mẫu dựng** đo từ video quảng cáo thật.
- **Bản xuất có dấu vân tay**: biết ngay bản nào đã cũ so với bản dựng hiện tại.

### Ảnh giao diện

Ảnh chụp với dữ liệu mẫu bịa (thương hiệu "Lam Ngọc", khách hàng mẫu), không có thông tin khách thật. Toàn bộ 27 ảnh ở
[`docs/screenshots/`](docs/screenshots/).

| Web nhận yêu cầu | |
|---|---|
| ![Chọn loại video](docs/screenshots/03-chon-loai-video.png) | ![Phần Hình ảnh trong video](docs/screenshots/04-phieu-hinh-anh.png) |
| Bước đầu của phiếu: 9 loại video | Phần "Hình ảnh trong video" với ô ảnh theo vai trò |
| ![Danh sách yêu cầu của nhân viên](docs/screenshots/10-nhan-vien-danh-sach.png) | ![Bộ câu hỏi](docs/screenshots/13-nhan-vien-bo-cau-hoi.png) |
| Trang nhân viên: danh sách yêu cầu | Sửa bộ câu hỏi trên trang, lựa chọn quan trọng được bảo vệ |

![Lưu ý hình ảnh cần hỏi lại khách](docs/screenshots/11-nhan-vien-luu-y-hinh-anh.png)
*Hồ sơ thông tin tự đối chiếu câu trả lời với ảnh khách đã gửi.*

| Xưởng dựng phim | |
|---|---|
| ![Storyboard](docs/screenshots/14-xuong-storyboard.png) | ![Xem prompt sẽ gửi](docs/screenshots/15-xuong-loi-nhac-hinh-anh.png) |
| Storyboard, kiểm soát prompt và kiểm định của từng góc | Xem đúng prompt khung đầu, prompt clip và ảnh kèm trước khi trả tiền |
| ![Dựng từ ảnh thật](docs/screenshots/18-xuong-dung-tu-anh-that.png) | ![Kiểm định take](docs/screenshots/19-xuong-duyet-take.png) |
| Sửa góc: ảnh kèm theo vai trò, dựng từ ảnh thật | Kiểm định take theo 5 câu hỏi |
| ![Mẫu dựng](docs/screenshots/20-xuong-cong-thuc-dung.png) | ![Bản xuất](docs/screenshots/23-xuong-ban-xuat.png) |
| Chọn và áp mẫu dựng | Bản xuất, nhãn "Đúng bản dựng hiện tại" |

![Khung hình phim mẫu](docs/screenshots/27-phim-mau-khung-hinh.jpg)
*Một khung giữa mỗi góc của phim mẫu xuất từ Xưởng (clip mẫu tạo cục bộ, không phải clip của model).*

<details>
<summary>Thêm ảnh: phiếu đầy đủ, điện thoại, tiếng Nhật, tiếng Anh</summary>

| | |
|---|---|
| ![Phiếu hướng dẫn](docs/screenshots/06-phieu-huong-dan.png) | ![Phiếu trên điện thoại](docs/screenshots/07-phieu-dien-thoai.png) |
| Loại "Hướng dẫn, kỹ thuật, khoa học": các bước theo thứ tự | Phiếu trên điện thoại |
| ![Tiếng Anh](docs/screenshots/08-phieu-tieng-anh.png) | ![Tiếng Nhật](docs/screenshots/09-phieu-tieng-nhat.png) |
| Phiếu tiếng Anh | Phiếu tiếng Nhật |
| ![Yêu cầu của khách trong Xưởng](docs/screenshots/17-xuong-yeu-cau-khach.png) | ![Xưởng trên điện thoại](docs/screenshots/26-xuong-dien-thoai.png) |
| Danh sách yêu cầu của khách và góc đáp ứng | Xưởng trên điện thoại |

</details>

### Kiến trúc

```mermaid
flowchart LR
    K["Khách hàng"] -->|"phiếu, ảnh theo vai trò"| W["Web nhận yêu cầu"]
    W --> NV["Nhân viên: hồ sơ thông tin,<br/>đối chiếu hình ảnh, cổng duyệt"]
    NV -->|"gói ZIP và snapshot.json"| X["Xưởng dựng phim"]
    X --> SB["Storyboard và mẫu dựng"]
    SB --> KS{"Kiểm soát prompt"}
    KS -->|"đạt, hoặc vượt có lý do"| KD["Khung đầu từ ảnh thật<br/>Nano Banana"]
    KD --> CL["Clip<br/>Veo hoặc Gemini Omni"]
    SB -->|"màn hình, tài liệu"| AT["Dựng từ ảnh thật<br/>FFmpeg"]
    CL --> QC["Kiểm định take"]
    AT --> QC
    QC --> XP["Xuất phim: chữ ghép, chuyển cảnh,<br/>logo, màn kết, âm thanh"]
```

Vì sao khung đầu quan trọng: theo đường này model video nhận chữ cùng khung đầu và khung cuối. Sản phẩm trong clip đúng hay sai
được quyết định ở khung đầu, nên Xưởng dựng khung đầu từ ảnh thật của khách và chặn việc tạo clip có sản phẩm mà chưa có khung
đầu đó. Riêng Veo 3.1 và Veo 3.1 Fast, góc dài 8 giây, người dựng có thể chọn gửi thẳng tối đa 3 ảnh thật của sản phẩm làm ảnh
tham chiếu (`referenceImages`) thay cho khung đầu; model hay độ dài khác thì Xưởng tự quay về đường khung đầu
([docs/DANH_GIA.md, mục 4](docs/DANH_GIA.md#4-prompt-hình-ảnh-13-lỗi)).

### Cấu trúc thư mục

```text
AI-bproduction/
├── README.md                     # Tài liệu này
├── AGENTS.md                     # Quy ước làm việc trong kho (kho công khai: không ghi khóa, mật khẩu, địa chỉ máy chủ)
├── docs/
│   ├── DANH_GIA.md               # Đánh giá chi tiết: lỗi → nguyên nhân → đã sửa → còn lại
│   ├── CONG_THUC_DUNG.md         # Cách đọc 10 video mẫu và 8 mẫu dựng
│   └── screenshots/              # Ảnh giao diện hai web (dữ liệu mẫu)
├── web-b-productions/            # Web nhận yêu cầu
│   ├── may_chu.py                # Máy chủ Starlette: trang, API, phiếu, ảnh, trang nhân viên
│   ├── ho_so.py                  # Hồ sơ thông tin, bản chốt, gói ZIP, đối chiếu hình ảnh
│   ├── cau_hoi.json              # Bộ câu hỏi gốc: 60 câu, 9 loại video
│   ├── web/                      # HTML, CSS, JS, từ điển Nhật/Anh, gói nén da-nen/
│   ├── cong-cu/dong_goi.py       # Tạo lại gói nén JS/CSS sau khi sửa web/
│   ├── tests/                    # Kiểm thử máy chủ và trình duyệt
│   └── Dockerfile                # Ảnh chạy trên Cloud Run
└── OpenMontage/                  # Bộ công cụ OpenMontage (AGPL-3.0) và Xưởng dựng phim
    ├── workshop/
    │   ├── application.py        # API của Xưởng
    │   ├── planning.py           # Storyboard, prompt khung đầu và prompt clip
    │   ├── control.py            # Kiểm soát trước khi gửi model
    │   ├── quality.py            # Kiểm định take
    │   ├── titles.py             # Chữ ghép
    │   ├── recipes.py            # Mẫu dựng
    │   ├── brand.py, intake.py   # Hồ sơ khách, vai trò ảnh, cách kể theo loại video
    │   ├── media.py, jobs.py     # Dựng, xuất phim, lượt gọi model
    │   └── ui/                   # Giao diện (cùng nhận diện với web)
    ├── tests/workshop/           # Kiểm thử của Xưởng
    └── HUONG-DAN-XUONG-DUNG.md   # Hướng dẫn dùng Xưởng
```

### Chạy nhanh

#### Web nhận yêu cầu

Trên Windows: cài Python 3.12 rồi bấm đúp `web-b-productions/CHAY-WEB.bat` (lần đầu tự chép `.env.example` thành `.env` và
cài thư viện). Bằng dòng lệnh:

```powershell
cd web-b-productions
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
$env:ADMIN_PASSWORD = "<mật khẩu dài, có chữ và số>"
python -m uvicorn may_chu:app --host 127.0.0.1 --port 8000
```

Trang khách: `http://127.0.0.1:8000` · Trang nhân viên: `http://127.0.0.1:8000/nhan-vien`. Khi không đặt `DATABASE_URL`,
dữ liệu nằm trong SQLite ở `du-lieu/`.

#### Xưởng dựng phim

Cần Python 3.11 trở lên, FFmpeg và FFprobe bản 7 trở lên trong `PATH`.

```powershell
cd OpenMontage
python -m pip install -r workshop/requirements.txt
python -m workshop serve --port 8767
```

Mở `http://127.0.0.1:8767/workshop`, vào **Kết nối và cài đặt** để nhập Project ID Google Cloud và Service Account JSON (khóa
nằm trên máy, không đưa vào kho).

#### Nối web với Xưởng

Đặt cùng một khóa ngẫu nhiên ở hai bên: `XUONG_TOKEN` ở web và `XDP_INTAKE_TOKEN` ở Xưởng; `XUONG_URL` ở web là địa chỉ HTTPS
của Xưởng. Nút **Gửi sang Xưởng** xuất hiện ở hồ sơ đã duyệt.

### Cấu hình

**Web nhận yêu cầu** (đầy đủ ở [web-b-productions/README.md](web-b-productions/README.md#7-cấu-hình)):

| Biến | Bắt buộc | Ý nghĩa |
|---|---|---|
| `ADMIN_PASSWORD` | Có | Mật khẩu trang nhân viên |
| `SECRET_KEY` | Khi triển khai | Ký phiên đăng nhập |
| `DATABASE_URL` | Trên máy chủ | PostgreSQL; để trống thì dùng SQLite |
| `DATA_DIR` | Không | Thư mục SQLite và ảnh, mặc định `du-lieu/` |
| `STUDIO_CONTACT`, `ZALO_LINK`, `REPLY_WITHIN`, `STUDIO_NAME` | Không | Thông tin liên hệ hiển thị |
| `APPROVER_PASSWORD` | Không | Mã riêng của người duyệt hồ sơ |
| `XUONG_URL`, `XUONG_TOKEN` | Không | Nối với Xưởng dựng phim |
| `DRAFT_DAYS` | Không | Phiếu chưa gửi không thay đổi trong số ngày này thì tự xóa cùng ảnh; mặc định `30` như trang chính sách |
| `COOKIE_SECURE`, `TRUST_PROXY` | Sau proxy HTTPS khác Cloud Run, Vercel, Render | Cookie an toàn, đọc địa chỉ khách qua proxy; ba nơi kia máy chủ tự nhận ra |
| `PROXY_HOPS` | Trên Cloud Run | Số máy trung gian nối thêm vào `X-Forwarded-For` (gọi thẳng Cloud Run: `1`; có load balancer: `2`) |

**Xưởng dựng phim** (đầy đủ ở [HUONG-DAN-XUONG-DUNG.md](OpenMontage/HUONG-DAN-XUONG-DUNG.md)):

| Biến | Ý nghĩa |
|---|---|
| `GOOGLE_APPLICATION_CREDENTIALS`, `GOOGLE_CLOUD_PROJECT` | Service Account và dự án Google Cloud cho Vertex AI |
| `XDP_PASSWORD` | Mật khẩu đăng nhập Xưởng (bắt buộc khi mở ra ngoài máy) |
| `XDP_HOST`, `XDP_PORT` | Địa chỉ lắng nghe, mặc định `127.0.0.1:8767` |
| `XDP_COOKIE_SECURE`, `XDP_ALLOWED_HOSTS` | Chạy sau reverse proxy HTTPS |
| `XDP_INTAKE_TOKEN` | Khóa nhận hồ sơ từ web, trùng `XUONG_TOKEN` |
| `XDP_HOME` | Thư mục cài đặt, mặc định `%LOCALAPPDATA%\XuongDungPhim` |

### Quy trình làm một phim

1. **Khách điền phiếu** theo loại video: mục đích, người xem, nội dung, hình thức, phần "Hình ảnh trong video", thời gian và
   chi phí, liên hệ; gửi ảnh vào đúng ô của từng vai trò.
2. **Nhân viên lập hồ sơ thông tin**: xác nhận hoặc đánh dấu cần hỏi lại từng câu, đọc phần lưu ý hình ảnh, gửi duyệt.
3. **Người duyệt** duyệt, yêu cầu sửa hoặc từ chối (cổng duyệt 01). Bản chốt có mã băm, tải được gói ZIP.
4. **Gửi sang Xưởng**: Xưởng mở dự án với đề bài sản xuất, danh sách yêu cầu, ảnh theo vai trò, logo, các bước của khách.
5. **Lập storyboard** (có thể chọn mẫu dựng); khâu kiểm soát rà từng góc.
6. **Tạo khung đầu** từ ảnh thật, xem và duyệt; **tạo clip**; góc màn hình, tài liệu thì **dựng từ ảnh thật**.
7. **Kiểm định take** theo 5 câu hỏi, chọn take dùng.
8. **Chữ ghép, âm thanh, logo, màn kết**; **xuất phim**, gửi khách duyệt.

### Đầu vào: bộ câu hỏi và vai trò ảnh

Bộ câu hỏi gốc ở [`web-b-productions/cau_hoi.json`](web-b-productions/cau_hoi.json): 60 câu, 9 loại video, mỗi loại 24 đến
28 câu, chia các phần Thông tin chung, Sản phẩm, Mục đích và người xem, Hình thức video, **Hình ảnh trong video**, Nội dung,
Thời gian và chi phí, Liên hệ.

| Vai trò ảnh | Ô trên phiếu | Tối đa | Xưởng dùng thế nào |
|---|---|:---:|---|
| Ảnh thật của sản phẩm, địa điểm | Câu 1, 21, 50, 53, 57 | 6 | Kèm khi tạo khung đầu (tối đa 3 ảnh mỗi khung) để giữ hình dáng, màu, nhãn; model lập storyboard xem trước tiên |
| Logo | Câu 49 | 1 | Chỉ ghép ở góc phim và màn kết; không bao giờ gửi cho model |
| Ảnh phong cách | Câu 55 | 3 | Chỉ lấy ánh sáng, màu, không khí; không làm khung đầu |
| Ảnh chụp màn hình | Câu 56 | 4 | Dựng từ ảnh thật; không gửi cho model làm khung đầu |

Những lựa chọn mà Xưởng và phần đối chiếu dựa vào đúng câu chữ (ví dụ "Không đồng ý" dùng AI, "Người thật của đơn vị",
"Không có màn hình nào") được bảo vệ: trang sửa câu hỏi không cho đổi tên hay xóa. Chi tiết và lý do từng câu ở
[docs/DANH_GIA.md, mục 6](docs/DANH_GIA.md#6-bộ-câu-hỏi-đầu-vào-chưa-khớp-khâu-dựng).

### Prompt hình ảnh và khâu kiểm soát

- **Prompt khung đầu** (Nano Banana): chia mục có nhãn; nói từng ảnh kèm theo đúng thứ tự là ảnh thật hay ảnh phong cách; nói
  đây là khung đầu của một clip; nhãn có sẵn trên sản phẩm giữ như ảnh, không thêm chữ mới; tên sản phẩm chỉ để hiểu ngữ cảnh,
  không đặt trong ngoặc kép.
- **Prompt clip** (Veo, Gemini Omni): bắt đầu đúng ở khung đầu, rồi chuyển động, máy quay, điểm kết; ràng buộc của góc đặt trước
  phần mô tả thương hiệu; Veo chỉ nhận các ô tiếng Anh và phần loại trừ qua `negativePrompt`. Góc gửi ảnh thật làm ảnh tham chiếu
  cho Veo 3.1 thì prompt nói từng ảnh là gì thay cho khung đầu; góc khác không nhắc tới ảnh tham chiếu.
- **Khâu kiểm soát** (`workshop/control.py`) chặn những gì chắc chắn làm hỏng phim (góc có sản phẩm mà khung đầu không dựng từ
  ảnh thật; số điện thoại, giá trong mô tả hình; cảnh trái với câu trả lời của khách về người xuất hiện; khách không đồng ý dùng
  AI…) và lưu ý những gì nên xem lại. Phần đọc chữ là luật từ khóa, có thể bắt nhầm hoặc bỏ sót.

13 lỗi prompt đã sửa, bảng mã kiểm soát đầy đủ và giới hạn của chúng ở
[docs/DANH_GIA.md, mục 4 và 5](docs/DANH_GIA.md#4-prompt-hình-ảnh-13-lỗi).

### Kiểm định, chữ ghép, mẫu dựng

- **Kiểm định take**: sản phẩm đúng mẫu; vật lý và chuyển động (màn hình liền, bàn phím, dây cắm, tay đủ ngón); không có chữ,
  logo do AI vẽ; nhất quán với storyboard; đạt tiêu chí của góc. AI soi khung hình cạnh ảnh thật và được trả lời "không chắc".
- **Chữ ghép**: lấy từ storyboard, sửa được, đi theo góc, nằm trong vùng an toàn của khung dọc; `|` xuống dòng, `^` dòng chữ
  nhỏ, `*từ*` nhấn mạnh.
- **Mẫu dựng** đo từ 10 video quảng cáo mẫu (chi tiết ở [docs/CONG_THUC_DUNG.md](docs/CONG_THUC_DUNG.md)):

| Mẫu dựng | Hợp với | Khung | Góc | Độ dài |
|---|---|:---:|:---:|:---:|
| Cận cảnh sang trọng | Mỹ phẩm, nước hoa, trang sức, đồng hồ | 9:16 | 11 | 15 s |
| Người mẫu xen sản phẩm | Làm đẹp, thời trang, phụ kiện | 9:16 | 17 | 15 s |
| Thực đơn cắt khớp | Đồ ăn, đồ uống, dòng sản phẩm nhiều mẫu | 9:16 | 6 | 12 s |
| Ánh sáng mềm | Nước hoa, chăm sóc da, quà tặng | 9:16 | 6 | 19 s |
| Động lực | Đồ uống, đồ ăn nhanh | 9:16 | 9 | 16 s |
| Phim ra mắt bộ sưu tập | Ra mắt sản phẩm, thiết bị | 16:9 | 18 | 29 s |
| Quay thật kèm thông tin | Chăm sóc cá nhân, đồ gia dụng | 9:16 | 12 | 19 s |
| Câu chuyện tông ấm | Sản phẩm thiên nhiên, thủ công, thực phẩm | 9:16 | 9 | 13 s |

### Kiểm thử

```powershell
# Web nhận yêu cầu
cd web-b-productions
python -m pip install -r requirements-test.txt
python -m unittest discover -s tests -v      # hoặc: python -m pytest tests -q (cần cài pytest)

# Xưởng dựng phim (cần pytest)
cd OpenMontage
python -m pytest tests/workshop -q
```

Kết quả ngày 05/12/2026: web **182 kiểm thử đạt, 3 bỏ qua** (đọc thử mã QR, cần OpenCV; chỉ chạy trên SQLite). Xưởng: số kiểm
thử mới nhất ghi ở [docs/DANH_GIA.md, mục 7](docs/DANH_GIA.md#7-kiểm-định-take-chữ-ghép-mẫu-dựng). Kiểm thử chạy trên
dữ liệu tạm, không đọc dữ liệu đang vận hành, không gọi model trả phí. Các kiểm thử trình duyệt của web (Playwright) ở
[web-b-productions/README.md, mục 13](web-b-productions/README.md#13-kiểm-thử).

### Triển khai

- **Web**: ảnh Docker trong `web-b-productions/Dockerfile` cho Google Cloud Run (cách khác: Vercel, Render); máy chủ chạy bằng
  tài khoản không phải root và từ chối khởi động ở ba nơi này nếu thiếu `DATABASE_URL` PostgreSQL. Đặt `PROXY_HOPS` đúng với số
  máy trung gian, rồi xem thẻ Bảo mật ở trang nhân viên để chắc địa chỉ khách được đọc đúng.
- **Sau khi sửa CSS, JS trong `web-b-productions/web/`**: chạy `python cong-cu/dong_goi.py` để tạo lại gói nén `web/da-nen/`
  (cần esbuild và Playwright Chromium). Gói nén cũ không khớp mã nguồn thì máy chủ dùng thẳng tệp gốc.
- **Xưởng**: giữ `XDP_HOST=127.0.0.1` và mở qua đường hầm SSH, hoặc đặt sau reverse proxy HTTPS với `XDP_PASSWORD`,
  `XDP_COOKIE_SECURE=1`, `XDP_ALLOWED_HOSTS`.
- **Kho công khai**: không ghi Project ID, địa chỉ máy chủ, mật khẩu hay khóa vào bất kỳ tệp nào.

### Chi phí model

Giá Veo trên Vertex AI, đọc tại [trang giá Model Garden](https://cloud.google.com/model-garden/pricing) ngày 04/12/2026
(đô la Mỹ):

| Model | Có tiếng, 720p | Có tiếng, 1080p | Có tiếng, 4K | Không tiếng, 720p | Không tiếng, 1080p | Không tiếng, 4K |
|---|:---:|:---:|:---:|:---:|:---:|:---:|
| Veo 3.1 | 0,40 | 0,40 | 0,60 | 0,20 | 0,20 | 0,40 |
| Veo 3.1 Fast | 0,10 | 0,12 | 0,30 | 0,08 | 0,10 | 0,25 |
| Veo 3.1 Lite | 0,05 | 0,08 | — | 0,03 | 0,05 | — |

Trang giá ghi đơn vị là "1 count" mà không nói một count là một giây hay một clip. Dự toán trong hộp báo giá của Xưởng chỉ để
tham khảo; số thật xem trong Cloud Billing của dự án. Giá Gemini Omni và Nano Banana chưa được đối chiếu trong lần rà soát này.

### Giới hạn và lộ trình

Đã biết, chưa làm (chi tiết và mức độ ở [docs/DANH_GIA.md, mục 8, 10, 11](docs/DANH_GIA.md#10-những-gì-chưa-kiểm-chứng-được)):

- Prompt mới, AI soi take và cơ chế thử lại mới được thử bằng bộ giả lập, chưa chạy trên Vertex thật.
- Ảnh tham chiếu (`referenceImages`) của Veo 3.1 mới thử bằng bộ giả lập; tiếng, độ dài của bản Fast và giá khi có ảnh tham
  chiếu chưa xác nhận.
- Chưa tự khớp điểm cắt với nhịp nhạc; chữ ghép chưa có hiệu ứng động kiểu Remotion, HyperFrames.
- Phiếu web chưa thu văn bản đồng ý của người xuất hiện. (Phiếu chưa gửi đã tự xóa sau 30 ngày không thay đổi, từ 05/12/2026.)
- Bản dịch tiếng Nhật, tiếng Anh cần người bản ngữ đọc lại.

### Dự án liên quan

| Dự án | Làm gì | Giấy phép | Liên quan ở đây |
|---|---|---|---|
| [OpenMontage](https://github.com/calesthio/OpenMontage) | Hệ thống sản xuất video bằng agent: pipeline, công cụ, kỹ năng dựng | AGPL-3.0 | Nền của Xưởng dựng phim |
| [MoneyPrinterTurbo](https://github.com/harry0703/MoneyPrinterTurbo) | Tạo video ngắn từ chủ đề: kịch bản, cảnh có sẵn, phụ đề, nhạc | MIT | Tham khảo luồng chữ thành video |
| [Remotion](https://github.com/remotion-dev/remotion) | Dựng video bằng React, kết xuất theo khung hình | Giấy phép riêng của Remotion | Hướng cho chữ động, chuyển cảnh |
| [HyperFrames](https://github.com/heygen-com/hyperframes) | Kết xuất HTML, CSS, JavaScript thành video, hướng tới agent AI (HeyGen) | Xem tệp LICENSE của dự án | Hướng cho chữ động, chuyển cảnh |

### Giấy phép

- `OpenMontage/` theo giấy phép **GNU AGPL-3.0** của dự án gốc ([OpenMontage/LICENSE](OpenMontage/LICENSE)). Xưởng phục vụ qua
  mạng, nên mã nguồn phải được cung cấp cho người dùng Xưởng; giao diện Xưởng có liên kết "Mã nguồn và giấy phép".
- `web-b-productions/` chưa có tệp giấy phép riêng.
- Ảnh trong `docs/screenshots/` dùng dữ liệu mẫu bịa. Kho không chứa khung hình, thương hiệu hay nhạc của các video mẫu đã học.

### Nguồn tham khảo

- Google Cloud: [Veo trên Vertex AI](https://docs.cloud.google.com/vertex-ai/generative-ai/docs/model-reference/veo-video-generation) ·
  [Veo 3.1](https://docs.cloud.google.com/vertex-ai/generative-ai/docs/models/veo/3-1-generate) ·
  [Tạo video từ ảnh](https://docs.cloud.google.com/vertex-ai/generative-ai/docs/video/generate-videos-from-an-image) ·
  [Tham số tạo video](https://docs.cloud.google.com/gemini-enterprise-agent-platform/reference/rest/Shared.Types/VideoGenerationModelParams) ·
  [Đầu vào tạo video](https://docs.cloud.google.com/gemini-enterprise-agent-platform/reference/rest/Shared.Types/VideoGenerationModelInstance) ·
  [Bảng giá Model Garden](https://cloud.google.com/model-garden/pricing)
- Hướng dẫn viết prompt: [Veo 3.1](https://cloud.google.com/blog/products/ai-machine-learning/ultimate-prompting-guide-for-veo-3-1) ·
  [Nano Banana](https://cloud.google.com/blog/products/ai-machine-learning/ultimate-prompting-guide-for-nano-banana) ·
  [Gemini image prompt guide](https://deepmind.google/models/gemini-image/prompt-guide/)
- Địa chỉ khách sau proxy (nguồn cộng đồng, không phải tài liệu chính thức của Cloud Run):
  [Google Developer forums](https://discuss.google.dev/t/cloud-run-which-client-ip-can-i-safely-use-for-rate-limiting/409611) ·
  [Datadog Security Labs](https://securitylabs.datadoghq.com/articles/challenges-with-ip-spoofing-in-cloud-environments/) ·
  [StackHawk](https://stackhawk.com/blog/do-you-trust-your-x-forwarded-for-header) ·
  [Cloud Run functions: headers](https://docs.cloud.google.com/functions/docs/reference/headers)
