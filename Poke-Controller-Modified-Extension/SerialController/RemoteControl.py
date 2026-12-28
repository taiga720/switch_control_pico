#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""スマホのブラウザからショートカットのコマンドを開始・停止するためのWebサーバー。"""
from __future__ import annotations

import json
import os
import queue
import socket
import threading
import tkinter as tk
from collections import deque
from concurrent.futures import CancelledError, Future, TimeoutError as FutureTimeoutError
from logging import getLogger

import cv2

from Commands.PythonCommandBase import StopThread
from RemoteHttp import (
    BASE_DIR,
    LAUNCHER_PORT,
    POKECON_PORT,
    RemoteHandler,
    RemoteServer,
    is_listening,
    load_token,
)

SHORTCUT_COUNT = 10
# PC側で登録しなくてもスマホに表示するコマンド。GUIで使わない0番に割り当てる (設定ファイルには保存されない)。
BUILTIN_SHORTCUT = 0
BUILTIN_MODULE_SUFFIX = "(original/SwitchToPokeCon)"
MAIN_THREAD_TIMEOUT_SECONDS = 5
MAX_BODY_BYTES = 1024

logger = getLogger(__name__)


class RemoteError(Exception):
    """スマホ側にそのまま表示するエラー。"""


class LogBuffer:
    """画面のOutputに出力された文字列の末尾を保持する。"""

    def __init__(self, max_chunks=400):
        self._chunks = deque(maxlen=max_chunks)
        self._lock = threading.Lock()

    def write(self, text):
        with self._lock:
            self._chunks.append(str(text))

    def tail(self, lines=40):
        with self._lock:
            text = "".join(self._chunks)
        return "\n".join(text.splitlines()[-lines:])


log_buffer = LogBuffer()


