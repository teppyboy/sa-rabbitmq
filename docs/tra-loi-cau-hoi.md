# Trả lời 5 câu hỏi

Chạy trên RabbitMQ 4.4.1 (Docker Compose) với uv, chuẩn bị như trong [README](../README.md). Mỗi câu bắt đầu từ trạng thái sạch và dùng mã sinh viên riêng. Ảnh trang quản trị chụp thật; ảnh terminal dựng từ log thật của các lệnh `dk-*`.

## Câu 1. Email, Học phí, Thời khóa biểu có đều nhận được không?

Có. Đăng ký gửi một message vào exchange fanout `dang_ky_mon`, exchange chép nó vào cả ba queue `email_queue`, `hoc_phi_queue`, `tkb_queue`. Mỗi chương trình đọc queue riêng nên đều nhận: Email báo đã gửi mail, Học phí tính 3 × 500.000 = 1.500.000 đ, Thời khóa biểu thêm INT3105. Trên trang quản trị, exchange có ba binding, Publish In 0.2/s và Publish Out 0.6/s.

![Ba chương trình đều nhận](images/cau-1-terminal.png)
![Exchange dang_ky_mon có ba binding](images/cau-1-exchange.png)

## Câu 2. Cả 3 chương trình cùng đọc một hàng đợi thì sao?

Mỗi thông báo chỉ tới một chương trình. Gửi 6 môn thì mỗi bên nhận 2, nên Học phí chỉ cộng 3.000.000 đ thay vì 9.000.000 đ và không có lỗi nào được báo. Exchange chép message còn queue thì không: một message chỉ giao cho một consumer, nên RabbitMQ chia vòng tròn giữa ba consumer (Competing Consumers). Ba việc khác nhau cần ba queue riêng.

![Mỗi bên nhận 2 trên 6 thông báo](images/cau-2-terminal.png)
![Queue chung có 3 consumer](images/cau-2-queues.png)

```bash
uv run dk-email --queue chung      # tương tự dk-hocphi, dk-tkb
docker exec rabbit rabbitmqctl delete_queue chung    # dọn sau khi thử
```

## Câu 3. Tắt Học phí, đăng ký 5 môn rồi bật lại: có nhận đủ 5 không?

Tùy loại queue. Queue tạm (`--temporary`) bị xóa khi Học phí tắt, nên cả 5 thông báo mất. Cách sửa: queue durable có tên cố định, message persistent (`delivery_mode=2`), ack thủ công sau khi đã lưu. Khi đó `hoc_phi_queue` giữ 5 message lúc Học phí tắt, vẫn đủ sau `docker restart rabbit`, và Học phí bật lại nhận đủ 5 (tổng 7.500.000 đ). Queue phải tồn tại trước lúc gửi vì fanout chỉ chép vào queue đang gắn.

![Queue tạm: mất 5 thông báo](images/cau-3-queue-tam.png)
![Trang quản trị: không còn queue](images/cau-3-queues-tam.png)
![Queue durable: nhận đủ 5, kể cả sau restart](images/cau-3-queue-ben.png)
![Trang quản trị: 5 message Ready, 0 consumer](images/cau-3-queues.png)

## Câu 4. Thêm Thống kê sĩ số có phải sửa Đăng ký không?

Không. Đăng ký chỉ biết exchange, không biết ai nghe: `grep` tên các service trong `registration.py` ra 0 dòng. Thống kê là một file mới 12 dòng (`dangky/enrollment_stats.py`), tự tạo `thong_ke_queue` và gắn vào exchange. Nó chỉ đếm từ lúc queue được tạo; muốn đếm cả các lần trước thì dùng `resend`, các chương trình kia sẽ bỏ qua nhờ chống trùng.

![Thêm Thống kê mà không sửa Đăng ký](images/cau-4-terminal.png)

## Câu 5. Một thông báo gửi 2 lần: học phí có bị cộng 2 lần không?

Có, nếu không chống trùng. Với `--no-dedup`, gửi lại thông báo `5a3a35ce` làm tổng thành 3.000.000 đ cho một môn 3 tín chỉ. RabbitMQ giao "ít nhất một lần" nên trùng là chuyện thường, và subscriber phải idempotent. Mỗi thông báo có `event_id` riêng; subscriber lưu các mã đã xử lý cùng file với số liệu, lưu xong mới ack. Gặp lại mã cũ thì bỏ qua: ở nửa dưới ảnh, gửi lại `2bd9d508` không đổi tổng 1.500.000 đ.

![Trên: --no-dedup cộng 2 lần. Dưới: bản mặc định bỏ qua](images/cau-5-terminal.png)

```bash
uv run dk-hocphi --no-dedup
uv run dk-dangky register 22020007 INT3105 3
uv run dk-dangky resend <mã thông báo>
```
