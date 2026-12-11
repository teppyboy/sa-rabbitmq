"""Chạy 5 kịch bản của bài tập trên RabbitMQ thật và chụp ảnh vào docs/images.

Ảnh trang quản trị: Chromium (playwright) chụp http://localhost:15672.
Ảnh terminal: dựng từ log thật của các chương trình (logs/*.log), vẽ lại thành cửa sổ terminal.
Cần: RabbitMQ chạy bằng `docker compose up -d` (container tên "rabbit"), `uv sync` (đã có playwright
trong nhóm dev) và biến môi trường CHROME trỏ tới file chạy Chromium.
"""
import base64
import html
import http.client
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
IMG, LOGS = ROOT / "docs" / "images", ROOT / "logs"
UI = "http://localhost:15672"
AUTH = "Basic " + base64.b64encode(b"guest:guest").decode()
CHROME = os.environ.get("CHROME")
QUEUES_CMD = ["docker", "exec", "rabbit", "rabbitmqctl", "-q", "list_queues", "name", "messages", "consumers"]


def api(method: str, path: str):
    conn = http.client.HTTPConnection("localhost", 15672, timeout=10)
    try:
        conn.request(method, "/api" + path, headers={"Authorization": AUTH})
        resp = conn.getresponse()
        body = resp.read()
    finally:
        conn.close()
    if resp.status >= 400:
        raise RuntimeError(f"{method} {path} -> {resp.status}")
    try:
        return json.loads(body) if body else None
    except ValueError as err:
        raise RuntimeError(f"{method} {path}: phản hồi không phải JSON") from err


def reset() -> None:
    """Xóa queue, dữ liệu và log để mỗi câu bắt đầu từ trạng thái sạch."""
    for q in api("GET", "/queues") or []:
        api("DELETE", f"/queues/%2F/{q['name']}")
    for folder in (ROOT / "data", LOGS):
        try:
            shutil.rmtree(folder)
        except FileNotFoundError:
            continue  # chưa có thì không cần xóa
    LOGS.mkdir()


class Log:
    def __init__(self, path: Path):
        self.log = path

    def text(self) -> str:
        return self.log.read_text("utf-8")

    @classmethod
    def join(cls, name: str, *parts: "Log", header: str = "") -> "Log":
        path = LOGS / f"{name}.log"
        path.write_text(header + "".join(p.text() for p in parts), "utf-8")
        return cls(path)


class Proc(Log):
    """Một chương trình chạy nền. Output ghi vào logs/<name>.log, dòng đầu là lệnh như trong terminal."""

    def __init__(self, name: str, argv: list[str], shown: str):
        super().__init__(LOGS / f"{name}.log")
        self.log.write_text(f"$ {shown}\n", "utf-8")
        self.f = self.log.open("a", encoding="utf-8")
        self.p = subprocess.Popen(
            argv, cwd=ROOT, stdout=self.f, stderr=subprocess.STDOUT, env={**os.environ, "PYTHONUNBUFFERED": "1"},
            preexec_fn=lambda: signal.signal(signal.SIGINT, signal.SIG_DFL),  # để Ctrl+C (SIGINT) có tác dụng
        )

    def wait_for(self, text: str, count: int = 1, timeout: float = 30) -> None:
        end = time.time() + timeout
        while time.time() < end:
            if self.text().count(text) >= count:
                return
            time.sleep(0.2)
        raise TimeoutError(f"{self.log.name}: không thấy {count} lần '{text}'\n{self.text()}")

    def finish(self) -> "Proc":
        self.p.wait(60)
        self.f.close()
        return self

    def stop(self) -> None:
        self.p.send_signal(signal.SIGINT)
        self.p.wait(15)
        self.f.close()
        with self.log.open("a", encoding="utf-8") as f:
            f.write("^C\n")


def dk(name: str, script: str, *args: str) -> Proc:
    """Chạy lệnh dk-* của dự án (ảnh hiển thị là `uv run dk-*`, như người dùng gõ)."""
    return Proc(name, [str(ROOT / ".venv" / "bin" / script), *args], " ".join(["uv run", script, *args]))


