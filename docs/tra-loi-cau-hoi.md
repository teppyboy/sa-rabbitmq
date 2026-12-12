# Trả lời 5 câu hỏi

Các thử nghiệm dùng RabbitMQ 4.4.1 trên Docker Compose và uv theo [hướng dẫn chạy](../README.md). Mỗi câu dùng mã sinh viên riêng. Trước mỗi lần thử, script xóa các hàng đợi, dữ liệu và log của lần trước.

Ảnh chụp màn hình RabbitMQ Management cho biết trạng thái của các hàng đợi và exchange. Các ảnh terminal được dựng lại từ log của các lệnh `dk-*`.

## Câu 1. Cả ba chương trình có nhận được cùng một thông báo đăng ký môn không?

Có. Sinh viên 22020001 đăng ký môn INT3105 một lần. Email in thông báo đã gửi thư xác nhận, Học phí tính 3 × 500.000 = 1.500.000 đ và Thời khóa biểu thêm INT3105 vào danh sách môn của sinh viên.

![Ba chương trình đều nhận](images/cau-1-terminal.png)

Trong mục Bindings, exchange `dang_ky_mon` liên kết với ba hàng đợi: `email_queue`, `hoc_phi_queue`, `tkb_queue`. Vì đây là exchange loại fanout, mỗi hàng đợi nhận một bản sao. Trên biểu đồ, tốc độ gửi ra (Publish Out) là 0.6/s, gấp ba lần tốc độ nhận vào (Publish In) là 0.2/s.

![Exchange dang_ky_mon có ba binding](images/cau-1-exchange.png)

## Câu 2. Nếu cả ba chương trình cùng đọc một hàng đợi thì sao?

Mỗi lần đăng ký, exchange chỉ đưa một bản sao vào hàng đợi chung. RabbitMQ giao bản sao đó cho một trong ba chương trình đang chờ nhận. Đây là mô hình Competing Consumers.

Trong lần thử này, RabbitMQ phân phối 6 thông báo theo vòng tròn nên mỗi chương trình nhận 2 thông báo. Email nhận INT3105 và INT3507, Học phí nhận INT2208 và INT3401, còn Thời khóa biểu chỉ có INT3306 và INT3110.

Cả ba chương trình đều không báo lỗi dù học phí của sinh viên 22020002 chỉ tính cho 2 môn, tổng cộng 3.000.000 đ thay vì 9.000.000 đ. Để cả ba chương trình xử lý đủ 6 môn, mỗi chương trình cần một hàng đợi riêng như ở câu 1.

![Mỗi bên nhận 2 trên 6 thông báo](images/cau-2-terminal.png)
![Queue chung có 3 consumer](images/cau-2-queues.png)

```bash
uv run dk-email --queue chung      # tương tự dk-hocphi, dk-tkb
docker exec rabbit rabbitmqctl delete_queue chung    # dọn sau khi thử
```

## Câu 3. Tắt Học phí, đăng ký 5 môn rồi bật lại: có nhận đủ 5 không?

Với hàng đợi tạm (`--temporary`), Học phí không nhận được thông báo nào. RabbitMQ xóa hàng đợi ngay khi chương trình ngắt kết nối. Lúc sinh viên 22020003 đăng ký 5 môn, exchange không còn hàng đợi nào của Học phí để chuyển thông báo tới. Khi bật lại, chương trình tạo một hàng đợi mới nên không đọc được 5 thông báo cũ.

![Queue tạm: mất 5 thông báo](images/cau-3-queue-tam.png)
![Trang quản trị: không còn queue](images/cau-3-queues-tam.png)
Với cấu hình mặc định, Học phí nhận đủ 5 thông báo. Trước khi thử, cần chạy Học phí một lần để tạo hàng đợi và liên kết với exchange, sau đó mới tắt chương trình. Hàng đợi này có tên cố định, thuộc loại durable và vẫn tồn tại khi Học phí ngắt kết nối.

Chương trình Đăng ký gửi thông báo ở chế độ persistent (`delivery_mode=2`). Trước và sau khi chạy `docker restart rabbit`, hàng đợi `hoc_phi_queue` đều có 5 thông báo chờ xử lý và 0 consumer. Khi bật lại, Học phí tính đủ 7.500.000 đ cho sinh viên 22020004. Chương trình chỉ gửi xác nhận (ack) cho từng thông báo sau khi lưu kết quả.

![Queue durable: nhận đủ 5, kể cả sau restart](images/cau-3-queue-ben.png)
![Trang quản trị: 5 message Ready, 0 consumer](images/cau-3-queues.png)

## Câu 4. Thêm Thống kê sĩ số có phải sửa Đăng ký không?

Không cần sửa vì chương trình Đăng ký chỉ gửi thông báo đến exchange. Trong ảnh, lệnh `grep` tìm tên các chương trình nhận trong `registration.py` trả về 0 dòng. Tệp `dangky/enrollment_stats.py` gồm 12 dòng, phụ trách đếm số sinh viên theo mã môn. Khi khởi động, chương trình Thống kê tạo hàng đợi `thong_ke_queue` và liên kết với exchange.

Hai sinh viên 22020005 và 22020006 cùng đăng ký INT3105. Riêng sinh viên 22020005 đăng ký thêm INT3306. Kết quả thống kê là 2 sinh viên ở lớp INT3105 và 1 sinh viên ở lớp INT3306.

Thống kê chỉ nhận các đăng ký từ lúc hàng đợi liên kết với exchange. Muốn tính cả những lượt đăng ký trước đó, dùng `resend` để gửi lại. Các chương trình khác sẽ bỏ qua những thông báo có mã mà chúng đã xử lý và lưu lại.

![Thêm Thống kê mà không sửa Đăng ký](images/cau-4-terminal.png)

## Câu 5. Một thông báo gửi 2 lần: học phí có bị cộng 2 lần không?

Mặc định, Học phí chỉ cộng một lần. Khi tắt kiểm tra trùng bằng `--no-dedup`, gửi lại thông báo `5a3a35ce` khiến học phí của sinh viên 22020007 tăng từ 1.500.000 đ lên 3.000.000 đ dù chỉ đăng ký một môn 3 tín chỉ.

Thông báo cũng có thể đến hai lần nếu chương trình dừng sau khi lưu học phí nhưng trước khi gửi ack. Khi đó, RabbitMQ có thể giao lại thông báo vì chưa nhận được xác nhận. Với cơ chế giao ít nhất một lần, thao tác tính học phí cần có tính lũy đẳng (idempotent): xử lý lại cùng một thông báo không làm thay đổi tổng tiền.

Học phí lưu `event_id` cùng với tổng tiền trong một tệp rồi mới gửi ack. Ở nửa dưới ảnh, chương trình nhận lại mã `2bd9d508` và bỏ qua vì đã lưu mã này. Tổng học phí của sinh viên 22020008 vẫn là 1.500.000 đ.

![Trên: --no-dedup cộng 2 lần. Dưới: bản mặc định bỏ qua](images/cau-5-terminal.png)

```bash
uv run dk-hocphi --no-dedup
uv run dk-dangky register 22020007 INT3105 3
uv run dk-dangky resend <mã thông báo>
```
