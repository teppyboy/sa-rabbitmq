"""Chương trình Đăng ký (publisher): gửi thông báo đăng ký môn, xem lịch sử, gửi lại thông báo cũ."""
import argparse
import json

from .common import DATA_DIR, connect, make_event, publish, validate

OUTBOX = DATA_DIR / "da_gui.jsonl"


def history() -> list[dict]:
    try:
        lines = OUTBOX.read_text("utf-8").splitlines()
        return [validate(json.loads(line)) for line in lines if line]
    except FileNotFoundError:
        return []
    except ValueError as err:  # JSONDecodeError cũng là ValueError
        raise SystemExit(f"File {OUTBOX} bị hỏng: {err}") from err


def send(event: dict) -> None:
    conn, ch = connect()
    try:
        ch.confirm_delivery()  # broker xác nhận đã nhận thì mới coi là gửi xong
        publish(ch, event)
    finally:
        conn.close()
    print(f"Đã gửi thông báo {event['event_id'][:8]}: SV {event['student_id']} đăng ký "
          f"{event['course_id']} ({event['credits']} TC)", flush=True)


def main() -> None:
    p = argparse.ArgumentParser(description="Gửi thông báo đăng ký môn lên exchange dang_ky_mon")
    sub = p.add_subparsers(dest="cmd", required=True)
    reg = sub.add_parser("register", help="đăng ký một môn")
    reg.add_argument("student_id")
    reg.add_argument("course_id")
    reg.add_argument("credits", type=int)
    again = sub.add_parser("resend", help="gửi lại thông báo cũ (giữ nguyên mã)")
    again.add_argument("event_id", nargs="+", help="gõ vài ký tự đầu của mã là đủ")
    sub.add_parser("history", help="liệt kê các thông báo đã gửi")
    args = p.parse_args()

    if args.cmd == "history":
        for e in history():
            print(f"{e['event_id']}  {e['student_id']}  {e['course_id']}  {e['credits']} TC")
    elif args.cmd == "register":
        try:
            event = make_event(args.student_id, args.course_id, args.credits)
        except ValueError as err:
            p.error(str(err))
        DATA_DIR.mkdir(exist_ok=True)
        with OUTBOX.open("a", encoding="utf-8") as f:  # ghi trước khi gửi để luôn gửi lại được
            f.write(json.dumps(event, ensure_ascii=False) + "\n")
        send(event)
    else:
        for prefix in args.event_id:
            found = [e for e in history() if e["event_id"].startswith(prefix)]
            if len(found) != 1:
                raise SystemExit(f"Có {len(found)} thông báo bắt đầu bằng '{prefix}', cần đúng 1 (xem lệnh history)")
            send(found[0])


if __name__ == "__main__":
    main()
