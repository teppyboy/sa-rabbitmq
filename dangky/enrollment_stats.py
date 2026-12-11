from .common import subscribe


def handle(event: dict, data: dict) -> None:
    sv = data.setdefault(event["course_id"], [])
    if event["student_id"] not in sv:
        sv.append(event["student_id"])
    print("Sĩ số: " + ", ".join(f"{mon} = {len(ds)}" for mon, ds in sorted(data.items())))


def main() -> None:
    subscribe("thong_ke", handle)