def cmd(name: str, *argv: str) -> Proc:
    return Proc(name, list(argv), " ".join(argv)).finish()


def service(name: str, script: str, *flags: str) -> Proc:
    p = dk(name, script, *flags)
    p.wait_for("Đang chờ")
    return p


def register(name: str, sv: str, course: str, credits: int = 3) -> str:
    p = dk(name, "dk-dangky", "register", sv, course, str(credits)).finish()
    m = re.search(r"thông báo (\w{8})", p.text())
    if not m:
        raise RuntimeError(p.text())
    return m.group(1)


def register_many(name: str, header: str, items: list[tuple[str, str]]) -> Log:
    """Đăng ký nhiều môn, gộp output thành một cửa sổ terminal."""
    out = [header]
    for sv, course in items:
        register("tmp", sv, course)
        out.append(Log(LOGS / "tmp.log").text().split("\n", 1)[1].rstrip())
    path = LOGS / f"{name}.log"
    path.write_text("\n".join(out) + "\n", "utf-8")
    return Log(path)


def wait_messages(procs: list[Proc], total: int, timeout: float = 30) -> None:
    """Chờ tới khi các chương trình nhận đã in tổng cộng `total` dòng xử lý (trừ dòng lệnh và dòng 'Đang chờ')."""
    end = time.time() + timeout
    while time.time() < end:
        if sum(max(0, p.text().count("\n") - 2) for p in procs) >= total:
            return
        time.sleep(0.2)
    raise TimeoutError("chưa đủ message")


# ---------- ảnh ----------

PAGE = """<html><body style="margin:0;background:#1b1d23"><div id=w style="padding:18px;display:grid;
grid-template-columns:repeat(%d,1fr);gap:14px;width:%dpx;box-sizing:border-box;background:#1b1d23">%s</div></body></html>"""
PANEL = """<div style="background:#0f1115;border:1px solid #333845;border-radius:8px;overflow:hidden;min-width:0">
<div style="background:#2a2e38;color:#c9ced8;font:600 13px 'DejaVu Sans',sans-serif;padding:7px 12px">
<span style="color:#ff5f56">●</span> <span style="color:#ffbd2e">●</span> <span style="color:#27c93f">●</span>&nbsp; %s</div>
<pre style="margin:0;padding:12px 14px;color:#d7dae0;font:14px/1.45 'Liberation Mono',monospace;white-space:pre-wrap;word-break:break-word">%s</pre></div>"""


def colorize(text: str) -> str:
    out = []
    for line in text.rstrip("\n").split("\n"):
        e = html.escape(line)
        if line.startswith("$ "):
            e = f'<span style="color:#7ee787">$</span> <span style="color:#e6edf3">{html.escape(line[2:])}</span>'
        elif line == "^C":
            e = '<span style="color:#ff7b72">^C</span>'
        elif "Bỏ qua" in line:
            e = f'<span style="color:#ffa657">{e}</span>'
        elif line.startswith("Đang chờ"):
            e = f'<span style="color:#8b949e">{e}</span>'
        out.append(e)
    return "\n".join(out)


def terminal(browser, out: str, panels: list[tuple[str, Log]], cols: int = 2, width: int = 1500) -> None:
    body = "".join(PANEL % (html.escape(t), colorize(p.text())) for t, p in panels)
    pg = browser.new_page(viewport={"width": width, "height": 400})
    pg.set_content(PAGE % (cols, width, body))
    pg.locator("#w").screenshot(path=str(IMG / out))
    pg.close()


def shot(pg, out: str, route: str, full: bool = True, expand: tuple[str, ...] = ()) -> None:
    pg.goto(f"{UI}/#{route}")
    pg.reload()
    pg.wait_for_timeout(6500)  # trang quản trị cập nhật số liệu mỗi 5 giây
    for title in expand:  # mở các mục thu gọn (Bindings, Consumers) để thấy bằng chứng
        pg.get_by_text(re.compile(f"^{title}")).first.click()
        pg.wait_for_timeout(800)
    pg.evaluate("window.scrollTo(0, 0)")  # click làm trang cuộn xuống, không cuộn lại thì header bị chèn giữa ảnh
    pg.wait_for_timeout(300)
    pg.screenshot(path=str(IMG / out), full_page=full)


