import sys
import types

import cv2
import numpy as np
import pytest

from screen_clicker import Clicker, Match, NotFound, StopRequested, Template
from screen_clicker.backends import PyAutoGUIMouse
from screen_clicker.fakes import FakeMouse, FakeScreen, random_template


def make(scale=1.0, width=400, height=300, **kwargs):
    screen = FakeScreen.noise(width, height, scale=scale)
    mouse = FakeMouse(**kwargs)
    times = {"now": 0.0}

    def sleep(seconds):
        times["now"] += seconds

    clicker = Clicker(screen=screen, mouse=mouse, sleep=sleep, clock=lambda: times["now"])
    return clicker, screen, mouse


# --- 探す ---


def test_find_returns_position_and_score():
    clicker, screen, _ = make()
    button = random_template(20, 10, name="button.png")
    screen.paste(button, 100, 50)

    match = clicker.find(button)

    assert match is not None
    assert (match.left, match.top, match.width, match.height) == (100, 50, 20, 10)
    assert match.name == "button.png"
    assert match.score == pytest.approx(1.0, abs=1e-4)
    assert match.center == (110.0, 55.0)


def test_find_returns_none_when_missing():
    clicker, _, _ = make()
    assert clicker.find(random_template(20, 10)) is None


def test_find_uses_first_match_in_order():
    clicker, screen, _ = make()
    first = random_template(16, 16, name="first.png", seed=11)
    second = random_template(16, 16, name="second.png", seed=12)
    missing = random_template(16, 16, name="missing.png", seed=13)
    screen.paste(second, 10, 10)
    screen.paste(first, 200, 200)

    assert clicker.find([missing, first, second]).name == "first.png"
    assert clicker.find_any([missing, second, first]).name == "second.png"


def test_threshold_rejects_weak_match():
    clicker, screen, _ = make()
    button = random_template(20, 20)
    noisy = button.pixels.astype(np.int16) + np.random.default_rng(5).integers(-60, 60, button.pixels.shape)
    screen.paste(Template("noisy", np.clip(noisy, 0, 255).astype(np.uint8)), 50, 50)

    weak = clicker.find(button, threshold=0.0)
    assert weak is not None and weak.score < 0.95
    assert clicker.find(button, threshold=0.99) is None


def test_region_limits_search_and_keeps_screen_coordinates():
    clicker, screen, _ = make()
    button = random_template(20, 10)
    screen.paste(button, 300, 200)

    assert clicker.find(button, region=(0, 0, 200, 150)) is None
    match = clicker.find(button, region=(250, 150, 150, 150))
    assert (match.left, match.top) == (300, 200)


def test_template_bigger_than_region_is_not_found():
    clicker, _, _ = make()
    assert clicker.find(random_template(50, 50), region=(0, 0, 10, 10)) is None


def test_one_frame_can_be_searched_many_times():
    clicker, screen, _ = make()
    a = random_template(10, 10, name="a.png", seed=21)
    b = random_template(10, 10, name="b.png", seed=22)
    screen.paste(a, 0, 0)
    screen.paste(b, 50, 50)

    frame = clicker.capture()
    assert clicker.find(a, frame=frame) and clicker.find(b, frame=frame)
    assert screen.captures == 1


# --- Retina の補正 ---


def test_retina_scale_divides_click_position():
    # 画素は 800x600、マウスの座標は 400x300（Retina の 2 倍）
    clicker, screen, mouse = make(scale=2.0, width=800, height=600)
    button = random_template(40, 20)
    screen.paste(button, 400, 300)

    match = clicker.find(button)
    assert match.scale == 2.0
    assert (match.left, match.top) == (400, 300)  # 位置は画素のまま
    clicker.click(match)
    assert mouse.clicks == [(210.0, 155.0)]  # (400 + 20) / 2, (300 + 10) / 2


def test_retina_region_is_given_in_mouse_coordinates():
    clicker, screen, _ = make(scale=2.0, width=800, height=600)
    button = random_template(40, 20)
    screen.paste(button, 600, 400)  # マウスの座標では (300, 200)

    assert clicker.find(button, region=(0, 0, 250, 300)) is None
    assert clicker.find(button, region=(280, 180, 100, 100)) is not None


def test_point_returns_relative_position():
    match = Match("m", 1.0, left=100, top=100, width=40, height=20, scale=2.0)
    assert match.point(0, 0) == (50.0, 50.0)
    assert match.point(1, 1) == (70.0, 60.0)


