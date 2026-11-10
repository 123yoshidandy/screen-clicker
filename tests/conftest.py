import sys

import pytest


@pytest.fixture(autouse=True)
def no_real_pyautogui(monkeypatch):
    """テストの中で本物の pyautogui を読み込ませない（画面・マウスに触れないため）。"""
    if "pyautogui" not in sys.modules:
        monkeypatch.setitem(sys.modules, "pyautogui", None)
    yield
