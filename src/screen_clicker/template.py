"""テンプレート画像の読み込みと、画面の中から探す処理。"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Optional, Tuple, Union

import cv2
import numpy as np


@dataclass(frozen=True)
class Template:
    """探す画像。pixels は BGR の配列（OpenCV の並び）。"""

    name: str
    pixels: np.ndarray

    @classmethod
    def load(cls, path: Union[str, Path]) -> "Template":
        path = Path(path)
        if not path.is_file():
            raise FileNotFoundError(f"テンプレート画像が見つかりません: {path.resolve()}")
        # cv2.imread は日本語を含むパスを読めないことがあるため、バイト列から読む
        data = np.fromfile(str(path), dtype=np.uint8)
        pixels = cv2.imdecode(data, cv2.IMREAD_COLOR)
        if pixels is None:
            raise ValueError(f"画像として読めません: {path.resolve()}")
        return cls(name=path.name, pixels=pixels)

    @property
    def width(self) -> int:
        return int(self.pixels.shape[1])

    @property
    def height(self) -> int:
        return int(self.pixels.shape[0])


@dataclass(frozen=True)
class Match:
    """見つかった場所。

    left・top・width・height はスクリーンショットの画素での位置。
    scale は「画素 ÷ マウスの座標」の比（Retina なら 2.0）。
    center や point() は、マウスの座標に直した値を返す。
    """

    name: str
    score: float
    left: int
    top: int
    width: int
    height: int
    scale: float = 1.0

    def point(self, rx: float = 0.5, ry: float = 0.5) -> Tuple[float, float]:
        """画像の中の割合の位置（左上が 0,0、右下が 1,1）を、マウスの座標で返す。"""
        x = self.left + self.width * rx
        y = self.top + self.height * ry
        return (x / self.scale, y / self.scale)

    @property
    def center(self) -> Tuple[float, float]:
        return self.point(0.5, 0.5)


def locate(
    haystack: np.ndarray,
    template: Template,
    threshold: float,
    offset: Tuple[int, int] = (0, 0),
    scale: float = 1.0,
) -> Optional[Match]:
    """haystack の中で一番よく合う場所を探し、一致度が threshold 以上なら返す。

    offset は haystack を切り出したときの左上の位置（画素）。結果の位置に足す。
    """
    th, tw = template.pixels.shape[:2]
    hh, hw = haystack.shape[:2]
    if th > hh or tw > hw:
        return None
    result = cv2.matchTemplate(haystack, template.pixels, cv2.TM_CCOEFF_NORMED)
    _, max_val, _, max_loc = cv2.minMaxLoc(result)
    if not np.isfinite(max_val) or max_val < threshold:
        return None
    return Match(
        name=template.name,
        score=float(max_val),
        left=int(max_loc[0]) + offset[0],
        top=int(max_loc[1]) + offset[1],
        width=tw,
        height=th,
        scale=scale,
    )