def wait_rabbit(timeout: float = 120) -> None:
    end = time.time() + timeout
    while time.time() < end:
        try:
            api("GET", "/overview")
            return
        except (OSError, RuntimeError):
            time.sleep(2)
    raise TimeoutError("RabbitMQ không lên lại")


def cai_dat(browser, ui) -> None:
    reset()
    ps = cmd("docker-ps", "docker", "ps", "--filter", "name=rabbit",
             "--format", "table {{.Names}}\t{{.Image}}\t{{.Status}}")
    terminal(browser, "cai-dat-docker.png", [("terminal", ps)], cols=1)
    shot(ui, "cai-dat-overview.png", "/", full=False)


def cau1(browser, ui) -> None:
    reset()
    svc = [service("email", "dk-email"), service("hoc-phi", "dk-hocphi"), service("tkb", "dk-tkb")]
    reg = dk("dang-ky", "dk-dangky", "register", "22020001", "INT3105", "3").finish()
    wait_messages(svc, 3)
    terminal(browser, "cau-1-terminal.png",
             [("dang-ky", reg), ("email", svc[0]), ("hoc-phi", svc[1]), ("tkb", svc[2])])
    shot(ui, "cau-1-exchange.png", "/exchanges/%2F/dang_ky_mon", expand=("Bindings",))
    for p in svc:
        p.stop()


def cau2(browser, ui) -> None:
    reset()
    svc = [service("email", "dk-email", "--queue", "chung"),
           service("hoc-phi", "dk-hocphi", "--queue", "chung"),
           service("tkb", "dk-tkb", "--queue", "chung")]
    courses = ["INT3105", "INT2208", "INT3306", "INT3507", "INT3401", "INT3110"]
    reg = register_many("dang-ky", "$ uv run dk-dangky register 22020002 <mã môn> 3   (6 lần)",
                        [("22020002", c) for c in courses])
    wait_messages(svc, 6)
    terminal(browser, "cau-2-terminal.png",
             [("dang-ky", reg), ("email (queue chung)", svc[0]), ("hoc-phi (queue chung)", svc[1]), ("tkb (queue chung)", svc[2])])
    shot(ui, "cau-2-queues.png", "/queues/%2F/chung", expand=(r"Consumers \(", "Bindings"))
    for p in svc:
        p.stop()


def cau3(browser, ui) -> None:
    courses = ["INT3105", "INT2208", "INT3306", "INT3507", "INT3401"]
    header = "$ uv run dk-dangky register {} <mã môn> 3   (5 lần, lúc Học phí đã tắt)"

    # 3a: queue tạm
    reset()
    tam = service("hoc-phi-tam", "dk-hocphi", "--temporary")
    tam.stop()
    reg_a = register_many("dang-ky-a", header.format("22020003"), [("22020003", c) for c in courses])
    q_a = cmd("list-queues-a", *QUEUES_CMD)
    shot(ui, "cau-3-queues-tam.png", "/queues", full=False)
    bat_lai = service("hoc-phi-bat-lai", "dk-hocphi", "--temporary")
    time.sleep(2)
    terminal(browser, "cau-3-queue-tam.png",
             [("hoc-phi (queue tạm): tắt", tam), ("dang-ky", reg_a),
              ("rabbitmqctl: không còn queue của Học phí", q_a), ("hoc-phi (queue tạm): bật lại, không nhận gì", bat_lai)])
    bat_lai.stop()

    # 3b: queue durable + message persistent + ack thủ công (bản mặc định)
    reset()
    service("tmp-tao-queue", "dk-hocphi").stop()  # chạy một lần cho queue hoc_phi_queue được tạo, rồi tắt
    reg_b = register_many("dang-ky-b", header.format("22020004"), [("22020004", c) for c in courses])
    q_b1 = cmd("list-queues-b1", *QUEUES_CMD)
    shot(ui, "cau-3-queues.png", "/queues")
    cmd("restart", "docker", "restart", "rabbit")
    wait_rabbit()
    time.sleep(8)
    q_b2 = cmd("list-queues-b2", *QUEUES_CMD)
    tuition = service("hoc-phi-durable", "dk-hocphi")
    tuition.wait_for("Tổng học phí", 5)
    terminal(browser, "cau-3-queue-ben.png",
             [("dang-ky (Học phí đang tắt)", reg_b), ("rabbitmqctl: trước khi restart", q_b1),
              ("rabbitmqctl: sau docker restart rabbit", q_b2), ("hoc-phi (queue durable): bật lại", tuition)])
    tuition.stop()


