import json
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

# Karena file ini berada di <root>/tests/check_migration.py,
# root proyek ada dua tingkat ke atas dari __file__.
PROJECT_DIR = Path(__file__).resolve().parent.parent
LOCUSTFILE = PROJECT_DIR / "locustfile.py"

if str(PROJECT_DIR) not in sys.path:
    sys.path.insert(0, str(PROJECT_DIR))


def get_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class DummyScenarioHandler(BaseHTTPRequestHandler):
    """
    Dummy HTTP server lokal di 127.0.0.1 (tidak menembak server asli).
    Mode yang didukung:
      - redirect_302 : balas 302 ke /final-page (yang balas 200) + Set-Cookie
      - http_503     : balas 503 Service Unavailable
      - timeout      : tidur lebih lama dari response_timeout
    """

    mode = "redirect_302"
    sleep_seconds = 2.0
    lock = threading.Lock()
    recorded_requests = []

    def log_message(self, format, *args):
        return

    def _safe_write(self, data: bytes):
        try:
            self.wfile.write(data)
        except (ConnectionAbortedError, BrokenPipeError, ConnectionResetError):
            pass

    def _record(self, path: str):
        headers_dict = {k.lower(): v for k, v in self.headers.items()}
        with self.lock:
            self.recorded_requests.append({
                "path": path,
                "timestamp": time.monotonic(),
                "headers": headers_dict,
                "cookie": headers_dict.get("cookie", ""),
            })

    def do_GET(self):
        self._record(self.path)

        with self.lock:
            current_mode = self.mode
            delay = self.sleep_seconds

        if self.path.startswith("/final-page"):
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Length", "2")
            self.end_headers()
            self._safe_write(b"OK")
            return

        if current_mode == "redirect_302":
            self.send_response(302)
            self.send_header("Location", "/final-page")
            self.send_header("Set-Cookie", f"session_iter_{len(self.recorded_requests)}=abc123; Path=/")
            self.send_header("Content-Length", "0")
            self.end_headers()
        elif current_mode == "http_503":
            body = b"Service Unavailable"
            self.send_response(503)
            self.send_header("Content-Type", "text/plain")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self._safe_write(body)
        elif current_mode == "timeout":
            time.sleep(delay)
            body = b"Late Response"
            try:
                self.send_response(200)
                self.send_header("Content-Type", "text/plain")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self._safe_write(body)
            except (ConnectionAbortedError, BrokenPipeError, ConnectionResetError):
                pass
        else:
            self.send_response(200)
            self.end_headers()
            self._safe_write(b"OK")


class DummyServerManager:
    def __init__(self, host: str = "127.0.0.1", port: int = 0):
        self.host = host
        self.port = port if port else get_free_port()
        self.server = ThreadingHTTPServer((self.host, self.port), DummyScenarioHandler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)

    @property
    def base_url(self) -> str:
        return f"http://{self.host}:{self.port}"

    def set_mode(self, mode: str, sleep_seconds: float = 2.0):
        with DummyScenarioHandler.lock:
            DummyScenarioHandler.mode = mode
            DummyScenarioHandler.sleep_seconds = sleep_seconds

    def reset_records(self):
        with DummyScenarioHandler.lock:
            DummyScenarioHandler.recorded_requests.clear()

    def get_records(self):
        with DummyScenarioHandler.lock:
            return list(DummyScenarioHandler.recorded_requests)

    def start(self):
        self.thread.start()

    def stop(self):
        self.server.shutdown()
        self.server.server_close()


def run_locust_headless(
    target_url: str,
    out_dir: Path,
    case_name: str,
    users: int = 1,
    spawn_rate: float = 1.0,
    run_time: str = "3s",
    think_time: float = 0.2,
    connect_timeout: float = 1.0,
    response_timeout: float = 0.5,
):
    case_dir = out_dir / case_name
    case_dir.mkdir(parents=True, exist_ok=True)
    csv_prefix = case_dir / "run"
    html_file = case_dir / "run.html"

    cmd = [
        sys.executable,
        "-m",
        "locust",
        "-f",
        str(LOCUSTFILE),
        "--headless",
        "-H",
        target_url,
        "-u",
        str(users),
        "-r",
        str(spawn_rate),
        "-t",
        run_time,
        "--think-time",
        str(think_time),
        "--connect-timeout",
        str(connect_timeout),
        "--response-timeout",
        str(response_timeout),
        "--csv",
        str(csv_prefix),
        "--html",
        str(html_file),
        "--exit-code-on-error",
        "1",
    ]
    proc = subprocess.run(cmd, cwd=str(PROJECT_DIR), capture_output=True, text=True)
    csv_files = list(case_dir.glob("*.csv"))
    return proc, csv_files, html_file


def stop_swarm_web_ui(web_base: str):
    """Mencoba menghentikan swarm lewat POST /stop lalu fallback ke GET /stop."""
    for method, data in (("POST", b""), ("GET", None)):
        req = urllib.request.Request(f"{web_base}/stop", data=data, method=method)
        try:
            with urllib.request.urlopen(req, timeout=3) as resp:
                if resp.status in (200, 204):
                    return
        except urllib.error.HTTPError as e:
            if e.code == 405:
                continue
            raise
    raise AssertionError("Endpoint /stop menolak baik POST maupun GET dengan HTTP 405")


