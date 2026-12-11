from .common import subscribe


def handle(event: dict, data: dict) -> None:
    mon = data.setdefault(event["student_id"], [])
    if event["course_id"] not in mon:
        mon.append(event["course_id"])
    print(f"TKB của SV {event['student_id']}: {', '.join(mon)}")


def main() -> None:
    subscribe("tkb", handle)
