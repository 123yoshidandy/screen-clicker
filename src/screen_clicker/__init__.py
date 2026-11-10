"""画面の画像認識で見つけた位置をマウスでクリックする、小さな自動操作ライブラリ。"""

from .backends import PyAutoGUIMouse, PyAutoGUIScreen, StopRequested
from .clicker import Clicker, Frame, NotFound
from .template import Match, Template

__all__ = [
    "Clicker",
    "Frame",
    "Match",
    "NotFound",
    "PyAutoGUIMouse",
    "PyAutoGUIScreen",
    "StopRequested",
    "Template",
]
