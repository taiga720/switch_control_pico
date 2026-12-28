#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""スマホ操作用Webサーバーの共通部分 (PokeCon本体とランチャーで使用)。"""
from __future__ import annotations

import hmac
import json
import os
import secrets
import socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from logging import getLogger

LAUNCHER_PORT = 8764
POKECON_PORT = 8765

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

logger = getLogger(__name__)


def load_token(profile):
    path = os.path.join(BASE_DIR, "profiles", profile, "remote_token.txt")
    if os.path.exists(path):
        with open(path, encoding="utf-8") as file:
            token = file.read().strip()
        if token:
            return token
    token = secrets.token_urlsafe(18)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as file:
        file.write(token + "\n")
    return token


def is_listening(port):
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=0.3):
            return True
    except OSError:
        return False


class RemoteServer(ThreadingHTTPServer):
    daemon_threads = True
    # WindowsのSO_REUSEADDRは使用中のポートにも重複して割り当てできてしまうため無効にする。
    allow_reuse_address = False


class RemoteHandler(BaseHTTPRequestHandler):
    """tokenとpage_pathはサブクラスで指定する。"""

    timeout = 15
    token = ""
    page_path = ""

    def log_message(self, format, *args):
        logger.debug(format % args)

    def send_page(self):
        with open(self.page_path, "rb") as file:
            self.send_body(200, "text/html; charset=utf-8", file.read())

    def authorized(self):
        supplied = self.headers.get("X-Token", "").encode("utf-8", "replace")
        if self.token and hmac.compare_digest(supplied, self.token.encode("utf-8")):
            return True
        self.send_json(401, {"error": "認証できません。QRコードを読み取り直してください。"})
        return False

    def send_json(self, code, value):
        body = json.dumps(value, ensure_ascii=False).encode("utf-8")
        self.send_body(code, "application/json; charset=utf-8", body)

    def send_body(self, code, content_type, body):
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.end_headers()
        self.wfile.write(body)
