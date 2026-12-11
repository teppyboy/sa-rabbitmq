"""Phần dùng chung: kết nối RabbitMQ, tạo/kiểm tra thông báo, vòng lặp nhận cho mọi subscriber."""
import argparse
import json
import os
import uuid
from pathlib import Path

import pika

EXCHANGE = "dang_ky_mon"
AMQP_URL = os.environ.get("AMQP_URL", "amqp://guest:guest@localhost:5672/%2F")
DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def connect():
    conn = pika.BlockingConnection(pika.URLParameters(AMQP_URL))
    ch = conn.channel()
    ch.exchange_declare(EXCHANGE, exchange_type="fanout", durable=True)
    return conn, ch


def make_event(student_id: str, course_id: str, credits: int) -> dict:
    return validate({"event_id": str(uuid.uuid4()), "student_id": student_id,
                     "course_id": course_id, "credits": credits})


def validate(event) -> dict:
    """Message đến từ ngoài nên kiểm tra kỹ trước khi dùng."""
    if not isinstance(event, dict):
        raise ValueError("thông báo phải là object JSON")
    for key in ("event_id", "student_id", "course_id"):
        if not isinstance(event.get(key), str) or not event[key].strip():
            raise ValueError(f"thiếu hoặc sai trường {key}")
    if type(event.get("credits")) is not int or event["credits"] <= 0:
        raise ValueError("credits phải là số nguyên dương")
    return event


def publish(ch, event: dict) -> None:
    ch.basic_publish(
        exchange=EXCHANGE,
        routing_key="",  # fanout bỏ qua routing key
        body=json.dumps(event, ensure_ascii=False).encode("utf-8"),
        properties=pika.BasicProperties(content_type="application/json",
                                        delivery_mode=2,  # persistent: ghi xuống đĩa
                                        message_id=event["event_id"]),
    )


class State:
    """Dữ liệu của một service + các mã thông báo đã xử lý, ghi chung một file để không bao giờ lệch nhau."""

    def __init__(self, name: str):
        self.path = DATA_DIR / f"{name}.json"
        try:
            saved = json.loads(self.path.read_text("utf-8"))
        except FileNotFoundError:
            saved = {}
        self.data: dict = saved.get("data", {})
        self.done: set[str] = set(saved.get("done", []))

    def save(self, event_id: str) -> None:
        self.done.add(event_id)
        DATA_DIR.mkdir(exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps({"data": self.data, "done": sorted(self.done)}, ensure_ascii=False, indent=2), "utf-8")
        os.replace(tmp, self.path)  # thay file nguyên tử, chết giữa chừng không hỏng file


def subscribe(name: str, handler) -> None:
    """Chạy một subscriber: handler(event, data) xử lý một thông báo."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--queue", default=f"{name}_queue", help="queue cần đọc (mặc định: queue riêng)")
    parser.add_argument("--temporary", action="store_true", help="queue tạm, tắt chương trình là mất (câu 3)")
    parser.add_argument("--no-dedup", action="store_true", help="không bỏ qua thông báo trùng (câu 5)")
    args = parser.parse_args()

    state = State(name)
    conn, ch = connect()
    queue: str
    if args.temporary:
        queue = str(ch.queue_declare("", exclusive=True).method.queue)
    else:
        queue = str(args.queue)
        ch.queue_declare(queue, durable=True)
    ch.queue_bind(queue, EXCHANGE, routing_key="")  # fanout không dùng routing key
    ch.basic_qos(prefetch_count=1)

    def on_message(ch, method, props, body):
        try:
            event = validate(json.loads(body))
        except ValueError as err:
            print(f"Bỏ message hỏng: {err}")
            ch.basic_reject(method.delivery_tag, requeue=False)  # shortcut: bỏ luôn, chưa có dead-letter queue
            return
        if event["event_id"] in state.done and not args.no_dedup:
            print(f"Bỏ qua thông báo {event['event_id'][:8]}: đã xử lý rồi")
        else:
            handler(event, state.data)
            state.save(event["event_id"])  # lưu xong mới ack
        ch.basic_ack(method.delivery_tag)

    ch.basic_consume(queue, on_message)
    print(f"Đang chờ thông báo trên queue {queue} (Ctrl+C để dừng)", flush=True)
    try:
        ch.start_consuming()
    except KeyboardInterrupt:
        pass
    finally:
        if conn.is_open:
            conn.close()
