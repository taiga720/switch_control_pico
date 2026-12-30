#!/usr/bin/env python3
# -*- coding: utf-8 -*-

from Commands.Keys import Button
from Commands.PythonCommandBase import PythonCommand


class SwitchWake(PythonCommand):
    NAME = "Switch スリープ解除 (HOME)"

    def do(self):
        print("HOMEボタンを送信します。スリープ解除できるかSwitch画面を確認してください。")
        self.press(Button.HOME, duration=0.2, wait=5.0)
        print("HOME送信を完了しました。解除されない場合はSwitch本体から起動してください。")
