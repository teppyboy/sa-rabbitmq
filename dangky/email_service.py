from .common import subscribe


def handle(event: dict, data: dict) -> None:
    print(f"Đã gửi email cho SV {event['student_id']}: đăng ký môn {event['course_id']} thành công")


def main() -> None:
    subscribe("email", handle)
