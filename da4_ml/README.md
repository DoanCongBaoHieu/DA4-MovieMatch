# Mô hình gợi ý MovieMatch

Mô-đun này tạo và đánh giá mô hình lọc cộng tác trên MovieLens Latest Small. Kết quả được tính ngoại tuyến, tách riêng khỏi ứng dụng web.

## 1. Sử dụng kết quả

Sau khi tạo hai bảng CSV ở phần tiếp theo, kiểm tra bộ tra cứu local từ thư mục gốc, với Python của ứng dụng.

```powershell
.\.venv\Scripts\python.exe -m unittest da4_ml.test_lookup -v
```

Trong service của dự án, import một hàm duy nhất.

```python
from da4_ml.lookup import get_similar

neighbors = get_similar(1, limit=6)
# Mỗi phần tử có similar_movie_id, similarity, common_raters và rank.
```

- Mã đầu vào và đầu ra đều là movieId của MovieLens. Dùng danh mục hiện tại để tra tên, năm, thể loại, điểm, lượt đánh giá và liên kết TMDB.
- Sau khi nạp lần đầu, lookup giữ chỉ mục trong bộ nhớ của tiến trình. Khởi động lại Uvicorn sau khi tạo lại bảng. Không cần gọi TMDB để tính điểm gợi ý.
- Với `DATA_SOURCE=postgres`, ứng dụng đọc bảng phim và láng giềng đã nhập vào PostgreSQL. Web không đọc CSV hoặc cài thư viện huấn luyện trong chế độ này. Xem [hướng dẫn nhập database](../README.md#chuẩn-bị-dữ-liệu-và-database-từ-đầu).

## 2. Tạo lại kết quả ngoại tuyến

Đầu vào đặt ở `data/ml-latest-small/movies.csv` và `data/ml-latest-small/ratings.csv`. Dùng Python 3.12 nếu có, hoặc chọn phiên bản Python tương thích đã cài. Môi trường huấn luyện riêng chỉ cần khi tính lại hoặc đánh giá mô hình. Trong PowerShell, chạy tại thư mục gốc của dự án.

```powershell
python -m venv .venv-train
.\.venv-train\Scripts\python.exe -m pip install -r da4_ml/requirements-train.txt
.\.venv-train\Scripts\python.exe -m da4_ml.build
.\.venv-train\Scripts\python.exe -m da4_ml.evaluate
.\.venv-train\Scripts\python.exe -m unittest da4_ml.test_lookup da4_ml.verify_training -v
```

Lệnh build ghi lại CSV trong `da4_ml/output/`. Lệnh evaluate chỉ ghi `evaluation.json`, tính láng giềng trên tập train riêng trong bộ nhớ. Thư mục đầu ra và môi trường huấn luyện được giữ cục bộ.

| Tệp trong output | Ý nghĩa |
| --- | --- |
| movies_ready.csv | 9.742 phim theo cấu trúc mục 8.2 của da4.pdf. Khi rating_count bằng 0, giá trị 0 ở average_rating là quy ước xuất dữ liệu. Giao diện hiển thị “Chưa có đánh giá”. |
| similarities_ready.csv | 45.324 dòng có hướng. Hai chiều của một cặp có thể có thứ hạng khác nhau, hoặc chỉ một chiều nằm trong Top 20. |
| build.json | Mã kiểm tra SHA-256 của dữ liệu đầu vào, phiên bản Python, thư viện, tham số và thống kê của lần chạy. |
| evaluation.json | Kết quả đánh giá trên dữ liệu tách theo thời gian của từng người. |

## 3. Cơ sở mô hình

Mô hình lọc cộng tác dựa trên phim dùng NearestNeighbors của scikit-learn. Sản phẩm phục vụ dự đoán là bảng láng giềng đã tính sẵn. Không cần pickle hay scikit-learn trong tiến trình web.

1. Lọc phim có ít nhất 10 lượt đánh giá. Cả 9.742 phim vẫn có thể tìm kiếm.
2. Tính trung bình của mỗi người trên các phim đã qua bộ lọc rồi trừ trung bình này khỏi từng điểm họ chấm. Tạo ma trận thưa phim × người và một ma trận riêng ghi nhận ai đã chấm phim nào.
3. Với mỗi phim, tìm tối đa 60 phim gần nhất theo cosine trên các vector đã điều chỉnh. Loại chính phim đang xét, giá trị không hợp lệ, điểm không dương và cặp có dưới 3 người cùng chấm.
4. Nhân cosine với min(số người cùng chấm / 10, 1). Xếp theo điểm giảm dần rồi số người cùng chấm giảm dần. Dùng mã phim tăng dần khi vẫn bằng nhau. Lưu tối đa 20 dòng mỗi phim. Cách chia lô và làm tròn có thể làm kết quả sát ngưỡng khác nhẹ giữa các bản thư viện.
5. Có 2.269 phim có ít nhất một láng giềng, 2.258 phim có đủ 20. Với 7.473 phim còn lại, dùng mục cùng thể loại sẵn có. Không gán điểm tương đồng cho các phim dự phòng.

Ví dụ, 81 người cùng đánh giá Toy Story (1) và Toy Story 2 (3114). Toy Story 2 xếp hạng 1, điểm 0,372693. Điểm này thể hiện sự gần nhau về cách chấm phim, không đo xác suất một cá nhân sẽ thích phim. Interstellar (109487) có láng giềng đầu là Life of Pi (97938). La La Land (164909) có 9 lượt đánh giá, phù hợp để kiểm tra nhánh dự phòng.

## 4. Đánh giá mô hình

Bài thử này mô phỏng cách dùng bảng phim tương tự để lập danh sách cho từng người. Đây là phép đo trên dữ liệu lịch sử. Không suy ra mức hài lòng của người dùng thật từ chỉ số này.

- Xếp theo timestamp trong từng người và dùng movieId để phân xử khi trùng giây. Lấy phần nguyên của 80% số lượt đầu làm train, phần sau làm test. Do mốc thời gian khác nhau giữa người dùng, đây là phép chia theo từng người. Không dùng chung một mốc thời gian toàn hệ thống.
- Tất cả bước lọc phim, tính trung bình, độ tương đồng và độ phổ biến đều chỉ dùng 80.419 lượt train. Test có 20.417 lượt. Có 1.855 phim đạt ngưỡng ở tập train.
- Mỗi người dùng tối đa 5 phim mới nhất được chấm từ 4 sao trong train. Cộng điểm từ các danh sách láng giềng của những phim này, bỏ phim đã chấm trong train rồi lấy 10 vị trí. Mốc đối chiếu lấy phim nhiều lượt chấm nhất trong cùng tập phim đủ ngưỡng và cũng loại phim đã chấm.
- Phim liên quan là mọi phim được chấm từ 4 sao trong test, bao gồm cả phim ít dữ liệu. Loại 18 người không có phim liên quan trong test. Giữ 12 trường hợp mô hình không tìm được ứng viên và tính điểm 0 cho các trường hợp đó. Không trộn kết quả cùng thể loại vào đánh giá.
- Lấy trung bình theo 592 người. Precision@10 luôn chia số phim trúng cho 10, kể cả khi đề xuất thiếu phim. Recall@10 chia cho tổng phim liên quan của từng người. Hit Rate@10 tính tỷ lệ người có ít nhất một phim trúng. NDCG@10 ưu tiên phim trúng ở thứ hạng cao với mức liên quan nhị phân.

| Chỉ số | Lọc cộng tác | Phổ biến |
| --- | ---: | ---: |
| Hit Rate@10 | 34,80% | 32,43% |
| Precision@10 | 5,19% | 5,81% |
| Recall@10 | 5,20% | 4,98% |
| NDCG@10 | 0,0696 | 0,0756 |

Có 206/592 người có ít nhất một phim trúng với lọc cộng tác, so với 192/592 khi ưu tiên phim phổ biến. Lọc cộng tác cải thiện Hit Rate và Recall trong lần thử này nhưng kém hơn ở Precision và NDCG. Chưa kiểm định ý nghĩa thống kê. Nếu tiếp tục điều chỉnh tham số, hãy tách thêm tập validation trước khi so sánh cuối cùng.

## Nguồn

Dữ liệu [MovieLens Latest Small](https://grouplens.org/datasets/movielens/latest/) do GroupLens cung cấp. Xem điều kiện sử dụng trong [MovieLens-README.txt](MovieLens-README.txt). Tham khảo F. Maxwell Harper và Joseph A. Konstan (2015), [The MovieLens Datasets: History and Context](https://doi.org/10.1145/2827872).