def test_cli_negative_think_time():
    print("[TEST] CLI menolak --think-time negatif...")
    cmd = [
        sys.executable,
        "-m",
        "locust",
        "-f",
        str(LOCUSTFILE),
        "--headless",
        "-H",
        "http://127.0.0.1:18080",
        "-u",
        "1",
        "-r",
        "1",
        "-t",
        "1s",
        "--think-time",
        "-0.5",
    ]
    proc = subprocess.run(cmd, cwd=str(PROJECT_DIR), capture_output=True, text=True)
    assert proc.returncode != 0, "Seharusnya gagal (exit code != 0) untuk think-time negatif"
    assert "GET /" not in (proc.stdout + proc.stderr)
    print("  -> PASS: think-time negatif ditolak sebelum load dimulai.")


def test_headless_cases(dummy: DummyServerManager, tmp_root: Path):
    # 1. Redirect 302 (sukses setelah mengikuti redirect ke 200)
    print("[TEST] Headless Case 1: Redirect 302 (sukses)...")
    dummy.set_mode("redirect_302")
    dummy.reset_records()
    proc, csv_files, html_file = run_locust_headless(
        target_url=dummy.base_url,
        out_dir=tmp_root,
        case_name="case_302",
        users=1,
        spawn_rate=1,
        run_time="3s",
        think_time=0.3,
        connect_timeout=1.0,
        response_timeout=2.0,
    )
    assert proc.returncode == 0, f"Expected exit code 0, got {proc.returncode}\n{proc.stdout}\n{proc.stderr}"
    assert len(csv_files) > 0 and all(f.stat().st_size > 0 for f in csv_files), "File CSV tidak terbentuk / kosong"
    assert html_file.exists() and html_file.stat().st_size > 0, "File HTML tidak terbentuk / kosong"

    records = dummy.get_records()
    assert len(records) >= 2, "Seharusnya ada request awal dan request hasil redirect"
    for r in records:
        ua = r["headers"].get("user-agent", "")
        conn = r["headers"].get("connection", "")
        assert "jmeter" in ua.lower() or len(ua) > 0, f"User-Agent tidak terkirim: {r['headers']}"
        assert "keep-alive" in conn.lower(), f"Header keep-alive tidak terkirim: {r['headers']}"

    root_reqs = [r for r in records if r["path"] == "/"]
    if len(root_reqs) >= 2:
        assert root_reqs[1]["cookie"] == "", f"Cookie terbawa antar iterasi: {root_reqs[1]['cookie']}"
        gap = root_reqs[1]["timestamp"] - root_reqs[0]["timestamp"]
        assert gap >= 0.25, f"Jeda antar iterasi terlalu cepat ({gap:.3f}s), ekspektasi ~0.3s"

    print("  -> PASS: 302 sukses, CSV/HTML ada, header & isolasi cookie & think time sesuai.")

    # 2. HTTP 503 (gagal -> exit code nonzero, CSV & HTML tetap terbentuk)
    print("[TEST] Headless Case 2: HTTP 503 (gagal)...")
    dummy.set_mode("http_503")
    dummy.reset_records()
    proc, csv_files, html_file = run_locust_headless(
        target_url=dummy.base_url,
        out_dir=tmp_root,
        case_name="case_503",
        users=1,
        spawn_rate=1,
        run_time="3s",
        think_time=0.2,
        connect_timeout=1.0,
        response_timeout=2.0,
    )
    assert proc.returncode != 0, f"Expected nonzero exit code on HTTP 503, got {proc.returncode}"
    assert len(csv_files) > 0 and any(f.stat().st_size > 0 for f in csv_files), "File CSV harus tetap terbentuk meski gagal"
    assert html_file.exists() and html_file.stat().st_size > 0, "File HTML harus tetap terbentuk meski gagal"
    print("  -> PASS: HTTP 503 terdeteksi gagal, exit code nonzero, CSV & HTML terbentuk.")

    # 3. Read timeout (gagal -> exit code nonzero, CSV & HTML tetap terbentuk)
    print("[TEST] Headless Case 3: Read timeout (gagal)...")
    dummy.set_mode("timeout", sleep_seconds=1.5)
    dummy.reset_records()
    proc, csv_files, html_file = run_locust_headless(
        target_url=dummy.base_url,
        out_dir=tmp_root,
        case_name="case_timeout",
        users=1,
        spawn_rate=1,
        run_time="3s",
        think_time=0.2,
        connect_timeout=0.5,
        response_timeout=0.25,
    )
    assert proc.returncode != 0, f"Expected nonzero exit code on read timeout, got {proc.returncode}"
    assert len(csv_files) > 0 and any(f.stat().st_size > 0 for f in csv_files), "File CSV harus tetap terbentuk saat timeout"
    assert html_file.exists() and html_file.stat().st_size > 0, "File HTML harus tetap terbentuk saat timeout"
    print("  -> PASS: Read timeout terdeteksi gagal, exit code nonzero, CSV & HTML terbentuk.")


