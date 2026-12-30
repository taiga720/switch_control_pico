#!/usr/bin/env python3
# -*- coding: utf-8 -*-

from Commands.Keys import Button, Direction
from Commands.PythonCommandBase import ImageProcPythonCommand
import time
import os
import cv2

class ResetCommand(ImageProcPythonCommand):
    NAME = 'リセットコマンド'

    def __init__(self, cam):
        super().__init__(cam)
    
    def do(self):
        # ABXY同時押しでソフトリセット
        self.hold(Button.A)
        self.hold(Button.B)
        self.hold(Button.X)
        self.hold(Button.Y)
        self.holdEnd(Button.A)
        self.holdEnd(Button.B)
        self.holdEnd(Button.X)
        self.holdEnd(Button.Y)