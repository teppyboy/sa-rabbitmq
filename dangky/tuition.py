from .common import subscribe

DON_GIA = 500_000  # đồng / tín chỉ


def tien(n: int) -> str:
    return f"{n:,}".replace(",", ".") + " đ"


def handle(event: dict, data: dict) -> None:
    phi = event["credits"] * DON_GIA
    data[event["student_id"]] = data.get(event["student_id"], 0) + phi
    print(f"SV {event['student_id']} đăng ký {event['course_id']}: {event['credits']} TC x {tien(DON_GIA)} = {tien(phi)}."
          f" Tổng học phí: {tien(data[event['student_id']])}")


def main() -> None:
    subscribe("hoc_phi", handle)
