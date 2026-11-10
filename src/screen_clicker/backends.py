"""画面とマウスの差し替え口。

Clicker は画面（Screen）とマウス（Mouse）を、次のメソッドを持つものとして扱う。
テストでは screen_clicker.fakes の偽物を渡す。

Screen:
    capture() -> np.ndarray   画面全体のスクリーンショット（BGR、画素の大きさ）
    size() -> (幅, 高さ)       マウスの座標での画面の大きさ

Mouse:
    click(x, y)               マウスの座標でクリックする
    move_to(x, y)             マウスの座標へ動かす
    check_stop()              止める合図（画面の角）が出ていれば StopRequested を投げる
"""

from __future__ import annotations

from typing import Tuple

import cv2
import numpy as np

try:  # Python 3.8 以降
    from typing import Protocol
except ImportError:  # pragma: no cover
    Protocol = object  # type: ignore


class StopRequested(Exception):
    """マウスを画面の角へ動かして、止める合図が出たときに投げる。"""


class Screen(Protocol):
    def capture(self) -> np.ndarray: ...

    def size(self) -> Tuple[int, int]: ...


class Mouse(Protocol):
    def click(self, x: float, y: float) -> None: ...

    def move_to(self, x: float, y: float) -> None: ...

    def check_stop(self) -> None: ...


def _pyautogui():
    # 使うときに初めて読み込む（テストや import だけで画面に触れないように）
    import pyautogui

    # マウスを画面の角へ動かすと止まる仕組み。必ず有効にしておく
    pyautogui.FAILSAFE = True
    return pyautogui


class PyAutoGUIScreen:
    """pyautogui で本物の画面を撮る。一時ファイルは書かず、メモリ上で BGR に直す。"""

    def capture(self) -> np.ndarray:
        image = _pyautogui().screenshot()
        rgb = np.asarray(image.convert("RGB"))
        return cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)

    def size(self) -> Tuple[int, int]:
        width, height = _pyautogui().size()
        return (int(width), int(height))


class PyAutoGUIMouse:
    """pyautogui で本物のマウスを動かす。FAILSAFE を StopRequested に置き換える。"""

    def click(self, x: float, y: float) -> None:
        self._call("click", x, y)

    def move_to(self, x: float, y: float) -> None:
        self._call("moveTo", x, y)

    def check_stop(self) -> None:
        self._call("failSafeCheck")

    def _call(self, name: str, *args) -> None:
        pyautogui = _pyautogui()
        try:
            getattr(pyautogui, name)(*args)
        except pyautogui.FailSafeException as e:
            raise StopRequested("マウスが画面の角に動かされたため、止めました") from e
