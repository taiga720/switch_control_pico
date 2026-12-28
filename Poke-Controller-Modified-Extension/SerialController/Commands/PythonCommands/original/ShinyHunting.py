#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import os
import time
from statistics import median

import cv2
import numpy as np

from Commands.Keys import Button
from Commands.PythonCommandBase import ImageProcPythonCommand


class ShinyHunting(ImageProcPythonCommand):
    NAME = "ファイアレッド ルギア色違い厳選"

    NORMAL_MATCH_THRESHOLD = 0.98
    LUGIA_MATCH_THRESHOLD = 0.90
    CONTINUE_MENU_THRESHOLD = 0.60
    TITLE_SCREEN_THRESHOLD = 0.58
    LUGIA_WAIT_SECONDS = 30

    def __init__(self, cam):
        super().__init__(cam)
        self.count = 0
        self.screenshot_dir = "Template/original/ShinyHunting/capture"
        os.makedirs(self.screenshot_dir, exist_ok=True)

        template_path = self.get_filespec("original/ShinyHunting/rugia.png", mode="t")
        self.lugia_template = cv2.imread(template_path, cv2.IMREAD_COLOR)
        if self.lugia_template is None:
            raise FileNotFoundError(f"ルギアの判定画像を読み込めません: {template_path}")

        continue_path = self.get_filespec("original/ShinyHunting/continue.png", mode="t")
        self.continue_template = cv2.imread(continue_path, cv2.IMREAD_COLOR)
        if self.continue_template is None:
            raise FileNotFoundError(f"続きからメニューの判定画像を読み込めません: {continue_path}")

        title_path = self.get_filespec("original/ShinyHunting/title.png", mode="t")
        self.title_template = cv2.imread(title_path, cv2.IMREAD_COLOR)
        if self.title_template is None:
            raise FileNotFoundError(f"起動画面の判定画像を読み込めません: {title_path}")

    def do(self):
        while True:
            self.count += 1
            print(f"{self.count}回目: 現在の画面を判定してルギア戦まで進めます。")
            match_score = self.advance_until_lugia()
            if match_score is None:
                self.capture_screen(f"unrecognized_{self.count}")
                print("制限時間内にルギア戦を確認できませんでした。誤操作防止のため停止します。")
                return

            if not self.process_lugia(match_score):
                return

    def process_lugia(self, match_score):
        if match_score < self.NORMAL_MATCH_THRESHOLD:
            self.capture_screen(f"candidate_{self.count}")
            print(
                f"色違い候補を検出しました (一致度: {match_score:.3f})。"
                "リセットせず停止します。画面を確認してください。"
            )
            return False

        self.capture_screen(f"normal_{self.count}")
        print(f"通常色を確認しました (一致度: {match_score:.3f})。ソフトリセットします。")
        return self.reset_to_continue()

    def wait_for_lugia(self, timeout=None):
        wait_seconds = self.LUGIA_WAIT_SECONDS if timeout is None else timeout
        deadline = time.monotonic() + wait_seconds
        while time.monotonic() < deadline:
            frame = self.camera.readFrame()
            if frame is None or frame.size == 0:
                raise RuntimeError("キャプチャーボードから映像を取得できません。")

            score = self.match_score(frame, self.lugia_template)
            if score >= self.LUGIA_MATCH_THRESHOLD:
                scores = [score]
                for _ in range(2):
                    self.wait(0.5)
                    frame = self.camera.readFrame()
                    if frame is None or frame.size == 0:
                        raise RuntimeError("キャプチャーボードから映像を取得できません。")
                    scores.append(self.match_score(frame, self.lugia_template))

                stable_score = median(scores)
                if stable_score >= self.LUGIA_MATCH_THRESHOLD:
                    return stable_score

            self.wait(0.5)

        return None

    def advance_until_lugia(self, timeout=120.0):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            frame = self.camera.readFrame()
            if frame is None or frame.size == 0:
                raise RuntimeError("キャプチャーボードから映像を取得できません。")

            if self.match_score(frame, self.lugia_template) >= self.LUGIA_MATCH_THRESHOLD:
                score = self.wait_for_lugia(timeout=2.0)
                if score is not None:
                    return score

            if self.match_score(frame, self.continue_template) >= self.CONTINUE_MENU_THRESHOLD:
                print("「つづきから」メニューを検出しました。セーブデータを読み込みます。")
                if not self.select_continue():
                    return None
            elif self.is_start_screen(frame):
                print("タイトル画面を検出しました。STARTを押します。")
                self.press(Button.PLUS, duration=0.2, wait=2.0)
            elif self.match_score(frame, self.title_template) >= self.TITLE_SCREEN_THRESHOLD:
                self.wait(0.5)
            else:
                self.press(Button.A, duration=0.08, wait=0.12)

        return None

    @staticmethod
    def is_start_screen(frame):
        banner = frame[: max(1, int(frame.shape[0] * 0.1)), :]
        hsv = cv2.cvtColor(banner, cv2.COLOR_BGR2HSV)
        orange = cv2.inRange(hsv, (5, 100, 100), (25, 255, 255))
        qualifying_rows = 0
        for row in orange:
            x_positions = np.flatnonzero(row)
            if x_positions.size == 0:
                continue
            span = (int(x_positions[-1]) - int(x_positions[0]) + 1) / frame.shape[1]
            density = len(x_positions) / frame.shape[1]
            if span >= 0.65 and density >= 0.50:
                qualifying_rows += 1
        return 6 <= qualifying_rows <= 24

    def reset_to_continue(self):
        reset_buttons = [
            Button.A,
            Button.B,
            Button.L,
            Button.R,
            Button.PLUS,
            Button.MINUS,
        ]
        print("リセット用ボタンを同時押しします。")
        self.press(reset_buttons, duration=1.5, wait=1.0)

        if not self.wait_for_start_screen(timeout=30.0):
            self.capture_screen(f"reset_not_confirmed_{self.count}")
            print(
                "タイトルのSTART画面に戻ったことを確認できませんでした。"
                "A連打や続行はせず停止します。ボタン割り当てを確認してください。"
            )
            return False

        print("タイトルのSTART画面への復帰を確認しました。")
        return self.select_continue()

    def wait_for_start_screen(self, timeout):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            frame = self.camera.readFrame()
            if frame is None or frame.size == 0:
                raise RuntimeError("キャプチャーボードから映像を取得できません。")
            if self.is_start_screen(frame):
                self.press(Button.PLUS, duration=0.2, wait=2.0)
                return True
            self.press(Button.A, duration=0.08, wait=0.12)
        return False

    def select_continue(self):
        for attempt in range(3):
            print(f"セーブデータの読み込みを試します ({attempt + 1}/3)。")
            self.press(Button.A, duration=0.25, wait=0.2)
            if not self.wait_for_continue_menu(timeout=5.0):
                print("続きからの読み込みを確認しました。")
                return True

        self.capture_screen(f"continue_menu_stuck_{self.count}")
        print("A入力後も続きからメニューが残っています。入力を確認して停止します。")
        return False

    def wait_for_continue_menu(self, timeout):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            frame = self.camera.readFrame()
            if frame is None or frame.size == 0:
                raise RuntimeError("キャプチャーボードから映像を取得できません。")
            if self.match_score(frame, self.continue_template) >= self.CONTINUE_MENU_THRESHOLD:
                return True
            self.wait(0.5)
        return False

    @staticmethod
    def match_score(frame, template):
        if frame.shape[0] < template.shape[0] or frame.shape[1] < template.shape[1]:
            scale = min(
                frame.shape[0] / template.shape[0],
                frame.shape[1] / template.shape[1],
            )
            template = cv2.resize(
                template,
                (int(template.shape[1] * scale), int(template.shape[0] * scale)),
                interpolation=cv2.INTER_AREA,
            )
        result = cv2.matchTemplate(frame, template, cv2.TM_CCOEFF_NORMED)
        return cv2.minMaxLoc(result)[1]

    def capture_screen(self, label):
        frame = self.camera.readFrame()
        if frame is None or frame.size == 0:
            raise RuntimeError("画面キャプチャーに失敗しました。")

        filename = os.path.join(self.screenshot_dir, f"{label}.png")
        if not cv2.imwrite(filename, frame):
            raise OSError(f"スクリーンショットを保存できません: {filename}")
        print(f"スクリーンショットを保存しました: {filename}")
