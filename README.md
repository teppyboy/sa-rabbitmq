# Đăng ký môn học với RabbitMQ

Bài tập cộng điểm môn Kiến trúc phần mềm về mô hình Publisher-Subscriber.

[Trả lời 5 câu hỏi kèm ảnh chụp màn hình](docs/tra-loi-cau-hoi.md)

## Cách chạy

Cài Docker và [uv](https://docs.astral.sh/uv/), sau đó chạy hai lệnh đầu trong thư mục dự án. Khi RabbitMQ đã sẵn sàng, mở ba terminal riêng cho Email, Học phí và Thời khóa biểu.

Đợi cả ba chương trình hiện dòng "Đang chờ thông báo" rồi chạy lệnh cuối ở terminal thứ tư. Lệnh này đăng ký môn INT3105 (3 tín chỉ) cho sinh viên 22020001.

```bash
docker compose up -d   # RabbitMQ, trang quản trị http://localhost:15672 (guest/guest)
uv sync

uv run dk-email        # mỗi lệnh một terminal
uv run dk-hocphi
uv run dk-tkb
uv run dk-dangky register 22020001 INT3105 3
```

![Container rabbit đang chạy](docs/images/cai-dat-docker.png)
![Trang quản trị RabbitMQ](docs/images/cai-dat-overview.png)

## Các lệnh trong dự án

| Lệnh | Chức năng | Hàng đợi (queue) |
| --- | --- | --- |
| `dk-dangky` | Đăng ký môn (`register`), xem lịch sử (`history`) hoặc gửi lại thông báo (`resend`) | Không dùng queue riêng |
| `dk-email` | Mô phỏng việc gửi email bằng cách in "Đã gửi email cho SV …" | `email_queue` |
| `dk-hocphi` | Tính học phí theo số tín chỉ, mỗi tín chỉ 500.000 đ (hằng `DON_GIA`) | `hoc_phi_queue` |
| `dk-tkb` | Thêm môn vào thời khóa biểu và in danh sách môn của sinh viên | `tkb_queue` |
| `dk-thongke` | Đếm số sinh viên đăng ký từng môn (câu 4) | `thong_ke_queue` |

Để thử gửi trùng, dùng `resend <mã>` với mã trong lịch sử đăng ký. Có thể nhập vài ký tự đầu nếu chỉ có một mã khớp. Nếu đăng ký lại cùng môn bằng lệnh đăng ký mới, chương trình sẽ tạo mã khác.

Các chương trình nhận thông báo đều có thể dùng `--queue <tên>` để đọc chung một hàng đợi (câu 2), `--temporary` để tạo hàng đợi tạm (câu 3) hoặc `--no-dedup` để tắt kiểm tra trùng (câu 5).

## Cách gửi và nhận thông báo

```text
dk-dangky ──▶ [dang_ky_mon: fanout] ──▶ email_queue    ──▶ dk-email
                                    ──▶ hoc_phi_queue  ──▶ dk-hocphi
                                    ──▶ tkb_queue      ──▶ dk-tkb
                                    ──▶ thong_ke_queue ──▶ dk-thongke
```

Chương trình Đăng ký (publisher) gửi một thông báo JSON `{event_id, student_id, course_id, credits}` rồi đợi RabbitMQ xác nhận đã nhận. Exchange loại fanout chuyển một bản sao đến mỗi hàng đợi đã liên kết với nó. Vì vậy, lần đầu chạy cần khởi động các chương trình nhận (subscriber) trước khi đăng ký môn.

Mặc định, exchange và các hàng đợi đều là loại durable. Publisher gửi thông báo ở chế độ persistent để RabbitMQ có thể khôi phục các thông báo còn trong hàng đợi sau khi khởi động lại.

Mỗi subscriber lưu kết quả và các `event_id` đã xử lý vào `data/<tên>.json` rồi mới xác nhận với RabbitMQ (ack). Nếu nhận lại cùng mã, subscriber bỏ qua thông báo đó. Thông báo sai định dạng bị loại khỏi hàng đợi.

Ví dụ thêm một subscriber có trong `dangky/enrollment_stats.py`. Hàm `handle(event, data)` cập nhật sĩ số, còn `subscribe("<tên>", handle)` tạo hàng đợi và bắt đầu nhận thông báo.

## Kiểm thử và chụp lại ảnh

Lệnh đầu chạy các bài kiểm thử. Chỉ chạy lệnh thứ hai trên RabbitMQ dành riêng cho bài này. Trước mỗi kịch bản, script chụp ảnh xóa tất cả hàng đợi trong virtual host mặc định, thư mục `data/` và thư mục log của dự án.

```bash
uv run python -m unittest
CHROME=/đường/dẫn/chrome uv run python scripts/chup_anh.py [cau1 ...]
```

Script dùng Chromium để chụp trang quản trị RabbitMQ và dựng ảnh terminal từ log của các lệnh `dk-*`. Mỗi lần chạy lại, các đăng ký mới sẽ có mã thông báo khác.

Để dừng RabbitMQ và xóa dữ liệu cùng log trên máy, chạy: `docker compose down && rm -rf data logs`.
