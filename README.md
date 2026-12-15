[![AI-bproduction · Sản xuất video · Đặng Gia Khánh](docs/images/portfolio-cover.jpg)](https://giakhanh22102004abcd-cmyk.github.io/#du-an-video)

# AI-bproduction · Từ phiếu yêu cầu đến bản dựng video

[Portfolio](https://giakhanh22102004abcd-cmyk.github.io/) · [Dự án trên website](https://giakhanh22102004abcd-cmyk.github.io/#du-an-video) · [Nhật ký dự án](https://app.notion.com/p/AI-bproduction-6369a2d4506982c6b500813897f9d177) · [CV PDF](https://giakhanh22102004abcd-cmyk.github.io/assets/Dang-Gia-Khanh-CV.pdf)

**Khách đã gửi ảnh sản phẩm, sao bản dựng vẫn sai nhãn?** AI-bproduction tách ảnh sản phẩm, logo, ảnh phong cách và ảnh chụp màn hình ngay khi nhận yêu cầu. Người dựng xem lại ảnh và chỉ dẫn của từng cảnh trước khi gọi mô hình, sau đó duyệt từng phiên bản của cảnh trước khi xuất phim.

**Đặng Gia Khánh** · Phụ trách bộ phận AI tại B Productions · Python, PostgreSQL, Vertex AI, Gemini, Veo, FFmpeg

## Kết quả và phạm vi

Khách điền phiếu cho **9 loại video** bằng [tiếng Việt, Nhật hoặc Anh](web-b-productions/web/ngon-ngu.js). Người dựng kiểm tra chỉ dẫn trước khi gọi mô hình, sau đó duyệt từng cảnh.

| Hạng mục | Số lượng |
| --- | ---: |
| [Câu hỏi dùng chung](web-b-productions/cau_hoi.json) | 60 |
| [Loại lỗi cần rà soát](OpenMontage/workshop/control.py) | **32** |
| [Tiêu chí duyệt mỗi cảnh](OpenMontage/workshop/quality.py) | 5 |

Các lỗi có hai mức chặn và cảnh báo. Khi duyệt cảnh, người dựng kiểm tra sản phẩm, chuyển động, chữ, tính nhất quán và yêu cầu riêng của góc quay.

[Ngày 05/12/2026](https://github.com/giakhanh22102004abcd-cmyk/AI-bproduction/blob/1c731174b21e6edbafdd672b9ce66dd4ae856861/README.md#kiểm-thử), [bộ kiểm thử web](web-b-productions/README.md#13-kiểm-thử) ghi nhận **182 ca đạt, 3 ca bỏ qua** do thiếu OpenCV để đọc mã QR. Nhóm dùng SQLite tạm và mô phỏng các cuộc gọi Vertex AI. Chất lượng hình ảnh, chi phí mỗi phim và số lần khách yêu cầu sửa cần được đo riêng khi làm phim thật.

## Cách kiểm chứng

1. Trong `cau_hoi.json`, kiểm tra `loai` và `cau_hoi`. Phiên bản ngày 04/12/2026 gán 24–28 câu cho mỗi loại video. Điều kiện hiển thị quyết định câu nào thực sự xuất hiện trên phiếu.
2. Trong `control.py`, tìm `BLOCK` và `WARN`. Ví dụ, khách từ chối dùng AI thì hệ thống chặn yêu cầu. Chữ trong ngoặc kép được đánh dấu để người dựng xem lại. Một số quy tắc thay đổi mức độ theo ngữ cảnh.
3. Trong `quality.py`, đọc `CRITERIA` và cách xử lý trường hợp chưa chắc chắn. Đối chiếu [báo cáo rà soát](docs/DANH_GIA.md) để biết lỗi nào đã có kiểm thử và bước nào còn cần thử với mô hình thật.

<details>
<summary>Xem phiếu chọn loại video và màn hình duyệt cảnh</summary>

![Chọn loại video](docs/screenshots/03-chon-loai-video.png)

![Kiểm định cảnh quay theo năm tiêu chí](docs/screenshots/19-xuong-duyet-take.png)

</details>

[Thư viện ảnh giao diện](docs/screenshots/) dùng thương hiệu và thông tin khách hàng giả lập.

## Quy trình sản xuất

```mermaid
flowchart TD
    A["Khách gửi phiếu và ảnh"] --> B["Nhân viên đối chiếu yêu cầu"]
    B -->|Đã duyệt| C["Xưởng lập kịch bản phân cảnh"]
    C --> D{"Cách dựng cảnh"}
    D -->|Dùng AI| E["Kiểm tra ảnh và câu lệnh"]
    E --> F["Tạo phiên bản cảnh"]
    D -->|Dùng ảnh gốc| G["Dựng trực tiếp bằng FFmpeg"]
    F --> H["Duyệt theo năm tiêu chí"]
    G --> H
    H -->|Cần sửa| C
    H -->|Đạt| I["Ghép chữ, logo và âm thanh rồi xuất phim"]
```

**Điểm quyết định nằm ở vai trò của từng ảnh.** Với cảnh giới thiệu sản phẩm, người dựng chọn ảnh thật để tạo khung đầu. Logo được ghép khi xuất phim. Phần hướng dẫn thao tác trên màn hình có thể dựng trực tiếp từ ảnh chụp để giữ nguyên nội dung.

| Loại ảnh | Mục đích | Tối đa |
| --- | --- | ---: |
| Sản phẩm, địa điểm | Đối chiếu mẫu thật | 6 |
| Logo | Ghép khi xuất phim | 1 |
| Phong cách | Màu và ánh sáng | 3 |
| Màn hình | Dựng từ ảnh gốc | 4 |

Giới hạn trên tính theo số ảnh trong mỗi phiếu. Với ảnh sản phẩm, cần đối chiếu hình dáng, màu sắc và nhãn. Logo được ghép ở góc phim hoặc màn kết.

Xem [công thức dựng](docs/CONG_THUC_DUNG.md), [hướng dẫn Xưởng](OpenMontage/HUONG-DAN-XUONG-DUNG.md) và [tài liệu web](web-b-productions/README.md).

## Chạy thử trên máy

Mở hai cửa sổ PowerShell từ thư mục gốc. Dùng môi trường Python riêng cho từng ứng dụng. Các lệnh dưới đây khởi động giao diện cục bộ. Chỉ cấu hình dịch vụ tạo phim khi cần chạy tác vụ trả phí.

### Web nhận yêu cầu

Cài Python 3.12. Đặt mật khẩu quản trị riêng trước khi khởi động máy chủ.

```powershell
Set-Location web-b-productions
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
$env:ADMIN_PASSWORD = "<mật khẩu dài, có chữ và số>"
python -m uvicorn may_chu:app --host 127.0.0.1 --port 8000
```

Mở [trang khách](http://127.0.0.1:8000) hoặc [trang nhân viên](http://127.0.0.1:8000/nhan-vien). Khi chưa đặt `DATABASE_URL`, dữ liệu mẫu nằm trong SQLite tại thư mục `du-lieu/`.

### Xưởng dựng phim

Xưởng cần Python 3.11 trở lên, FFmpeg và FFprobe phiên bản 7 trở lên trong `PATH`.

```powershell
Set-Location OpenMontage
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r workshop/requirements.txt
.\.venv\Scripts\python.exe -m workshop serve --port 8767
```

Mở [Xưởng](http://127.0.0.1:8767/workshop). Để chuyển hồ sơ đã duyệt từ web, đặt `XUONG_URL` trỏ tới Xưởng và cấu hình cùng một khóa bí mật ở `XUONG_TOKEN` phía web và `XDP_INTAKE_TOKEN` phía Xưởng.

<details>
<summary>Cấu hình triển khai</summary>

### Web

| Biến | Công dụng |
| --- | --- |
| `ADMIN_PASSWORD` | Mật khẩu nhân viên |
| `SECRET_KEY` | Ký phiên đăng nhập |
| `DATABASE_URL` | Kết nối PostgreSQL |
| `DATA_DIR` | Thư mục SQLite và ảnh |
| `APPROVER_PASSWORD` | Mã duyệt hồ sơ |
| `XUONG_URL` | Địa chỉ Xưởng |
| `XUONG_TOKEN` | Khóa kết nối Xưởng |
| `DRAFT_DAYS` | Số ngày giữ bản nháp |
| `COOKIE_SECURE` | Cookie qua HTTPS |
| `TRUST_PROXY` | Tin cậy proxy |
| `PROXY_HOPS` | Số proxy trung gian |

- **Khi chạy cục bộ**, đặt `ADMIN_PASSWORD`. Web dùng SQLite trong `du-lieu/` nếu chưa cấu hình cơ sở dữ liệu riêng.
- **Khi triển khai**, đặt thêm `SECRET_KEY` và `DATABASE_URL`. Với proxy HTTPS khác Cloud Run, Vercel và Render, cấu hình `COOKIE_SECURE` cùng `TRUST_PROXY`. Máy chủ nhận diện ba nền tảng trên tự động.
- **Trên Cloud Run**, đặt `PROXY_HOPS` theo số máy trung gian thêm địa chỉ vào `X-Forwarded-For`. Dùng `1` khi gọi trực tiếp, `2` nếu qua bộ cân bằng tải.
- **Bản nháp** chưa gửi cùng ảnh đính kèm sẽ bị xóa sau 30 ngày không thay đổi theo cấu hình mặc định.
- **Thông tin hiển thị** tùy chỉnh qua `STUDIO_CONTACT`, `ZALO_LINK`, `REPLY_WITHIN` và `STUDIO_NAME`. Mã người duyệt và kết nối Xưởng là tùy chọn.

### Xưởng

| Biến | Công dụng |
| --- | --- |
| `XDP_PASSWORD` | Mật khẩu đăng nhập |
| `XDP_HOST` | Địa chỉ máy chủ |
| `XDP_PORT` | Cổng truy cập |
| `XDP_COOKIE_SECURE` | Cookie qua HTTPS |
| `XDP_ALLOWED_HOSTS` | Máy chủ được phép |
| `XDP_INTAKE_TOKEN` | Khóa nhận hồ sơ |
| `XDP_HOME` | Thư mục cài đặt |

Mặc định, Xưởng chạy tại `127.0.0.1:8767` và dùng thư mục `%LOCALAPPDATA%\XuongDungPhim`. Đặt mật khẩu khi mở truy cập từ ngoài máy. Nếu dùng reverse proxy HTTPS, cấu hình cookie và danh sách máy chủ được phép. Khóa nhận hồ sơ phải khớp với `XUONG_TOKEN` của web.

Khi dùng Vertex AI, đặt `GOOGLE_APPLICATION_CREDENTIALS` trỏ đến thông tin xác thực tài khoản dịch vụ và `GOOGLE_CLOUD_PROJECT` cho dự án Google Cloud.

Web có [hướng dẫn cấu hình](web-b-productions/README.md#7-cấu-hình) và [Dockerfile](web-b-productions/Dockerfile). Sau khi sửa tệp CSS hoặc JavaScript, chạy `python cong-cu/dong_goi.py` trong thư mục `web-b-productions` với esbuild và Playwright Chromium.

</details>

### Kiểm thử

Chạy mỗi nhóm lệnh trong thư mục của ứng dụng tương ứng, sau khi tạo môi trường riêng. Bộ kiểm thử web dùng SQLite tạm. Ba ca đọc mã QR cần OpenCV và hai ca chạy mã trên trang cần Node.js.

```powershell
# Trong web-b-productions
.\.venv\Scripts\python.exe -m pip install -r requirements-test.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

```powershell
# Trong OpenMontage
.\.venv\Scripts\python.exe -m pip install pytest
.\.venv\Scripts\python.exe -m pytest tests/workshop -q
```

Báo cáo của [Xưởng](docs/DANH_GIA.md#7-kiểm-định-take-chữ-ghép-mẫu-dựng) được ghi riêng với kiểm thử web.

## Giới hạn và tài liệu

- Các quy tắc kiểm tra câu lệnh dựa trên từ khóa nên có thể cảnh báo nhầm hoặc bỏ sót. Người dựng cần đối chiếu hình với yêu cầu của khách.
- Phần kiểm định bằng AI và việc dùng ảnh tham chiếu trực tiếp cần kiểm tra thêm với dịch vụ thật. [Báo cáo](docs/DANH_GIA.md#10-những-gì-chưa-kiểm-chứng-được) ghi rõ phạm vi đã thử.
- Bản dịch cần người bản ngữ duyệt. Phiếu hiện chưa thu văn bản đồng ý của người xuất hiện trong video.
- Kiểm tra [tài liệu Veo](https://docs.cloud.google.com/vertex-ai/generative-ai/docs/model-reference/veo-video-generation), [bảng giá](https://cloud.google.com/model-garden/pricing) và hóa đơn của dự án trước khi báo giá. Giữ khóa dịch vụ, ảnh và yêu cầu thật ngoài kho mã.

Xưởng phát triển trên [OpenMontage](https://github.com/calesthio/OpenMontage). Thư mục `OpenMontage/` giữ [giấy phép GNU AGPL-3.0](OpenMontage/LICENSE) và đường dẫn mã nguồn trong giao diện. Thư mục `web-b-productions/` chưa công bố giấy phép riêng.

[Tham khảo cấu trúc thư mục và tài liệu kỹ thuật ở bản trước](https://github.com/giakhanh22102004abcd-cmyk/AI-bproduction/blob/1c731174b21e6edbafdd672b9ce66dd4ae856861/README.md#cấu-trúc-thư-mục)

---

[Đặng Gia Khánh](https://giakhanh22102004abcd-cmyk.github.io/) · [Liên hệ](https://giakhanh22102004abcd-cmyk.github.io/#lien-he) · [GitHub](https://github.com/giakhanh22102004abcd-cmyk)
