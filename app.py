# -*- coding: utf-8 -*-
"""补番计划 - entry point.

Usage:
    python app.py                 # start on http://127.0.0.1:8765 and open a browser
    python app.py --no-browser    # do not open a browser automatically
    python app.py --port 9000     # use another port
"""
import argparse
import logging
import logging.handlers
import os
import socket
import sys
import threading
import time
import urllib.error
import urllib.request
import webbrowser
from pathlib import Path

from animeauto import APP_ID, APP_NAME, APP_VERSION
from animeauto.runtime import Runtime
from animeauto.web import create_app

DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8765


def setup_logging(data_dir):
    data_dir.mkdir(parents=True, exist_ok=True)
    root = logging.getLogger()
    root.setLevel(logging.INFO)
    formatter = logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s", "%Y-%m-%d %H:%M:%S")
    file_handler = logging.handlers.RotatingFileHandler(
        str(data_dir / "app.log"), maxBytes=2 * 1024 * 1024, backupCount=3, encoding="utf-8"
    )
    file_handler.setFormatter(formatter)
    file_handler.setLevel(logging.INFO)
    root.addHandler(file_handler)
    stream_handler = logging.StreamHandler()
    stream_handler.setFormatter(formatter)
    stream_handler.setLevel(logging.INFO)
    root.addHandler(stream_handler)
    logging.getLogger("werkzeug").setLevel(logging.WARNING)
    # Keep access logs out of the rotating file to avoid noise; errors still go there.
    logging.getLogger("werkzeug").addHandler(file_handler)
    logging.getLogger("werkzeug").propagate = False


def port_in_use(host, port):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(0.6)
        try:
            return sock.connect_ex((host, port)) == 0
        except OSError:
            return False


def running_instance(host, port):
    """Return True if an existing instance of *this app* answers on the port."""
    url = "http://{}:{}/api/ping".format("127.0.0.1" if host in ("0.0.0.0", "::") else host, port)
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with opener.open(url, timeout=1.5) as response:
            payload = response.read(4096).decode("utf-8", "replace")
        return APP_ID in payload and '"ok":true' in payload.replace(" ", "")
    except (urllib.error.URLError, OSError, ValueError):
        return False


def choose_port(host, preferred):
    for port in range(preferred, preferred + 20):
        if not port_in_use(host, port):
            return port
        if running_instance(host, port):
            return None
    raise RuntimeError("端口 {}–{} 均被占用".format(preferred, preferred + 19))


def wait_and_open_browser(url, delay=1.1):
    if os.environ.get("ANIME_AUTO_NO_BROWSER") == "1":
        return

    def _open():
        try:
            time.sleep(delay)
            webbrowser.open(url)
        except Exception:
            pass

    threading.Thread(target=_open, name="open-browser", daemon=True).start()


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description="补番计划 - 自动追番与种子下载")
    parser.add_argument("--host", default=os.environ.get("ANIME_AUTO_HOST", DEFAULT_HOST))
    parser.add_argument("--port", type=int, default=int(os.environ.get("ANIME_AUTO_PORT", DEFAULT_PORT)))
    parser.add_argument("--data-dir", default=os.environ.get("ANIME_AUTO_DATA_DIR", ""))
    parser.add_argument("--no-browser", action="store_true", help="启动后不自动打开浏览器")
    parser.add_argument("--version", action="version", version="{} {}".format(APP_NAME, APP_VERSION))
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    root_dir = Path(__file__).resolve().parent
    data_dir = Path(args.data_dir).expanduser().resolve() if args.data_dir else (root_dir / "data")
    setup_logging(data_dir)
    log = logging.getLogger("animeauto")

    host = args.host
    try:
        port = choose_port(host, args.port)
    except RuntimeError as exc:
        print("启动失败: {}".format(exc))
        return 1
    if port is None:
        url = "http://127.0.0.1:{}/".format(args.port)
        print("{} 已经在运行: {}".format(APP_NAME, url))
        if not args.no_browser:
            webbrowser.open(url)
        return 0

    no_browser = args.no_browser or os.environ.get("ANIME_AUTO_NO_BROWSER") == "1"
    runtime = Runtime(root_dir, data_dir=data_dir)
    app = create_app(runtime)
    runtime.scheduler.start()
    url = "http://127.0.0.1:{}/".format(port)

    client = runtime.client_status()
    if client.get("available"):
        client_label = "{}（{}）".format(client.get("name"), client.get("path"))
    else:
        client_label = "未检测到（请在设置中选择迅雷或 BitComet）"
    banner = (
        "\n"
        "  {name} {version}\n"
        "  新番汇集 · 订阅追番 · 自动发送到迅雷 / BitComet\n"
        "\n"
        "  访问地址: {url}\n"
        "  数据目录: {data}\n"
        "  下载客户端: {client}\n"
        "  按 Ctrl+C 停止程序\n"
    ).format(
        name=APP_NAME, version=APP_VERSION, url=url, data=runtime.data_dir, client=client_label
    )
    print(banner)
    log.info("Starting %s %s on %s (data=%s, client=%s)", APP_NAME, APP_VERSION, url, runtime.data_dir, client.get("name") or "none")
    if not no_browser:
        wait_and_open_browser(url, delay=1.2)
    try:
        app.run(host=host, port=port, debug=False, use_reloader=False, threaded=True)
    except KeyboardInterrupt:
        pass
    finally:
        runtime.scheduler.stop()
        runtime.sender.shutdown()
        log.info("Stopped")
    return 0


if __name__ == "__main__":
    sys.exit(main())
