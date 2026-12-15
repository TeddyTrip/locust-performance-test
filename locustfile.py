import argparse
import math
from flask import jsonify, request
from locust import HttpUser, task, events


def parse_non_negative_float(value: str) -> float:
    try:
        num = float(value)
    except (TypeError, ValueError):
        raise argparse.ArgumentTypeError(f"Nilai '{value}' harus berupa angka valid.")
    if math.isnan(num) or math.isinf(num) or num < 0:
        raise argparse.ArgumentTypeError(f"Nilai '{value}' harus >= 0 dan bukan NaN/inf.")
    return num


def parse_positive_float(value: str) -> float:
    try:
        num = float(value)
    except (TypeError, ValueError):
        raise argparse.ArgumentTypeError(f"Nilai '{value}' harus berupa angka valid.")
    if math.isnan(num) or math.isinf(num) or num <= 0:
        raise argparse.ArgumentTypeError(f"Nilai '{value}' harus > 0 dan bukan NaN/inf.")
    return num


@events.init_command_line_parser.add_listener
def on_init_command_line_parser(parser):
    parser.add_argument(
        "--think-time",
        type=parse_non_negative_float,
        default=1.0,
        help="Think time antar request dalam detik (>= 0)",
    )
    parser.add_argument(
        "--connect-timeout",
        type=parse_positive_float,
        default=5.0,
        help="Connect timeout per request dalam detik (> 0)",
    )
    parser.add_argument(
        "--response-timeout",
        type=parse_positive_float,
        default=10.0,
        help="Response timeout per request dalam detik (> 0)",
    )


@events.init.add_listener
def on_locust_init(environment, **kwargs):
    if environment.web_ui:
        @environment.web_ui.app.before_request
        def validate_swarm_form():
            if request.method == "POST" and request.path == "/swarm":
                checks = [
                    ("think_time", "Think time", False),
                    ("connect_timeout", "Connect timeout", True),
                    ("response_timeout", "Response timeout", True),
                ]
                for field_name, label, must_be_positive in checks:
                    raw_val = request.form.get(field_name)
                    if raw_val is None or str(raw_val).strip() == "":
                        return jsonify({"success": False, "message": f"{label} wajib diisi."}), 400
                    try:
                        num = float(raw_val)
                    except (TypeError, ValueError):
                        return jsonify({"success": False, "message": f"{label} harus berupa angka valid."}), 400

                    if math.isnan(num) or math.isinf(num):
                        return jsonify({"success": False, "message": f"{label} tidak boleh NaN atau inf."}), 400

                    if must_be_positive and num <= 0:
                        return jsonify({"success": False, "message": f"{label} harus > 0."}), 400
                    if not must_be_positive and num < 0:
                        return jsonify({"success": False, "message": f"{label} harus >= 0."}), 400


class HomepageUser(HttpUser):
    def _get_option(self, name: str, fallback: float) -> float:
        options = getattr(self.environment, "parsed_options", None)
        return float(getattr(options, name, fallback))

    def wait_time(self) -> float:
        # Mengembalikan detik (float) secara langsung agar kompatibel dengan self.wait() & loop task
        return self._get_option("think_time", 1.0)

    def _clear_cookies(self):
        self.client.cookies.clear()

    def _apply_headers(self):
        # Sesuaikan User-Agent agar sama dengan HTTP Headers di JMX
        self.client.headers.update({
            "User-Agent": "ApacheJMeter/5.6.3",
            "Connection": "keep-alive",
        })

    def on_start(self):
        self._apply_headers()
        self._clear_cookies()
        # Think time sebelum request pertama (mengikuti ConstantTimer JMeter)
        self.wait()

    @task
    def homepage(self):
        self._apply_headers()
        self._clear_cookies()

        connect_timeout = self._get_option("connect_timeout", 5.0)
        response_timeout = self._get_option("response_timeout", 10.0)

        with self.client.get(
            "/",
            name="GET Homepage",
            allow_redirects=True,
            timeout=(connect_timeout, response_timeout),
            catch_response=True,
        ) as response:
            if response.status_code != 200:
                response.failure(f"Unexpected status code: {response.status_code}")