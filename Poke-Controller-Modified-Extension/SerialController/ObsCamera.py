#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""PokeConが映像の入力に使うOBSの仮想カメラを、必要に応じて開始する。"""
from __future__ import annotations

import ctypes
import os
import struct
import subprocess
import time

OBS_PATH = os.path.join(
    os.environ.get("ProgramFiles", r"C:\Program Files"), "obs-studio", "bin", "64bit", "obs64.exe"
)
START_TIMEOUT_SECONDS = 60
# 既に起動しているOBSは、起動直後で仮想カメラの準備中の場合だけ待てばよい。
RUNNING_TIMEOUT_SECONDS = 10

# OBSが仮想カメラの映像を渡す共有メモリ。先頭は write_idx, read_idx, state (各uint32)。
SHARED_MEMORY_NAME = "OBSVirtualCamVideo"
STATE_READY = 2
FILE_MAP_READ = 0x0004


class ObsCameraError(Exception):
    pass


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
    if is_virtual_camera_active():
        return

    already_running = is_obs_running()
    if not already_running:
        if not os.path.exists(OBS_PATH):
            raise ObsCameraError(f"OBSが見つかりません: {OBS_PATH}")
        print("OBSを起動し、仮想カメラを開始します。", flush=True)
        subprocess.Popen(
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
