#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import glob
import os
import time
from datetime import datetime

import cv2
import numpy as np

from Commands.Keys import Button
from Commands.PythonCommandBase import ImageProcPythonCommand


class ShinyHunting(ImageProcPythonCommand):
    NAME = "ファイアレッド ルギア色違い厳選"

    NORMAL_MATCH_THRESHOLD = 0.98
    # 色違いは通常色テンプレートとの一致度が約0.91まで下がるため、余裕を持たせる。
    LUGIA_MATCH_THRESHOLD = 0.80
    # ルギア領域に占めるお腹の色の割合 (通常色: 青 約4.6%、ピンク 0%)
    BELLY_COLOR_RATIO = 0.03
    BELLY_OTHER_COLOR_MAX_RATIO = 0.005
    CONTINUE_MENU_THRESHOLD = 0.60
    TITLE_SCREEN_THRESHOLD = 0.58
    LUGIA_CONFIRM_SECONDS = 6.0
    LUGIA_CONFIRM_FRAMES = 3
    # 通常色の画像がこの枚数たまったら、再確認してから削除する。
    CLEANUP_IMAGE_COUNT = 500
    # 再確認時に許容する、お腹の平均色のずれ (BGR各色 0-255)
    BELLY_MEAN_COLOR_TOLERANCE = 25

    def __init__(self, cam):
        super().__init__(cam)
        self.count = 0
        self.screenshot_dir = "Template/original/ShinyHunting/capture"
        os.makedirs(self.screenshot_dir, exist_ok=True)
        self.total_count_path = os.path.join(self.screenshot_dir, "total_count.txt")
        self.total_count = self.load_total_count()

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
            result = self.advance_until_lugia()
            if result is None:
                self.capture_screen("unrecognized")
                print("制限時間内にルギア戦を確認できませんでした。誤操作防止のため停止します。")
                return

            if not self.process_lugia(*result):
                return

    def load_total_count(self):
        if not os.path.exists(self.total_count_path):
            return 0
        with open(self.total_count_path, encoding="utf-8") as file:
            text = file.read().strip()
        try:
            return int(text)
        except ValueError as error:
            raise ValueError(f"累計回数を読み取れません: {self.total_count_path}") from error

    def add_total_count(self):
        self.total_count += 1
        temporary_path = f"{self.total_count_path}.tmp"
        with open(temporary_path, "w", encoding="utf-8") as file:
            file.write(f"{self.total_count}\n")
        os.replace(temporary_path, self.total_count_path)

    def process_lugia(self, verdict, match_score):
        self.add_total_count()
        print(f"累計遭遇回数: {self.total_count}回")

        if verdict != "normal":
            self.capture_screen("shiny" if verdict == "shiny" else "candidate")
            reason = "お腹がピンク色です" if verdict == "shiny" else "通常色と確認できません"
            print(
                f"色違い候補を検出しました ({reason}、一致度: {match_score:.3f})。"
                "リセットせず停止します。画面を確認してください。"
            )
            return False

        self.capture_screen("normal")
        print(f"通常色を確認しました (一致度: {match_score:.3f})。ソフトリセットします。")
        self.clean_up_normal_images()
        return self.reset_to_continue()

    def clean_up_normal_images(self):
        paths = glob.glob(os.path.join(self.screenshot_dir, "normal_*.png"))
        if len(paths) < self.CLEANUP_IMAGE_COUNT:
            return

        print(f"通常色の画像が{len(paths)}枚たまりました。再確認してから削除します。")
        deleted = 0
        suspicious = []
        for path in paths:
            self.checkIfAlive()
            if self.is_saved_image_normal(path):
                os.remove(path)
                deleted += 1
            else:
                # 削除対象 (normal_*) から外し、目視確認用に残す。
                kept_path = os.path.join(self.screenshot_dir, f"review_{os.path.basename(path)}")
                os.replace(path, kept_path)
                suspicious.append(kept_path)

        summary = f"再確認 {len(paths)}枚: 通常色として削除 {deleted}枚、要確認 {len(suspicious)}枚"
        print(summary)
        for path in suspicious:
            print(f"通常色と断定できない画像を残しました: {path}")
        log_path = os.path.join(self.screenshot_dir, "cleanup_log.txt")
        with open(log_path, "a", encoding="utf-8") as file:
            file.write(f"{datetime.now():%Y-%m-%d %H:%M:%S} {summary}\n")

    def is_saved_image_normal(self, path):
        image = cv2.imread(path, cv2.IMREAD_COLOR)
        if image is None:
            return False

        # ルギアは右上に固定表示されるため、そこだけを調べて時間を短縮する。
        image = image[: image.shape[0] // 2, image.shape[1] // 2 :]
        if self.classify_lugia(image)[0] != "normal":
            return False

        # 遭遇時の判定とは別に、お腹の位置の平均色を通常色と直接比べる。
        _, (x, y), (width, height) = self.find_template(image, self.lugia_template)
        template = cv2.resize(self.lugia_template, (width, height), interpolation=cv2.INTER_AREA)
        hsv = cv2.cvtColor(template, cv2.COLOR_BGR2HSV)
        belly = cv2.inRange(hsv, (95, 140, 150), (130, 255, 255))
        expected = np.array(cv2.mean(template, mask=belly)[:3])
        actual = np.array(cv2.mean(image[y : y + height, x : x + width], mask=belly)[:3])
        return bool(np.abs(actual - expected).max() <= self.BELLY_MEAN_COLOR_TOLERANCE)

    def classify_lugia(self, frame):
        """ルギアを normal / shiny / unclear に分類する。写っていなければ None。"""
        score, (x, y), (width, height) = self.find_template(frame, self.lugia_template)
        if score < self.LUGIA_MATCH_THRESHOLD:
            return None, score

        hsv = cv2.cvtColor(frame[y : y + height, x : x + width], cv2.COLOR_BGR2HSV)
        # 色違いは輪郭も青みがかるため、彩度と明度の高い青だけを数える。
        area = width * height
        blue = cv2.countNonZero(cv2.inRange(hsv, (95, 140, 150), (130, 255, 255))) / area
        pink = cv2.countNonZero(cv2.inRange(hsv, (160, 80, 100), (179, 255, 255))) / area

        if pink >= self.BELLY_COLOR_RATIO and blue <= self.BELLY_OTHER_COLOR_MAX_RATIO:
            return "shiny", score
        if (
            score >= self.NORMAL_MATCH_THRESHOLD
            and blue >= self.BELLY_COLOR_RATIO
            and pink <= self.BELLY_OTHER_COLOR_MAX_RATIO
        ):
            return "normal", score
        return "unclear", score

    def confirm_lugia(self):
        """ボタンを押さずに観察し、同じ判定が続いたら確定する。

        通常色と確定できないままなら、リセットを避けるため candidate を返す。
        """
        deadline = time.monotonic() + self.LUGIA_CONFIRM_SECONDS
        previous = None
        streak = 0
        best_score = 0.0
        while time.monotonic() < deadline:
            frame = self.camera.readFrame()
            if frame is None or frame.size == 0:
                raise RuntimeError("キャプチャーボードから映像を取得できません。")

            verdict, score = self.classify_lugia(frame)
            best_score = max(best_score, score)
            streak = streak + 1 if verdict == previous else 1
            previous = verdict
            if verdict != "unclear" and streak >= self.LUGIA_CONFIRM_FRAMES:
                return None if verdict is None else (verdict, score)

            self.wait(0.5)

        return "candidate", best_score

    def advance_until_lugia(self, timeout=120.0):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            frame = self.camera.readFrame()
            if frame is None or frame.size == 0:
                raise RuntimeError("キャプチャーボードから映像を取得できません。")

            if self.classify_lugia(frame)[0] is not None:
                result = self.confirm_lugia()
                if result is not None:
                    return result
                continue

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
            self.capture_screen("reset_not_confirmed")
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

        self.capture_screen("continue_menu_stuck")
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
    def find_template(frame, template):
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
        _, score, _, location = cv2.minMaxLoc(result)
        return score, location, (template.shape[1], template.shape[0])

    @classmethod
    def match_score(cls, frame, template):
        return cls.find_template(frame, template)[0]

    def capture_screen(self, label):
        frame = self.camera.readFrame()
        if frame is None or frame.size == 0:
            raise RuntimeError("画面キャプチャーに失敗しました。")

        timestamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
        filename = os.path.join(self.screenshot_dir, f"{label}_{timestamp}_{self.count}.png")
        if not cv2.imwrite(filename, frame):
            raise OSError(f"スクリーンショットを保存できません: {filename}")
        print(f"スクリーンショットを保存しました: {filename}")