def cau4(browser, ui) -> None:
    reset()
    svc = [service("email", "dk-email"), service("hoc-phi", "dk-hocphi"),
           service("tkb", "dk-tkb"), service("thong-ke", "dk-thongke")]
    items = [("22020005", "INT3105"), ("22020006", "INT3105"), ("22020005", "INT3306")]
    reg = register_many("dang-ky", "$ uv run dk-dangky register <mã SV> <mã môn> 3   (3 lần)", items)
    wait_messages(svc, 12)
    grep = Proc("grep", ["grep", "-ciE", "email|tuition|hoc_phi|tkb|timetable|thong_ke|stats", "dangky/registration.py"],
                "grep -ciE 'email|tuition|hoc_phi|tkb|timetable|thong_ke|stats' dangky/registration.py").finish()
    wc = cmd("wc", "wc", "-l", "dangky/enrollment_stats.py")
    check = Log.join("kiem-tra", grep, wc)
    terminal(browser, "cau-4-terminal.png",
             [("dang-ky: không sửa gì", reg), ("registration.py có nhắc tới service nào không? (0 dòng)", check),
              ("email", svc[0]), ("hoc-phi", svc[1]), ("tkb", svc[2]), ("thong-ke (chương trình mới)", svc[3])])
    for p in svc:
        p.stop()


def cau5(browser, ui) -> None:
    reset()
    nodedup = service("hoc-phi-no-dedup", "dk-hocphi", "--no-dedup")
    eid = register("dang-ky-a1", "22020007", "INT3105")
    nodedup.wait_for("Tổng học phí", 1)
    dk("dang-ky-a2", "dk-dangky", "resend", eid).finish()
    nodedup.wait_for("Tổng học phí", 2)
    reg_a = Log.join("dang-ky-a", Log(LOGS / "dang-ky-a1.log"), Log(LOGS / "dang-ky-a2.log"))
    nodedup.stop()

    dedup = service("hoc-phi-dedup", "dk-hocphi")
    eid = register("dang-ky-b1", "22020008", "INT3105")
    dedup.wait_for("Tổng học phí", 1)
    dk("dang-ky-b2", "dk-dangky", "resend", eid).finish()
    dedup.wait_for("Bỏ qua", 1)
    reg_b = Log.join("dang-ky-b", Log(LOGS / "dang-ky-b1.log"), Log(LOGS / "dang-ky-b2.log"))
    terminal(browser, "cau-5-terminal.png",
             [("dang-ky: gửi rồi gửi lại cùng một thông báo", reg_a), ("hoc-phi --no-dedup (không chống trùng)", nodedup),
              ("dang-ky: gửi rồi gửi lại cùng một thông báo", reg_b), ("hoc-phi (bản mặc định, có chống trùng)", dedup)])
    dedup.stop()


def main() -> None:
    IMG.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=CHROME, args=["--no-sandbox"])
        try:
            ui = browser.new_page(viewport={"width": 1280, "height": 760})
            ui.goto(UI)
            ui.fill("input[name=username]", "guest")
            ui.fill("input[name=password]", "guest")
            ui.click("input[type=submit]")
            ui.wait_for_timeout(2000)
            steps = {f.__name__: f for f in (cai_dat, cau1, cau2, cau3, cau4, cau5)}
            for name in sys.argv[1:] or steps:  # chạy riêng: scripts/chup_anh.py cai_dat cau3
                steps[name](browser, ui)
        finally:
            browser.close()


if __name__ == "__main__":
    main()
