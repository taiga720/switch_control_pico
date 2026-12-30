#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""PokeConが映像の入力に使うOBSの仮想カメラを、必要に応じて開始する。"""
from __future__ import annotations

import base64
import ctypes
import hashlib
import json
import os
import struct
import subprocess
import time
import uuid
from ctypes import wintypes

OBS_PATH = os.path.join(
    os.environ.get("ProgramFiles", r"C:\Program Files"), "obs-studio", "bin", "64bit", "obs64.exe"
)
OBS_WEBSOCKET_URL = "ws://127.0.0.1:4455"
OBS_WEBSOCKET_TIMEOUT_SECONDS = 3
START_TIMEOUT_SECONDS = 60
# 既に起動しているOBSは、起動直後で仮想カメラの準備中の場合だけ待てばよい。
RUNNING_TIMEOUT_SECONDS = 10

# OBSが仮想カメラの映像を渡す共有メモリ。先頭は write_idx, read_idx, state (各uint32)。
SHARED_MEMORY_NAME = "OBSVirtualCamVideo"
STATE_READY = 2
FILE_MAP_READ = 0x0004
OBS_CLOSE_TIMEOUT_SECONDS = 15
WM_CLOSE = 0x0010
GW_OWNER = 4

_obs_process = None


class ObsCameraError(Exception):
    pass


class ObsCameraAuthenticationRequired(ObsCameraError):
    pass


def _receive_obs_message(connection):
    message = json.loads(connection.recv())
    if not isinstance(message, dict) or not isinstance(message.get("d"), dict):
        raise ObsCameraError("OBS WebSocketから不正な応答を受信しました。")
    return message


def _obs_authentication(password, authentication):
    secret = base64.b64encode(hashlib.sha256((password + authentication["salt"]).encode()).digest()).decode()
    return base64.b64encode(
        hashlib.sha256((secret + authentication["challenge"]).encode()).digest()
    ).decode()


def toggle_virtual_camera(password=None):
    try:
        import websocket
    except ImportError as error:
        raise ObsCameraError("OBS仮想カメラ操作にはwebsocket-clientが必要です。") from error

    connection = None
    try:
        connection = websocket.create_connection(OBS_WEBSOCKET_URL, timeout=OBS_WEBSOCKET_TIMEOUT_SECONDS)
        hello = _receive_obs_message(connection)
        if hello.get("op") != 0 or not isinstance(hello["d"].get("rpcVersion"), int):
            raise ObsCameraError("OBS WebSocketのHello応答を確認できませんでした。")

        identify = {"rpcVersion": hello["d"]["rpcVersion"], "eventSubscriptions": 0}
        authentication = hello["d"].get("authentication")
        if authentication is not None:
            if password is None:
                raise ObsCameraAuthenticationRequired("OBS WebSocketの認証が必要です。")
            try:
                identify["authentication"] = _obs_authentication(password, authentication)
            except (KeyError, TypeError) as error:
                raise ObsCameraError("OBS WebSocketの認証情報が不正です。") from error

        connection.send(json.dumps({"op": 1, "d": identify}))
        while True:
            identified = _receive_obs_message(connection)
            if identified.get("op") == 2:
                break

        request_id = str(uuid.uuid4())
        connection.send(
            json.dumps(
                {
                    "op": 6,
                    "d": {
                        "requestType": "ToggleVirtualCam",
                        "requestId": request_id,
                    },
                }
            )
        )
        while True:
            response = _receive_obs_message(connection)
            if response.get("op") != 7 or response["d"].get("requestId") != request_id:
                continue

            request_status = response["d"].get("requestStatus")
            if not isinstance(request_status, dict):
                raise ObsCameraError("OBS WebSocketから仮想カメラ切替の結果を取得できませんでした。")
            if not request_status.get("result"):
                detail = request_status.get("comment", "OBSがリクエストを拒否しました。")
                raise ObsCameraError(f"OBS仮想カメラを切り替えられませんでした: {detail}")

            response_data = response["d"].get("responseData")
            if not isinstance(response_data, dict):
                raise ObsCameraError("OBS WebSocketから仮想カメラの状態を取得できませんでした。")
            active = response_data.get("outputActive")
            if not isinstance(active, bool):
                raise ObsCameraError("OBS WebSocketから仮想カメラの状態を取得できませんでした。")
            return active
    except ObsCameraError:
        raise
    except (websocket.WebSocketException, OSError, ValueError, TypeError) as error:
        raise ObsCameraError(
            "OBS WebSocketに接続できません。OBSの「ツール」→「WebSocketサーバー設定」で"
            "サーバーを有効にし、ポート4455を確認してください: "
            f"{OBS_WEBSOCKET_URL}: {error}"
        ) from error
    finally:
        if connection is not None:
            connection.close()


