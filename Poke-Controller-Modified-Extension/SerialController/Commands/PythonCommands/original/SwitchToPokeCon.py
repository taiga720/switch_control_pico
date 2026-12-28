#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import os
from datetime import datetime

import cv2
import numpy as np

from Commands.Keys import Button, Hat
from Commands.PythonCommandBase import ImageProcPythonCommand


class SwitchToPokeCon(ImageProcPythonCommand):
    NAME = "プロコン→PokeCon 切り替え"

    # HOME画面下段で、コントローラーのアイコンが右端から何番目か (右端のスリープが1番目)
    CONTROLLER_ICON_FROM_RIGHT = 4
    HOME_PRESS_LIMIT = 3
    CAPTURE_DIR = "Captures/SwitchToPokeCon"

    # HOME画面で背景だけが映る領域 (x1, y1, x2, y2) 1280x720基準
    BACKGROUND_AREAS = ((500, 20, 800, 60), (5, 500, 25, 630), (1255, 500, 1275, 630))
    # 本体テーマの背景の明るさ (ベーシックブラック、ベーシックホワイト)
    BACKGROUND_LEVELS = ((30, 65), (220, 248))

    def do(self):
        if not self.go_home():
            self.stop_with_capture("HOME画面を確認できませんでした。")
            return

        print("「持ちかた/順番を変える」を開きます。")
        # 接続直後の最初の入力は無視されることがあるため、影響のないボタンを先に送る。
        self.press(Button.L, wait=0.5)
        self.press(Hat.BTM, duration=1.0, wait=0.5)
        # 長押しで右端に寄せてから、コントローラーのアイコンまで戻る。
        self.press(Hat.RIGHT, duration=2.5, wait=0.5)
        self.pressRep(Hat.LEFT, self.CONTROLLER_ICON_FROM_RIGHT - 1, interval=0.3, wait=0.5)
        self.press(Button.A, wait=2.0)
        self.press(Button.A, wait=2.5)

        print("L+Rを送信して、PokeConを登録します。")
        self.press([Button.L, Button.R], duration=0.5, wait=2.0)
        self.capture("registered")
        self.press(Button.A, wait=2.5)
        self.press(Button.B, wait=2.0)

        if not self.is_system_screen():
            self.stop_with_capture("操作後にHOME画面へ戻ったことを確認できませんでした。")
            return
        print("切り替え操作を送信し、HOME画面で終了しました。PokeConが1番目か画面で確認してください。")

    def go_home(self):
        """HOMEボタンはHOME画面で押すとゲームに戻るため、映像を確認しながら押す。"""
        for _ in range(self.HOME_PRESS_LIMIT):
            if self.is_system_screen():
                return True
            self.press(Button.HOME, duration=0.2, wait=2.5)
        return self.is_system_screen()

    def is_system_screen(self):
        """HOME画面など、本体メニューの背景が映っているか。暗転の途中を除くため2回確認する。"""
        if not self.has_system_background(self.camera.readFrame()):
            return False
        self.wait(0.4)
        return self.has_system_background(self.camera.readFrame())

    @classmethod
    def has_system_background(cls, frame):
        if frame is None:
            return False
        if frame.shape[:2] != (720, 1280):
            frame = cv2.resize(frame, (1280, 720), interpolation=cv2.INTER_AREA)
        pixels = np.concatenate(
            [frame[y1:y2, x1:x2].reshape(-1, 3) for x1, y1, x2, y2 in cls.BACKGROUND_AREAS]
        ).astype(np.float32)
        mean = pixels.mean(axis=0)
        if pixels.std(axis=0).max() > 5 or mean.max() - mean.min() > 10:
            return False
        return any(low <= mean.mean() <= high for low, high in cls.BACKGROUND_LEVELS)

    def capture(self, label):
        frame = self.camera.readFrame()
        if frame is None:
            return None
        os.makedirs(self.CAPTURE_DIR, exist_ok=True)
        path = os.path.join(self.CAPTURE_DIR, f"{label}_{datetime.now():%Y%m%d-%H%M%S}.png")
        return path if cv2.imwrite(path, frame) else None

    def stop_with_capture(self, reason):
        path = self.capture("stopped")
        print(f"{reason}誤操作防止のため停止します。")
        print(f"画面を保存しました: {path}" if path else "映像を取得できないため、画面は保存していません。")