class RemoteControl:
    def __init__(self, app, port=POKECON_PORT):
        self.app = app
        self.port = port
        self.token = load_token(app.profile)
        self.server = None
        self._tasks = queue.Queue()
        self._window = None

    def start(self):
        try:
            self.server = RemoteServer(("0.0.0.0", self.port), self._make_handler())
        except OSError as error:
            print(f"スマホ操作を開始できません (ポート{self.port}): {error}")
            logger.warning(f"Remote control is unavailable: {error}")
            return
        self.port = self.server.server_address[1]
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self._run_tasks()
        print("スマホ操作を開始しました。接続先は「メニュー > コマンド > スマホから操作」で表示します。")

    def stop(self):
        if self.server is not None:
            self.server.shutdown()
            self.server.server_close()
            self.server = None

    # ---- 接続先 ----

    def urls(self):
        """接続先の候補。既定の経路で使われるアドレスを先頭にする。"""
        addresses = []
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            try:
                sock.connect(("192.0.2.1", 9))  # UDPなので実際の通信は発生しない
                addresses.append(sock.getsockname()[0])
            except OSError:
                pass
        try:
            addresses += socket.gethostbyname_ex(socket.gethostname())[2]
        except OSError:
            pass
        # ランチャー (defaultプロファイル用) が待機中なら、PokeConの起動前から使えるそちらのページを案内する。
        use_launcher = self.app.profile == "default" and is_listening(LAUNCHER_PORT)
        port = LAUNCHER_PORT if use_launcher else self.port
        # トークンは#以降に置き、リクエストのURLに含まれないようにする。
        return [f"http://{address}:{port}/#{self.token}" for address in dict.fromkeys(addresses)]

    def show_window(self):
        if self._window is not None and self._window.winfo_exists():
            self._window.lift()
            return

        window = tk.Toplevel(self.app.root)
        window.title("スマホから操作")
        window.resizable(False, False)
        self._window = window

        urls = self.urls()
        if self.server is None or not urls:
            tk.Label(window, text="スマホ操作は開始されていません。Outputの表示を確認してください。").pack(padx=20, pady=20)
            return

        code = cv2.QRCodeEncoder_create().encode(urls[0])
        code = cv2.copyMakeBorder(code, 4, 4, 4, 4, cv2.BORDER_CONSTANT, value=255)
        code = cv2.resize(code, None, fx=7, fy=7, interpolation=cv2.INTER_NEAREST)
        image = tk.PhotoImage(master=window, data=cv2.imencode(".png", code)[1].tobytes())
        label = tk.Label(window, image=image)
        label.image = image
        label.pack(padx=20, pady=(20, 8))
        tk.Label(
            window,
            text="スマホのカメラで読み取ってください。\nこのQRコードとURLを知っている人は操作できます。",
        ).pack(padx=20)
        text = tk.Text(window, height=len(urls), width=62, relief="flat")
        text.insert("1.0", "\n".join(urls))
        text.configure(state="disabled")
        text.pack(padx=20, pady=(8, 20))

    # ---- メインスレッド側の処理 (tkinterはここからだけ操作する) ----

    def _run_tasks(self):
        while True:
            try:
                future, func, args = self._tasks.get_nowait()
            except queue.Empty:
                break
            if not future.set_running_or_notify_cancel():
                continue
            try:
                future.set_result(func(*args))
            except Exception as error:
                future.set_exception(error)
        self.app.root.after(100, self._run_tasks)

    def call(self, func, *args):
        """HTTPスレッドから、処理をメインスレッドに依頼して結果を待つ。"""
        future = Future()
        self._tasks.put((future, func, args))
        try:
            return future.result(timeout=MAIN_THREAD_TIMEOUT_SECONDS)
        except (FutureTimeoutError, CancelledError):
            # 応答を諦めた操作が、後から実行されないようにする。
            future.cancel()
            raise RemoteError("PokeConが応答しません。PCの画面を確認してください。") from None

    def _state(self):
        app = self.app
        if app.start_button["text"] != "Stop":
            return "idle"
        command = app.cur_command
        thread = getattr(command, "thread", None)
        if thread is not None and not thread.is_alive():
            return "error"
        if str(app.start_button["state"]) == "disabled":
            return "stopping"
        return "running"

    def status(self):
        app = self.app
        state = self._state()
        shortcuts = [
            {"num": num, "name": app.shortcut_command_name[num]}
            for num in range(1, SHORTCUT_COUNT + 1)
            if app.shortcut_command_class[num] != "None"
        ]
        builtin = self._assign_builtin()
        if builtin is not None and all(shortcut["name"] != builtin for shortcut in shortcuts):
            shortcuts.insert(0, {"num": BUILTIN_SHORTCUT, "name": builtin})
        return {
            "state": state,
            "command": app.cur_command.NAME if state != "idle" else "",
            "serial": app.ser.isOpened(),
            "shortcuts": shortcuts,
        }

    def _assign_builtin(self):
        app = self.app
        name = next((name for name in app.py_cb_all if name.endswith(BUILTIN_MODULE_SUFFIX)), None)
        app.shortcut_command_class[BUILTIN_SHORTCUT] = "None" if name is None else "Python"
        app.shortcut_command_name[BUILTIN_SHORTCUT] = name or ""
        return name

    def start_shortcut(self, num):
        if num == BUILTIN_SHORTCUT:
            self._assign_builtin()
        if self._state() != "idle":
            raise RemoteError("別のコマンドが実行中です。先に停止してください。")
        if not self.app.ser.isOpened():
            raise RemoteError("シリアルポートが接続されていません。")
        print("スマホから開始を受け付けました。")
        self.app.startShortcutPlay(num=num)
        if self._state() == "idle":
            raise RemoteError("コマンドを開始できませんでした。ログを確認してください。")

    def stop_command(self):
        if self._state() in ("idle", "stopping"):
            return
        print("スマホから停止を受け付けました。")
        try:
            self.app.stopPlay()
        except StopThread:
            # エラーで既に終了したコマンドを停止すると、後始末の後に送出される。
            pass

    # ---- HTTP ----

    def _make_handler(self):
        remote = self

        class Handler(RemoteHandler):
            token = remote.token
            page_path = os.path.join(BASE_DIR, "assets", "remote.html")

            def do_GET(self):
                if self.path == "/":
                    self.send_page()
                elif not self.authorized():
                    return
                elif self.path == "/api/status":
                    self._send_result(lambda: {**remote.call(remote.status), "log": log_buffer.tail()})
                elif self.path == "/api/frame":
                    self._send_frame()
                else:
                    self.send_json(404, {"error": "ページが見つかりません。"})

            def do_POST(self):
                if not self.authorized():
                    return
                if self.path == "/api/start":
                    self._send_result(lambda: remote.call(remote.start_shortcut, self._read_shortcut_num()))
                elif self.path == "/api/stop":
                    self._send_result(lambda: remote.call(remote.stop_command))
                else:
                    self.send_json(404, {"error": "ページが見つかりません。"})

            def _read_shortcut_num(self):
                try:
                    length = int(self.headers.get("Content-Length", ""))
                    if not 0 < length <= MAX_BODY_BYTES:
                        raise ValueError
                    num = json.loads(self.rfile.read(length))["num"]
                except (ValueError, KeyError, TypeError):
                    raise RemoteError("リクエストが不正です。") from None
                if type(num) is not int or not BUILTIN_SHORTCUT <= num <= SHORTCUT_COUNT:
                    raise RemoteError("ショートカット番号が不正です。")
                return num

            def _send_result(self, func):
                try:
                    result = func()
                except RemoteError as error:
                    self.send_json(409, {"error": str(error)})
                except Exception as error:
                    logger.exception("Remote control request failed")
                    self.send_json(500, {"error": f"エラーが発生しました: {error}"})
                else:
                    self.send_json(200, result or {})

            def _send_frame(self):
                frame = getattr(remote.app.camera, "image_bgr", None)
                if frame is None:
                    self.send_json(503, {"error": "映像がありません。"})
                    return
                frame = cv2.resize(frame, (640, 360), interpolation=cv2.INTER_AREA)
                _, data = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 75])
                self.send_body(200, "image/jpeg", data.tobytes())

        return Handler