def is_obs_running():
    result = subprocess.run(
        ["tasklist", "/FI", "IMAGENAME eq obs64.exe", "/FO", "CSV", "/NH"],
        capture_output=True,
        check=True,
        creationflags=subprocess.CREATE_NO_WINDOW,
    )
    return b"obs64.exe" in result.stdout.lower()


def shared_memory_state():
    kernel32 = ctypes.WinDLL("kernel32")
    kernel32.OpenFileMappingW.restype = ctypes.c_void_p
    kernel32.MapViewOfFile.argtypes = [ctypes.c_void_p] + [ctypes.c_uint32] * 3 + [ctypes.c_size_t]
    kernel32.MapViewOfFile.restype = ctypes.c_void_p
    kernel32.UnmapViewOfFile.argtypes = [ctypes.c_void_p]
    kernel32.CloseHandle.argtypes = [ctypes.c_void_p]

    handle = kernel32.OpenFileMappingW(FILE_MAP_READ, False, SHARED_MEMORY_NAME)
    if not handle:
        return None
    try:
        view = kernel32.MapViewOfFile(handle, FILE_MAP_READ, 0, 0, 12)
        if not view:
            return None
        try:
            return struct.unpack("3I", ctypes.string_at(view, 12))[2]
        finally:
            kernel32.UnmapViewOfFile(view)
    finally:
        kernel32.CloseHandle(handle)


def is_virtual_camera_active():
    # OBSの終了後も、映像を読んでいたアプリが共有メモリを保持していることがある。
    return shared_memory_state() == STATE_READY and is_obs_running()


def ensure_virtual_camera():
    global _obs_process

    if is_virtual_camera_active():
        return

    already_running = is_obs_running()
    if not already_running:
        if not os.path.exists(OBS_PATH):
            raise ObsCameraError(f"OBSが見つかりません: {OBS_PATH}")
        print("OBSを起動し、仮想カメラを開始します。", flush=True)
        _obs_process = subprocess.Popen(
            [OBS_PATH, "--startvirtualcam", "--minimize-to-tray"],
            cwd=os.path.dirname(OBS_PATH),  # OBSは自身のフォルダーを基準にデータを探す
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

    timeout = RUNNING_TIMEOUT_SECONDS if already_running else START_TIMEOUT_SECONDS
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if is_virtual_camera_active():
            print("OBSの仮想カメラを確認しました。", flush=True)
            return
        time.sleep(0.5)

    if already_running:
        raise ObsCameraError("OBSは起動していますが、仮想カメラがオフです。OBSで「仮想カメラ開始」を押してください。")
    raise ObsCameraError("OBSの仮想カメラを開始できませんでした。OBSに確認画面が出ていないか、PCで確認してください。")


def stop_obs_if_started():
    global _obs_process

    process = _obs_process
    if process is None:
        return
    if process.poll() is not None:
        _obs_process = None
        return

    user32 = ctypes.WinDLL("user32", use_last_error=True)
    enum_windows_proc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    windows = []

    get_window_thread_process_id = user32.GetWindowThreadProcessId
    get_window_thread_process_id.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    get_window_thread_process_id.restype = wintypes.DWORD

    def collect_obs_windows(hwnd, _):
        process_id = wintypes.DWORD()
        get_window_thread_process_id(hwnd, ctypes.byref(process_id))
        if process_id.value == process.pid:
            windows.append(hwnd)
        return True

    user32.EnumWindows.argtypes = [enum_windows_proc, wintypes.LPARAM]
    user32.EnumWindows.restype = wintypes.BOOL
    user32.EnumWindows(enum_windows_proc(collect_obs_windows), 0)

    user32.GetWindow.argtypes = [wintypes.HWND, wintypes.UINT]
    user32.GetWindow.restype = wintypes.HWND
    main_windows = [hwnd for hwnd in windows if not user32.GetWindow(hwnd, GW_OWNER)]
    if not main_windows:
        if process.poll() is not None:
            _obs_process = None
            return
        raise ObsCameraError("PokeConが起動したOBSのウィンドウを特定できず、終了要求を送れませんでした。")

    user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    user32.PostMessageW.restype = wintypes.BOOL
    if not user32.PostMessageW(main_windows[0], WM_CLOSE, 0, 0):
        if process.poll() is not None:
            _obs_process = None
            return
        raise ObsCameraError(f"OBSに終了要求を送れませんでした: {ctypes.WinError(ctypes.get_last_error())}")

    try:
        process.wait(timeout=OBS_CLOSE_TIMEOUT_SECONDS)
    except subprocess.TimeoutExpired as error:
        raise ObsCameraError("OBSに終了要求を送りましたが、終了を確認できませんでした。") from error

    _obs_process = None
    print("PokeConが起動したOBSを終了しました。", flush=True)
