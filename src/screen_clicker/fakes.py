"""テスト用の偽物の画面とマウス。本物の画面・マウスには一切触れない。"""

from __future__ import annotations

from typing import Callable, List, Optional, Tuple

import numpy as np

from .backends import StopRequested
from .template import Template


class FakeScreen:
    """numpy の画像を画面に見立てる。

    pixels: BGR の画像（スクリーンショットの画素の大きさ）
    scale: 画素 ÷ マウスの座標。Retina を真似るなら 2.0
    """

    def __init__(self, pixels: np.ndarray, scale: float = 1.0):
        self.pixels = pixels
        self.scale = scale
        self.captures = 0

    @classmethod
    def noise(cls, width: int, height: int, scale: float = 1.0, seed: int = 0) -> "FakeScreen":
        """ざらざらの背景の画面を作る（無地だとどこでも一致してしまうため）。"""
        rng = np.random.default_rng(seed)
        pixels = rng.integers(0, 256, size=(height, width, 3), dtype=np.uint8)
        return cls(pixels, scale)

    def paste(self, template: Template, left: int, top: int) -> None:
        """画面の (left, top)（画素）にテンプレートを貼る。"""
        self.pixels[top : top + template.height, left : left + template.width] = template.pixels

    def capture(self) -> np.ndarray:
        self.captures += 1
        return self.pixels.copy()

    def size(self) -> Tuple[int, int]:
        height, width = self.pixels.shape[:2]
        return (int(round(width / self.scale)), int(round(height / self.scale)))


class FakeMouse:
    """呼ばれた操作を記録するだけのマウス。

    on_click: クリックされたときに呼ぶ関数（画面を書き換える、止めるなど）
    stop_after: この回数クリックしたあと、次の check_stop で StopRequested を投げる
    """

    def __init__(
        self,
        on_click: Optional[Callable[[float, float], None]] = None,
        stop_after: Optional[int] = None,
    ):
        self.on_click = on_click
        self.stop_after = stop_after
        self.events: List[Tuple[str, float, float]] = []

    @property
    def clicks(self) -> List[Tuple[float, float]]:
        return [(x, y) for kind, x, y in self.events if kind == "click"]

    @property
    def moves(self) -> List[Tuple[float, float]]:
        return [(x, y) for kind, x, y in self.events if kind == "move"]

    def click(self, x: float, y: float) -> None:
        self.events.append(("click", x, y))
        if self.on_click is not None:
            self.on_click(x, y)

    def move_to(self, x: float, y: float) -> None:
        self.events.append(("move", x, y))

    def check_stop(self) -> None:
        if self.stop_after is not None and len(self.clicks) >= self.stop_after:
            raise StopRequested("偽物のマウスで止めました")


def random_template(width: int, height: int, name: str = "fake.png", seed: int = 1) -> Template:
    """ざらざらの模様のテンプレートを作る。"""
    rng = np.random.default_rng(seed)
    pixels = rng.integers(0, 256, size=(height, width, 3), dtype=np.uint8)
    return Template(name=name, pixels=pixels)
