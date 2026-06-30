#!/usr/bin/env python3
"""Serve the local report and guarded trash/open actions."""

from __future__ import annotations

import json
import os
import secrets
import shutil
import subprocess
import sys
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any


HERE = os.path.dirname(os.path.abspath(__file__))
TEMPLATE = os.path.join(HERE, "..", "assets", "report_template.html")
HOME = os.path.realpath(os.path.expanduser("~"))
TOKEN = secrets.token_urlsafe(24)

DATA: dict[str, Any] = {}
TEMPLATE_HTML = ""
TRASH_ALLOW: set[str] = set()
OPEN_ALLOW: set[str] = set()
KILL_ALLOW: set[int] = set()


def expand(path: str) -> str:
    return os.path.realpath(os.path.expanduser(path))


def open_roots() -> tuple[str, ...]:
    roots = [HOME]
    if sys.platform == "darwin":
        roots.append("/Applications")
    elif sys.platform.startswith("win"):
        for key in ("ProgramFiles", "ProgramFiles(x86)"):
            value = os.environ.get(key)
            if value:
                roots.append(os.path.realpath(value))
    return tuple(roots)


def is_under(path: str, roots: tuple[str, ...]) -> bool:
    return any(path == root or path.startswith(root + os.sep) for root in roots)


def load(src: str) -> tuple[dict[str, Any], str, set[str], set[str], set[int]]:
    with open(src, "r", encoding="utf-8") as handle:
        data = json.load(handle)
    with open(TEMPLATE, "r", encoding="utf-8") as handle:
        template = handle.read()
    trash_allow: set[str] = set()
    open_allow: set[str] = set()
    for item in data.get("green", []):
        for path in item.get("trash_paths") or []:
            resolved = expand(path)
            trash_allow.add(resolved)
            open_allow.add(resolved)
    for item in data.get("yellow", []):
        if item.get("path"):
            resolved = expand(item["path"])
            if os.path.exists(resolved):
                open_allow.add(resolved)
        for path in item.get("trash_paths") or []:
            resolved = expand(path)
            trash_allow.add(resolved)
            open_allow.add(resolved)
    for item in data.get("red", []):
        for path in item.get("app_paths") or []:
            resolved = expand(path)
            if os.path.exists(resolved):
                open_allow.add(resolved)
    kill_allow = {int(pid) for pid in data.get("performance", {}).get("terminable_pids", [])}
    return data, template, trash_allow, open_allow, kill_allow


def move_to_trash(path: str) -> None:
    if sys.platform == "darwin":
        script = 'tell application "Finder" to delete (POSIX file %s as alias)' % json.dumps(path)
        result = subprocess.run(["osascript", "-e", script], capture_output=True, text=True)
        if result.returncode != 0:
            dest = os.path.join(HOME, ".Trash", os.path.basename(path.rstrip("/")) + "." + time.strftime("%H%M%S"))
            shutil.move(path, dest)
    elif sys.platform.startswith("win"):
        trash_windows(path)
    else:
        raise OSError("仅支持 macOS / Windows 的废纸篓或回收站。")


def trash_windows(path: str) -> None:
    import ctypes
    from ctypes import wintypes

    class SHFILEOPSTRUCTW(ctypes.Structure):
        _fields_ = [
            ("hwnd", wintypes.HWND),
            ("wFunc", wintypes.UINT),
            ("pFrom", wintypes.LPCWSTR),
            ("pTo", wintypes.LPCWSTR),
            ("fFlags", ctypes.c_uint16),
            ("fAnyOperationsAborted", wintypes.BOOL),
            ("hNameMappings", ctypes.c_void_p),
            ("lpszProgressTitle", wintypes.LPCWSTR),
        ]

    op = SHFILEOPSTRUCTW()
    op.wFunc = 3
    op.pFrom = os.path.abspath(path) + "\x00\x00"
    op.fFlags = 0x0040 | 0x0010 | 0x0004
    rc = ctypes.windll.shell32.SHFileOperationW(ctypes.byref(op))
    if rc != 0:
        raise OSError(f"移动到回收站失败，Windows Shell 返回 {rc}")


def open_in_file_manager(path: str) -> None:
    target = path if os.path.isdir(path) else os.path.dirname(path)
    if sys.platform == "darwin":
        if target.rstrip("/").endswith(".app"):
            result = subprocess.run(["open", "-R", target], capture_output=True, text=True)
        else:
            result = subprocess.run(["open", target], capture_output=True, text=True)
            if result.returncode != 0:
                result = subprocess.run(["open", "-R", target], capture_output=True, text=True)
        if result.returncode != 0:
            raise OSError((result.stderr or "打开失败").strip())
    elif sys.platform.startswith("win"):
        subprocess.run(["explorer", target])
    else:
        raise OSError("打开文件夹仅支持 macOS / Windows。")


