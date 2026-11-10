"""実例 examples/tweet_deleter を、偽物の画面とマウスで流す。"""

import importlib.util
from pathlib import Path

import pytest

from screen_clicker import Clicker, Template
from screen_clicker.fakes import FakeMouse, FakeScreen

EXAMPLE = Path(__file__).resolve().parent.parent / "examples" / "tweet_deleter" / "main.py"


@pytest.fixture
def deleter():
    spec = importlib.util.spec_from_file_location("example_tweet_deleter", EXAMPLE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def image(deleter, name):
    return Template.load(deleter.IMAGE_DIR / name)


def run(deleter, screen, mouse):
    waits = []
    clicker = Clicker(
        threshold=deleter.THRESHOLD,
        image_dir=deleter.IMAGE_DIR,
        screen=screen,
        mouse=mouse,
        sleep=waits.append,
    )
    deleter.main(clicker)
    return waits


def test_images_are_next_to_the_script(deleter):
    for name in [deleter.STOP_BUTTON, *deleter.DELETE_STEPS]:
        assert (EXAMPLE.parent / name).is_file()


def test_stops_when_stop_button_is_missing(deleter, capsys):
    mouse = FakeMouse()
    run(deleter, FakeScreen.noise(600, 400), mouse)
    assert "停止ボタンが見つかりません" in capsys.readouterr().out
    assert mouse.events == []


@pytest.mark.parametrize("scale", [1.0, 2.0])
def test_clicks_in_priority_order_and_returns_to_stop_button(deleter, capsys, scale):
    screen = FakeScreen.noise(1200, 800, scale=scale)
    screen.paste(image(deleter, "stop.png"), 10, 10)
    places = {
        "dot.png": (100, 300),
        "delete3.png": (300, 300),
        "delete2.png": (500, 300),
        "delete1.png": (700, 300),
    }
    for name, (left, top) in places.items():
        screen.paste(image(deleter, name), left, top)
    background = FakeScreen.noise(1200, 800, seed=7).pixels

    def on_click(x, y):
        # クリックされた画像を消して、次の優先順の画像が見つかるようにする
        for name, (left, top) in places.items():
            t = image(deleter, name)
            if left <= x * scale < left + t.width and top <= y * scale < top + t.height:
                area = (slice(top, top + t.height), slice(left, left + t.width))
                screen.pixels[area] = background[area]

    mouse = FakeMouse(on_click=on_click, stop_after=4)
    waits = run(deleter, screen, mouse)

    def center(name, left, top):
        t = image(deleter, name)
        return ((left + t.width / 2) / scale, (top + t.height / 2) / scale)

    order = ["delete1.png", "delete2.png", "delete3.png", "dot.png"]
    assert mouse.clicks == [center(n, *places[n]) for n in order]
    assert mouse.moves == [center("stop.png", 10, 10)] * 4
    assert [kind for kind, _, _ in mouse.events] == ["click", "move"] * 4
    assert waits == [deleter.WAIT_SECONDS] * 3  # 4 回目の待ちの前に止まる
    assert "終了します" in capsys.readouterr().out
