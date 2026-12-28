#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""サインイン時から待機し、スマホからの操作でPokeConを起動するプログラム。"""
from __future__ import annotations

import logging
import os
import subprocess
import threading

from RemoteHttp import (
    BASE_DIR,
    LAUNCHER_PORT,
    POKECON_PORT,
    RemoteHandler,
    RemoteServer,
    is_listening,
    load_token,
)

PROJECT_ROOT = os.path.dirname(os.path.dirname(BASE_DIR))
LOG_DIR = os.path.join(BASE_DIR, "log")

logger = logging.getLogger("launcher")


class Launcher:
    def __init__(self, project_root=PROJECT_ROOT, pokecon_port=POKECON_PORT, log_dir=LOG_DIR):
        self.project_root = project_root
        self.pokecon_port = pokecon_port
        self.log_path = os.path.join(log_dir, "launcher_pokecon.log")
        self._process = None
        self._lock = threading.Lock()

    def status(self):
        with self._lock:
            return self._status()

    def start(self):
        with self._lock:
            if self._status()["state"] in ("stopped", "failed"):
                self._launch()
            return self._status()

    def _status(self):
        if is_listening(self.pokecon_port):
            return {"state": "running", "port": self.pokecon_port}
        if self._process is None:
            return {"state": "stopped"}
        code = self._process.poll()
        if code is None:
            return {"state": "starting"}
        if code == 0:
            return {"state": "stopped"}
        return {"state": "failed", "log": self._log_tail()}

    def _launch(self):
        logger.info("Starting PokeCon")
        env = {**os.environ, "POKECON_NO_PAUSE": "1", "PYTHONIOENCODING": "utf-8"}
        with open(self.log_path, "wb") as log:
            self._process = subprocess.Popen(
                [os.environ["COMSPEC"], "/c", r".\PokeCon.cmd"],
                cwd=self.project_root,
                env=env,
                stdin=subprocess.DEVNULL,
                stdout=log,
                stderr=subprocess.STDOUT,
                creationflags=subprocess.CREATE_NO_WINDOW,
            )

    def _log_tail(self, lines=20):
        with open(self.log_path, encoding="utf-8", errors="replace") as file:
            return "".join(file.readlines()[-lines:])


def make_handler(launcher, access_token):
    class Handler(RemoteHandler):
        token = access_token
        page_path = os.path.join(BASE_DIR, "assets", "launcher.html")

        def do_GET(self):
            if self.path == "/":
                self.send_page()
            elif self.authorized():
                self._handle_api({"/api/status": launcher.status})

        def do_POST(self):
            if self.authorized():
                self._handle_api({"/api/start": launcher.start})

        def _handle_api(self, routes):
            func = routes.get(self.path)
            if func is None:
                self.send_json(404, {"error": "ページが見つかりません。"})
                return
            try:
                result = func()
            except OSError as error:
                logger.exception("Request failed")
                self.send_json(500, {"error": f"エラーが発生しました: {error}"})
            else:
                self.send_json(200, result)

    return Handler


def main():
    os.makedirs(LOG_DIR, exist_ok=True)
    logging.basicConfig(
        filename=os.path.join(LOG_DIR, "launcher.log"),
        filemode="w",
        encoding="utf-8",
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
    )
    try:
        server = RemoteServer(("0.0.0.0", LAUNCHER_PORT), make_handler(Launcher(), load_token("default")))
    except OSError:
        logger.exception("Port %d is unavailable", LAUNCHER_PORT)
        raise SystemExit(1)
    logger.info("Waiting on port %d", LAUNCHER_PORT)
    server.serve_forever()


if __name__ == "__main__":
    main()