def test_web_ui_endpoints(dummy: DummyServerManager):
    print("[TEST] Web UI: custom fields, validasi invalid input, jeda awal, auto-stop, restart, stop, download...")
    web_port = get_free_port()
    web_base = f"http://127.0.0.1:{web_port}"
    dummy.set_mode("redirect_302")
    dummy.reset_records()

    cmd = [
        sys.executable,
        "-m",
        "locust",
        "-f",
        str(LOCUSTFILE),
        "-H",
        dummy.base_url,
        "--web-host",
        "127.0.0.1",
        "--web-port",
        str(web_port),
    ]
    proc = subprocess.Popen(cmd, cwd=str(PROJECT_DIR), stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)

    try:
        deadline = time.monotonic() + 15
        html_page = ""
        while time.monotonic() < deadline:
            try:
                with urllib.request.urlopen(f"{web_base}/", timeout=2) as resp:
                    if resp.status == 200:
                        html_page = resp.read().decode("utf-8", errors="ignore")
                        break
            except Exception:
                time.sleep(0.3)
        assert html_page, "Web UI tidak merespons dalam batas waktu"

        for field_name in ("think_time", "connect_timeout", "response_timeout"):
            assert field_name in html_page, f"Field custom '{field_name}' tidak muncul di Web UI"

        invalid_payloads = [
            {"user_count": "1", "spawn_rate": "1", "host": dummy.base_url, "think_time": "-1", "connect_timeout": "1", "response_timeout": "1"},
            {"user_count": "1", "spawn_rate": "1", "host": dummy.base_url, "think_time": "0.2", "connect_timeout": "0", "response_timeout": "1"},
            {"user_count": "1", "spawn_rate": "1", "host": dummy.base_url, "think_time": "abc", "connect_timeout": "1", "response_timeout": "1"},
        ]
        for bad_data in invalid_payloads:
            encoded = urllib.parse.urlencode(bad_data).encode("utf-8")
            req = urllib.request.Request(f"{web_base}/swarm", data=encoded, method="POST")
            try:
                with urllib.request.urlopen(req, timeout=3) as resp:
                    assert resp.status >= 400, f"Input invalid seharusnya ditolak: {bad_data}"
            except urllib.error.HTTPError as e:
                assert e.code == 400, f"Expected HTTP 400 untuk input invalid {bad_data}, got {e.code}"

        good_data = {
            "user_count": "1",
            "spawn_rate": "1",
            "run_time": "2s",
            "host": dummy.base_url,
            "think_time": "0.6",
            "connect_timeout": "1.0",
            "response_timeout": "2.0",
        }
        req = urllib.request.Request(
            f"{web_base}/swarm",
            data=urllib.parse.urlencode(good_data).encode("utf-8"),
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=3) as resp:
            assert resp.status == 200

        time.sleep(0.35)
        records_early = dummy.get_records()
        assert len(records_early) == 0, "Seharusnya ada jeda (think time) sebelum request pertama"

        time.sleep(2.4)
        with urllib.request.urlopen(f"{web_base}/stats/requests", timeout=3) as resp:
            stats_payload = json.loads(resp.read().decode("utf-8"))
            assert stats_payload.get("state") in ("ready", "stopped"), f"Run seharusnya berhenti otomatis, state={stats_payload.get('state')}"

        req_restart = urllib.request.Request(
            f"{web_base}/swarm",
            data=urllib.parse.urlencode({**good_data, "run_time": "10s"}).encode("utf-8"),
            method="POST",
        )
        with urllib.request.urlopen(req_restart, timeout=3) as resp:
            assert resp.status == 200
        time.sleep(0.8)
        stop_swarm_web_ui(web_base)

        with urllib.request.urlopen(f"{web_base}/stats/report", timeout=5) as resp:
            assert resp.status == 200
            assert len(resp.read()) > 0, "Download HTML report kosong"

        for csv_path in ("/stats/requests/csv", "/stats/failures/csv"):
            with urllib.request.urlopen(f"{web_base}{csv_path}", timeout=5) as resp:
                assert resp.status == 200
                assert len(resp.read()) > 0, f"Download CSV {csv_path} kosong"

        print("  -> PASS: Web UI custom fields, validasi, jeda awal, auto-stop, restart/stop, dan download CSV/HTML berfungsi.")
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()


def main():
    assert LOCUSTFILE.exists(), f"locustfile.py tidak ditemukan di {LOCUSTFILE}"
    dummy = DummyServerManager(host="127.0.0.1", port=0)
    dummy.start()
    tmp_root = Path(tempfile.mkdtemp(prefix="locust_check_"))

    try:
        test_cli_negative_think_time()
        test_headless_cases(dummy, tmp_root)
        test_web_ui_endpoints(dummy)
        print("\nSEMUA PENGUJIAN DI check_migration.py BERHASIL!")
    finally:
        dummy.stop()
        shutil.rmtree(tmp_root, ignore_errors=True)


if __name__ == "__main__":
    main()