# --- マウス ---


def test_click_point_with_offset_and_move():
    clicker, _, mouse = make()
    assert clicker.click((10, 20), offset=(5, -5)) == (15.0, 15.0)
    clicker.move_to((30, 40))
    assert mouse.events == [("click", 15.0, 15.0), ("move", 30.0, 40.0)]


def test_click_first_clicks_the_found_one():
    clicker, screen, mouse = make()
    button = random_template(10, 10, name="b.png")
    screen.paste(button, 20, 30)

    assert clicker.click_first([random_template(10, 10, seed=99), button]).name == "b.png"
    assert mouse.clicks == [(25.0, 35.0)]
    assert clicker.click_first([random_template(10, 10, seed=98)]) is None
    assert len(mouse.clicks) == 1


# --- 待つ ---


def test_wait_for_retries_until_found():
    clicker, screen, _ = make()
    button = random_template(10, 10)
    original_capture = screen.capture

    def capture():
        if screen.captures == 3:
            screen.paste(button, 5, 5)
        return original_capture()

    screen.capture = capture
    match = clicker.wait_for(button, timeout=10, interval=1)
    assert (match.left, match.top) == (5, 5)
    assert screen.captures == 4


def test_wait_for_times_out():
    clicker, screen, _ = make()
    with pytest.raises(NotFound, match="fake.png"):
        clicker.wait_for(random_template(10, 10), timeout=2, interval=0.5)
    assert screen.captures == 5  # 0, 0.5, 1.0, 1.5, 2.0 秒


def test_wait_checks_stop_signal():
    clicker, _, _ = make(stop_after=0)
    with pytest.raises(StopRequested):
        clicker.wait(0.3)
    with pytest.raises(StopRequested):
        clicker.capture()


# --- テンプレートの読み込み ---


def test_template_loads_from_file_relative_to_image_dir(tmp_path):
    button = random_template(12, 8)
    cv2.imwrite(str(tmp_path / "ボタン.png"), button.pixels)
    clicker, screen, _ = make()
    clicker.image_dir = tmp_path
    screen.paste(button, 70, 80)

    match = clicker.find("ボタン.png")
    assert match.name == "ボタン.png" and (match.left, match.top) == (70, 80)
    assert clicker.template("ボタン.png") is clicker.template(tmp_path / "ボタン.png")


def test_missing_template_gives_clear_error(tmp_path):
    clicker, _, _ = make()
    clicker.image_dir = tmp_path
    with pytest.raises(FileNotFoundError, match="テンプレート画像が見つかりません: .*nothing.png"):
        clicker.find("nothing.png")


def test_broken_template_gives_clear_error(tmp_path):
    (tmp_path / "broken.png").write_bytes(b"not an image")
    with pytest.raises(ValueError, match="画像として読めません"):
        Template.load(tmp_path / "broken.png")


# --- 本物の操作口（偽の pyautogui で確かめる） ---


def fake_pyautogui(monkeypatch, at_corner):
    module = types.ModuleType("pyautogui")

    class FailSafeException(Exception):
        pass

    calls = []

    def guarded(name):
        def call(*args):
            calls.append((name, args))
            if module.FAILSAFE and at_corner:
                raise FailSafeException()

        return call

    module.FailSafeException = FailSafeException
    module.FAILSAFE = False
    module.click = guarded("click")
    module.moveTo = guarded("moveTo")
    module.failSafeCheck = guarded("failSafeCheck")
    monkeypatch.setitem(sys.modules, "pyautogui", module)
    return module, calls


def test_pyautogui_mouse_enables_failsafe_and_converts_exception(monkeypatch):
    module, calls = fake_pyautogui(monkeypatch, at_corner=True)
    with pytest.raises(StopRequested):
        PyAutoGUIMouse().click(1, 2)
    assert module.FAILSAFE is True
    assert calls == [("click", (1, 2))]


def test_pyautogui_mouse_passes_calls_through(monkeypatch):
    _, calls = fake_pyautogui(monkeypatch, at_corner=False)
    mouse = PyAutoGUIMouse()
    mouse.click(1, 2)
    mouse.move_to(3, 4)
    mouse.check_stop()
    assert calls == [("click", (1, 2)), ("moveTo", (3, 4)), ("failSafeCheck", ())]


def test_import_and_default_clicker_do_not_load_pyautogui():
    # conftest で pyautogui を読めなくしている。読み込もうとすれば ImportError になる
    Clicker()
