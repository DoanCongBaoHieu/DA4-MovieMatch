# MovieMatch

MovieMatch là website khám phá và gợi ý phim của đồ án DA4. Người dùng có thể tìm một bộ phim cho buổi tối, xem những phim tương tự hoặc chọn phim phù hợp với gu của cả nhóm.

## Chức năng

- Tìm kiếm phim theo tên hoặc năm, lọc theo thể loại và sắp xếp theo mức phổ biến hoặc điểm MovieLens.
- Xem thông tin, poster và trailer khi TMDB có dữ liệu. Điểm và số lượt đánh giá lấy từ MovieLens.
- Xem tối đa 20 phim tương tự và lý do gợi ý; chọn từ 1–5 phim để nhận gợi ý cá nhân hoặc gợi ý nhóm. Nhóm có thể bình chọn nếu chưa chọn được phim chung.
- Dùng **Chọn giúp mình** để bốc phim theo hoàn cảnh xem. Đây là tính năng khám phá riêng, không phải kết quả của mô hình.
- Thành viên có thể lưu phim, đánh dấu yêu thích, xem lịch sử, đánh giá cá nhân và chọn gu tự động hoặc thủ công. Khách vẫn tìm kiếm và nhận gợi ý mà không cần đăng nhập; hệ thống không lưu lịch sử xem của khách.

## Công nghệ và cấu trúc

Ứng dụng dùng Python, FastAPI, Uvicorn, Jinja2, CSS và JavaScript thuần. SQLAlchemy và Psycopg kết nối PostgreSQL; Neon là một lựa chọn lưu trữ. Phần huấn luyện dùng pandas, NumPy, SciPy và scikit-learn trong môi trường riêng.

```text
app/
├── models/          Khai báo bảng PostgreSQL
├── repositories/    Truy vấn dữ liệu
├── routers/         Các tuyến web và API
├── security/        Xác thực, phiên và CSRF
├── services/        Nghiệp vụ, gợi ý và tích hợp TMDB
├── static/          CSS, JavaScript, font và ảnh
└── templates/       Mẫu Jinja2
da4_ml/              Xây dựng, đánh giá và kiểm thử mô hình
scripts/             Kiểm tra dữ liệu, nhập PostgreSQL và xuất bản xem thử
└── migrations/      Migration tài khoản, avatar, thư viện và gu phim
tests/               Kiểm thử ứng dụng
.env.example         Mẫu cấu hình, không có bí mật
requirements.txt     Thư viện chạy web
```

## Cách gợi ý phim

MovieMatch dùng **lọc cộng tác giữa các phim**. Từ các phim có ít nhất 10 lượt chấm, mô hình trừ điểm trung bình của mỗi người khỏi các điểm họ đã chấm để hiệu chỉnh khác biệt về thang điểm cá nhân. Mỗi phim là một vector thưa theo người đánh giá.

Mô hình tìm tối đa 60 ứng viên bằng cosine, loại phim đầu vào, cặp có độ tương đồng không dương và cặp có dưới 3 người chấm chung. Độ tương đồng được giảm trọng số bằng `min(số người chấm chung / 10, 1)`. Sau khi xếp hạng ổn định, mỗi phim giữ tối đa 20 láng giềng. Điểm tương đồng không phải điểm MovieLens hay xác suất thích phim. Phim thiếu láng giềng có thể dùng kết quả cùng thể loại, với nhãn riêng.

Gợi ý cá nhân cộng điểm từ các phim đầu vào; gợi ý nhóm kết hợp lựa chọn của từng người và đưa ra các đề cử để bình chọn. Web đọc bảng kết quả đã tính sẵn, không huấn luyện trong request hay khi khởi động. Xem [phương pháp và kết quả đánh giá](da4_ml/README.md) để biết cách chia train/test theo thời gian và đối chiếu với phương pháp ưu tiên phim phổ biến.

## Cài đặt

Từ thư mục gốc, tạo môi trường bằng Python 3.12 trở lên:

```sh
python -m venv .venv
```

Kích hoạt bằng `.\.venv\Scripts\Activate.ps1` trên PowerShell hoặc `source .venv/bin/activate` trên macOS/Linux, sau đó cài thư viện:

```sh
python -m pip install -r requirements.txt
```

Tạo `.env` từ [.env.example](.env.example). Không đưa tệp chứa giá trị thật lên Git. Có thể cấu hình cùng các biến dưới đây trực tiếp trong môi trường chạy web.

| Biến | Cấu hình |
| --- | --- |
| `DATA_SOURCE` | `postgres` cho ứng dụng đầy đủ; `local` đọc dữ liệu trên ổ đĩa. |
| `DATABASE_URL` | Chuỗi PostgreSQL cho web; có thể dùng URL pooler của Neon. Giữ các tham số TLS của nhà cung cấp. |
| `DIRECT_DATABASE_URL` | Kết nối PostgreSQL trực tiếp, chỉ cần cho lệnh nhập, migration và kiểm tra; không cần truyền cho web nếu database đã được chuẩn bị. |
| `AUTH_CSRF_SECRET` | Chuỗi ngẫu nhiên ít nhất 32 ký tự để dùng xác thực. Có thể tạo bằng `python -c "import secrets; print(secrets.token_urlsafe(48))"` và chỉ lưu vào môi trường riêng. |
| `TMDB_READ_ACCESS_TOKEN` | Token đọc của TMDB, tùy chọn. Nếu để trống, dùng dữ liệu và ảnh cục bộ sẵn có. |
| `APP_ENV` | `development` cho localhost HTTP; `production` trên môi trường HTTPS công khai. |

### Chuẩn bị dữ liệu và database từ đầu

Nếu đã có database MovieMatch được nhập đầy đủ, chỉ cần cấu hình web; **không** nhập và chạy migration lại khi khởi động. Với database trống:

1. Tải [MovieLens Latest Small](https://grouplens.org/datasets/movielens/latest/) và giải nén vào `data/ml-latest-small/`. Các script kiểm tra bản gồm 9.742 phim và 100.836 lượt chấm.
2. Tạo môi trường huấn luyện riêng nếu chưa có hai bảng CSV dẫn xuất. Mở terminal riêng, tạo `.venv-train`, kích hoạt như trên nhưng dùng tên môi trường này, rồi chạy:

   ```sh
   python -m venv .venv-train
   # Kích hoạt .venv-train trước khi chạy các lệnh sau.
   python -m pip install -r da4_ml/requirements-train.txt
   python -m da4_ml.build
   # Tùy chọn: đánh giá trên dữ liệu tách riêng.
   python -m da4_ml.evaluate
   ```

3. Quay về môi trường web `.venv`, đặt các biến kết nối cho database dành riêng của MovieMatch. Thay `TEN_DATABASE` bằng tên database đích thật:

   ```sh
   python -m scripts.check_inputs
   python -m scripts.load_to_postgres --dry-run
   python -m scripts.load_to_postgres --apply --database-name TEN_DATABASE
   python -m scripts.migrate_auth --apply --database-name TEN_DATABASE
   python -m scripts.migrate_auth --avatars --apply --database-name TEN_DATABASE
   python -m scripts.migrate_auth --library --apply --database-name TEN_DATABASE
   python -m scripts.migrate_auth --preferences --apply --database-name TEN_DATABASE
   python -m scripts.verify_database
   ```

   Lệnh `--apply` của bộ nhập tạo schema phim, chỉ mục và nạp dữ liệu trong một transaction. Chế độ `postgres` chạy từ mã nguồn và database đã chuẩn bị, không cần CSV, kết quả huấn luyện trên đĩa, PDF hay bản xem thử HTML trong môi trường web.

### Chạy website

```sh
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Mở [MovieMatch](http://127.0.0.1:8000/). `/health` kiểm tra tiến trình, `/ready` kiểm tra nguồn dữ liệu. Khi chạy trên máy chủ, lắng nghe trên `0.0.0.0` và cổng do môi trường cung cấp; dùng một worker nếu tài nguyên giới hạn.

Chế độ `DATA_SOURCE=local` cần bộ MovieLens đã giải nén và `da4_ml/output/similarities_ready.csv` để trả kết quả mô hình. Có thể tạo bản xem thử cục bộ bằng `python -m scripts.export_preview`; bản HTML chỉ dùng các phim minh họa. Tính năng tài khoản cần PostgreSQL đã chạy migration.

### Kiểm thử

Với bộ dữ liệu và bảng kết quả đã chuẩn bị ở máy local, đặt `DATA_SOURCE=local` trong môi trường của tiến trình kiểm thử và chạy `python -m unittest discover -s tests -v` cùng `python -m unittest da4_ml.test_lookup -v` trong môi trường web. Chạy `python -m unittest da4_ml.verify_training -v` trong môi trường huấn luyện. Dùng database thử riêng cho ca cần ghi dữ liệu.

## Nguồn dữ liệu

- [MovieLens Latest Small](https://grouplens.org/datasets/movielens/latest/) do [GroupLens](https://grouplens.org/) cung cấp danh mục và đánh giá. Giữ nguyên thông báo và tuân thủ điều khoản đi kèm bộ dữ liệu.
- [TMDB](https://www.themoviedb.org/) bổ sung thông tin, hình ảnh và liên kết trailer khi có. *This product uses the TMDB API but is not endorsed or certified by TMDB.*

## Xác thực HIEU ID cho MovieMatch

Mặc định giữ `SSO_ENABLED=false` để dùng đăng nhập và tài khoản cũ. Khi triển
khai, chạy [migration Supabase](scripts/migrations/001_movie_supabase.sql)
trong SQL Editor bằng tài khoản quản trị DB. Migration không sao chép tài
khoản cũ hay kho phim. Schema `movie` lưu hồ sơ, avatar, phiên, gu phim,
yêu thích, tủ phim, đánh giá và lịch sử theo UUID Supabase.

1. Đặt mật khẩu riêng cho PostgreSQL role `moviematch_runtime` qua kết nối
   quản trị (ví dụ lệnh tương tác `\password moviematch_runtime` trong psql).
   Không đưa mật khẩu vào migration, Git hay log. Dùng role này trong
   `SUPABASE_DATABASE_URL`, với `sslmode=require` trở lên; ưu tiên
   `verify-full` khi đã cấu hình CA. Nếu dùng Supabase session pooler,
   dùng username dạng `moviematch_runtime.<project-ref>` theo URL của dự án.
2. Đặt `SUPABASE_URL`, `SSO_CLIENT_ID`, `SSO_CLIENT_SECRET`,
   `SSO_REDIRECT_URI` và `AUTH_CSRF_SECRET` (ít nhất 32 ký tự ngẫu nhiên).
   Giữ nguyên `DATABASE_URL`, `DATA_SOURCE` và thiết lập TMDB. Kiểm tra
   khóa ký Supabase là bất đối xứng và OAuth client dùng `client_secret_basic`.
   Chỉ bật `SSO_ENABLED=true` sau khi migration và các biến đã sẵn sàng.
3. Đăng ký callback `http://localhost:8004/auth/sso/callback` chính xác trong
   OAuth client local. Đăng ký mở thẳng trang đăng ký HIEU ID với mã yêu cầu
   cấp quyền do Supabase cấp; sau đó vẫn quay lại consent. Cổng HIEU ID cần giữ `authorization_id` qua đăng ký, xác minh email và
   quay lại consent. Nếu cổng đã có phiên, ứng dụng không yêu cầu nhập lại
   mật khẩu. Đăng xuất MovieMatch không đăng xuất HIEU ID hay dự án khác.

PowerShell, từ thư mục dự án:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host localhost --port 8004 --no-access-log
```

Dùng `http://localhost:8004`, không trộn với `127.0.0.1`. HIEU ID local
ở `http://localhost:5174`.

**Render:** Giữ nguyên lệnh bind cổng động `$PORT`, các biến Neon/TMDB và
thêm các biến SSO ở trên. Đặt `APP_ENV=production` và đăng ký callback
`https://<domain-render>/auth/sso/callback` đúng với `SSO_REDIRECT_URI`.
Dùng OAuth client/secret phù hợp môi trường, cấu hình Uvicorn nhận scheme
HTTPS từ proxy tin cậy và tắt access log (`--no-access-log`) hoặc loại query
string của callback khỏi log.
