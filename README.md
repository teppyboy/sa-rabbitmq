# dangky: Pub/Sub với RabbitMQ

Bài tập bonus môn Kiến trúc phần mềm. Đăng ký môn xong thì Email, Học phí, Thời khóa biểu cùng nhận thông báo qua RabbitMQ, và chương trình Đăng ký không biết ai nhận. Trả lời 5 câu hỏi nằm ở [docs/tra-loi-cau-hoi.md](docs/tra-loi-cau-hoi.md).

## Chạy

Cần Docker và [uv](https://docs.astral.sh/uv/).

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

## Lệnh

| Lệnh | Việc làm | Queue |
| --- | --- | --- |
| `dk-dangky` | publisher: `register`, `history`, `resend` | không có |
| `dk-email` | in "Đã gửi email cho SV …" | `email_queue` |
| `dk-hocphi` | cộng số tín chỉ × 500.000 đ (hằng `DON_GIA`) | `hoc_phi_queue` |
| `dk-tkb` | thêm môn, in danh sách môn | `tkb_queue` |
| `dk-thongke` | đếm sĩ số từng môn (câu 4) | `thong_ke_queue` |

`resend <mã>` gửi lại thông báo cũ với mã cũ, gõ vài ký tự đầu là đủ. Ba lệnh nhận có thêm cờ để tái hiện lỗi: `--queue <tên>` (câu 2), `--temporary` (câu 3), `--no-dedup` (câu 5).

## Thiết kế

```text
dk-dangky ──▶ [dang_ky_mon: fanout] ──▶ email_queue    ──▶ dk-email
                                    ──▶ hoc_phi_queue  ──▶ dk-hocphi
                                    ──▶ tkb_queue      ──▶ dk-tkb
                                    ──▶ thong_ke_queue ──▶ dk-thongke
```

Thông báo là JSON `{event_id, student_id, course_id, credits}`. Exchange và queue durable, message persistent, publisher bật confirm, subscriber ack thủ công. Mỗi subscriber lưu số liệu cùng các `event_id` đã xử lý vào `data/<tên>.json` rồi mới ack, nên thông báo trùng bị bỏ qua. Message hỏng bị loại bỏ.

Thêm subscriber mới chỉ cần hàm `handle(event, data)` và lệnh `subscribe("<tên>", handle)`, xem `dangky/enrollment_stats.py`.

## Kiểm thử và chụp lại ảnh

```bash
uv run python -m unittest
CHROME=/đường/dẫn/chrome uv run python scripts/chup_anh.py [cau1 ...]
```

Script chụp ảnh xóa mọi queue và thư mục `data/`, nên chỉ chạy trên RabbitMQ dùng riêng cho bài này. Ảnh trang quản trị chụp thật bằng Chromium. Ảnh terminal dựng từ log thật của các lệnh `dk-*`, nên mã thông báo đổi mỗi lần chụp.

Dọn dẹp: `docker compose down && rm -rf data logs`.