def open_process_monitor() -> None:
    if sys.platform == "darwin":
        subprocess.run(["open", "-a", "Activity Monitor"])
    elif sys.platform.startswith("win"):
        subprocess.run(["taskmgr"])
    else:
        raise OSError("打开进程管理器仅支持 macOS / Windows。")


def terminate_process(pid: int) -> None:
    if pid not in KILL_ALLOW:
        raise OSError(f"进程不在可终止白名单：{pid}")
    if pid in (os.getpid(), os.getppid()) or pid <= 1:
        raise OSError("拒绝终止当前服务或系统进程。")
    if sys.platform == "darwin":
        os.kill(pid, 15)
    elif sys.platform.startswith("win"):
        subprocess.run(["taskkill", "/PID", str(pid), "/T"], check=True)
    else:
        raise OSError("终止进程仅支持 macOS / Windows。")


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args: Any) -> None:
        return

    def send_body(self, code: int, body: str, ctype: str = "application/json") -> None:
        payload = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self) -> None:
        if self.path not in ("/", "/index.html"):
            self.send_body(404, "not found", "text/plain")
            return
        blob = json.dumps(DATA, ensure_ascii=False)
        config = json.dumps({"token": TOKEN, "endpoint": "/action"})
        html = TEMPLATE_HTML.replace("__REPORT_DATA__", blob).replace("__ACTION_CONFIG__", config)
        self.send_body(200, html, "text/html; charset=utf-8")

    def do_POST(self) -> None:
        if self.path != "/action":
            self.send_body(404, json.dumps({"ok": False, "error": "not found"}))
            return
        host = (self.headers.get("Host") or "").split(":")[0]
        if host not in ("127.0.0.1", "localhost"):
            self.send_body(403, json.dumps({"ok": False, "error": "Host 不被允许"}))
            return
        try:
            length = int(self.headers.get("Content-Length", 0))
            request = json.loads(self.rfile.read(length) or b"{}")
        except Exception:
            self.send_body(400, json.dumps({"ok": False, "error": "请求格式错误"}))
            return
        if request.get("token") != TOKEN:
            self.send_body(403, json.dumps({"ok": False, "error": "token 校验失败"}))
            return
        mode = request.get("mode")
        if mode == "open_monitor":
            try:
                open_process_monitor()
                self.send_body(200, json.dumps({"ok": True, "done": ["monitor"]}, ensure_ascii=False))
            except Exception as exc:
                self.send_body(500, json.dumps({"ok": False, "error": str(exc)}))
            return
        if mode == "terminate_process":
            try:
                pid = int(request.get("pid"))
                terminate_process(pid)
                self.send_body(200, json.dumps({"ok": True, "done": [pid]}, ensure_ascii=False))
            except Exception as exc:
                self.send_body(500, json.dumps({"ok": False, "error": str(exc)}))
            return
        if mode not in ("trash", "open"):
            self.send_body(400, json.dumps({"ok": False, "error": "只支持移到废纸篓/回收站、打开文件夹或处理白名单进程"}))
            return
        allow = TRASH_ALLOW if mode == "trash" else OPEN_ALLOW
        roots = (HOME,) if mode == "trash" else open_roots()
        done = []
        for raw_path in request.get("paths") or []:
            path = expand(raw_path)
            if path not in allow:
                self.send_body(403, json.dumps({"ok": False, "error": f"路径不在白名单：{raw_path}"}))
                return
            if not is_under(path, roots):
                self.send_body(403, json.dumps({"ok": False, "error": f"路径越界：{raw_path}"}))
                return
            try:
                if mode == "open":
                    open_in_file_manager(path)
                elif os.path.exists(path):
                    move_to_trash(path)
                done.append(raw_path)
            except Exception as exc:
                self.send_body(500, json.dumps({"ok": False, "error": str(exc)}))
                return
        self.send_body(200, json.dumps({"ok": True, "done": done}, ensure_ascii=False))


def main() -> int:
    if len(sys.argv) != 2:
        print("Usage: serve_report.py <analysis.json>")
        return 1
    global DATA, TEMPLATE_HTML, TRASH_ALLOW, OPEN_ALLOW, KILL_ALLOW
    DATA, TEMPLATE_HTML, TRASH_ALLOW, OPEN_ALLOW, KILL_ALLOW = load(sys.argv[1])
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    url = f"http://127.0.0.1:{server.server_address[1]}/"
    print("半撇电脑体检报告已启动：" + url)
    print(f"可移废纸篓/回收站路径 {len(TRASH_ALLOW)} 个；可打开定位路径 {len(OPEN_ALLOW)} 个；可终止低风险进程 {len(KILL_ALLOW)} 个。")
    print("用完按 Ctrl+C 停止服务。服务停止后网页按钮会失效。")
    webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n已停止服务。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
