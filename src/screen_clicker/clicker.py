"""画面を撮って画像を探し、見つけた場所をクリックする。"""

from __future__ import annotations

import time
from pathlib import Path
from typing import Callable, Dict, Iterable, Optional, Sequence, Tuple, Union

import numpy as np

from .backends import Mouse, PyAutoGUIMouse, PyAutoGUIScreen, Screen
from .template import Match, Template, locate

TemplateLike = Union[str, Path, Template]
Point = Tuple[float, float]
# (左, 上, 幅, 高さ)。マウスの座標で指定する
Region = Tuple[float, float, float, float]


class NotFound(TimeoutError):
    """wait_for で、時間内に画像が見つからなかった。"""


class Frame:
    """1回分のスクリーンショット。同じ画面から複数の画像を探すときに使う。"""

    def __init__(self, pixels: np.ndarray, scale: float):
        self.pixels = pixels
        # 画素 ÷ マウスの座標（Retina なら 2.0）
        self.scale = scale


class Clicker:
    """画像認識でマウスを操作する。

    threshold: 一致度（TM_CCOEFF_NORMED、-1〜1）の下限。これ以上なら「見つかった」
    image_dir: テンプレート画像のパスを相対で書いたときの基準の場所
    screen / mouse: 差し替え口。省略すると pyautogui で本物を操作する
    """

    def __init__(
        self,
        threshold: float = 0.9,
        image_dir: Union[str, Path, None] = None,
        screen: Optional[Screen] = None,
        mouse: Optional[Mouse] = None,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
    ):
        self.threshold = threshold
        self.image_dir = Path(image_dir) if image_dir is not None else None
        self.screen = screen if screen is not None else PyAutoGUIScreen()
        self.mouse = mouse if mouse is not None else PyAutoGUIMouse()
        self._sleep = sleep
        self._clock = clock
        self._templates: Dict[Path, Template] = {}

    # --- テンプレート ---

    def template(self, source: TemplateLike) -> Template:
        """パスから画像を読み込む（一度読んだものは覚えておく）。"""
        if isinstance(source, Template):
            return source
        path = Path(source)
        if self.image_dir is not None and not path.is_absolute():
            path = self.image_dir / path
        if path not in self._templates:
            self._templates[path] = Template.load(path)
        return self._templates[path]

    # --- 画面 ---

    def capture(self) -> Frame:
        """画面を撮る。止める合図が出ていれば StopRequested を投げる。"""
        self.mouse.check_stop()
        pixels = self.screen.capture()
        width, _ = self.screen.size()
        return Frame(pixels, pixels.shape[1] / width)

    def find(
        self,
        templates: Union[TemplateLike, Sequence[TemplateLike]],
        region: Optional[Region] = None,
        threshold: Optional[float] = None,
        frame: Optional[Frame] = None,
    ) -> Optional[Match]:
        """画像を探す。複数渡すと、並べた順に探して最初に見つかったものを返す。

        見つからなければ None。frame を渡すと撮り直さずにその画面から探す。
        """
        if isinstance(templates, (str, Path, Template)):
            templates = [templates]
        frame = frame if frame is not None else self.capture()
        threshold = self.threshold if threshold is None else threshold
        haystack, offset = _crop(frame, region)
        for source in templates:
            match = locate(haystack, self.template(source), threshold, offset, frame.scale)
            if match is not None:
                return match
        return None

    def find_any(self, templates: Iterable[TemplateLike], **kwargs) -> Optional[Match]:
        """find に一覧を渡すのと同じ。優先順の一覧であることを読み手に伝えたいときに使う。"""
        return self.find(list(templates), **kwargs)

    def wait_for(
        self,
        templates: Union[TemplateLike, Sequence[TemplateLike]],
        timeout: float = 10.0,
        interval: float = 0.5,
        **kwargs,
    ) -> Match:
        """見つかるまで、interval 秒おきに撮り直して探す。timeout 秒で NotFound を投げる。"""
        deadline = self._clock() + timeout
        while True:
            match = self.find(templates, **kwargs)
            if match is not None:
                return match
            if self._clock() >= deadline:
                raise NotFound(f"{timeout} 秒待っても見つかりません: {_names(templates)}")
            self.wait(interval)

    # --- マウス ---

    def click(self, target: Union[Match, Point], offset: Point = (0, 0)) -> Point:
        """見つかった場所の中心（または指定の座標）をクリックする。

        offset はマウスの座標でのずらし量。クリックした座標を返す。
        """
        x, y = _to_point(target)
        point = (x + offset[0], y + offset[1])
        self.mouse.click(*point)
        return point

    def move_to(self, target: Union[Match, Point]) -> None:
        self.mouse.move_to(*_to_point(target))

    def click_first(self, templates: Iterable[TemplateLike], **kwargs) -> Optional[Match]:
        """一覧を順に探し、最初に見つかったものの中心をクリックする。見つからなければ None。"""
        match = self.find_any(templates, **kwargs)
        if match is not None:
            self.click(match)
        return match

    def wait(self, seconds: float) -> None:
        """待つ。待つ前に、止める合図が出ていないかを確かめる。"""
        self.mouse.check_stop()
        self._sleep(seconds)


def _crop(frame: Frame, region: Optional[Region]) -> Tuple[np.ndarray, Tuple[int, int]]:
    if region is None:
        return frame.pixels, (0, 0)
    left, top, width, height = (int(round(v * frame.scale)) for v in region)
    left, top = max(left, 0), max(top, 0)
    return frame.pixels[top : top + height, left : left + width], (left, top)


def _to_point(target: Union[Match, Point]) -> Point:
    if isinstance(target, Match):
        return target.center
    x, y = target
    return (float(x), float(y))


def _names(templates) -> str:
    if isinstance(templates, (str, Path, Template)):
        templates = [templates]
    return ", ".join(t.name if isinstance(t, Template) else Path(t).name for t in templates)
