# Cloud Run: gcloud run deploy (xem README, mục Cloud Run). Cổng lấy từ biến PORT do Cloud Run đặt.

# Bước 1 chỉ để đặt lại quyền tệp. Quyền tệp trong ngữ cảnh build tùy nơi dựng (mã tải lên Cloud Build từ Windows, máy có
# umask chặt…): có thể ai cũng ghi được, hoặc người khác không đọc được. Sau bước này chỉ root ghi được, mọi người đọc được.
FROM python:3.12-slim AS ma-nguon
COPY . /app
RUN chmod -R u=rwX,go=rX /app

FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PORT=8080
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
# Mã nguồn, web/ và thư viện thuộc root: người dùng chạy web chỉ đọc, không sửa được.
COPY --from=ma-nguon /app /app
# Người dùng riêng may-chu, không phải root: UID và GID cố định 10001, không có shell đăng nhập, không có thư mục nhà.
# Khi chạy, máy chủ chỉ ghi vào hai chỗ:
#   - DATA_DIR (mặc định /app/du-lieu): tệp SQLite khi không đặt DATABASE_URL. Cloud Run dùng Cloud SQL nên không ghi ở đây.
#     Đặt DATA_DIR sang thư mục khác hoặc gắn ổ đĩa vào đó thì thư mục đó phải ghi được bởi UID 10001.
#   - /tmp: ảnh tải lên lớn hơn 1 MB, tệp tạm khi xuất Excel.
# web/da-nen/ chỉ được đọc (cong-cu/dong_goi.py tạo sẵn khi phát triển); có PYTHONDONTWRITEBYTECODE nên không ghi __pycache__.
RUN groupadd --gid 10001 may-chu \
 && useradd --uid 10001 --gid 10001 --no-create-home --home-dir /nonexistent --shell /usr/sbin/nologin --no-log-init may-chu \
 && install -d -o 10001 -g 10001 -m 700 /app/du-lieu
USER 10001:10001
# Người dùng thường có thể không được mở cổng dưới 1024 (tùy nơi chạy): giữ PORT từ 1024 trở lên, mặc định 8080.
# Docker tự hỏi /api/suc-khoe: máy chủ còn trả lời và còn nối được cơ sở dữ liệu (đường này chạy SELECT 1).
# Cloud Run bỏ qua HEALTHCHECK, dùng probe của riêng nó (startup probe mặc định, liveness probe nếu đặt khi deploy).
HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
    CMD ["python", "-c", "import http.client, os; c = http.client.HTTPConnection('127.0.0.1', int(os.environ.get('PORT', '8080')), timeout=4); c.request('GET', '/api/suc-khoe'); raise SystemExit(c.getresponse().status != 200)"]
CMD exec uvicorn may_chu:app --host 0.0.0.0 --port ${PORT}
