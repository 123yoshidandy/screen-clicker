# screen-clicker

画面を撮って、テンプレート画像（ボタンなどの切り抜き）を探し、見つけた場所をマウスでクリックする、小さな自動操作ライブラリです。
手順は Python のコードで書きます。中身は pyautogui（画面とマウス）と OpenCV の `matchTemplate`（画像の照合）です。

## 入れ方

```sh
python3 -m venv .venv
.venv/bin/pip install "screen-clicker @ git+https://github.com/123yoshidandy/screen-clicker.git"
```

手元で編集しながら使うときは、編集可能なインストールにします。

```sh
.venv/bin/pip install -e ../screen-clicker
```

## 使い方

```python
from screen_clicker import Clicker, NotFound, StopRequested

clicker = Clicker(threshold=0.9, image_dir="images")

try:
    # 1つ探す。見つからなければ None
    ok = clicker.find("ok.png")
    if ok:
        print(ok.score, ok.center)  # 一致度と、中心のマウスの座標
        clicker.click(ok)

    # 優先順の一覧から、最初に見つかったものをクリックする
    clicker.click_first(["delete.png", "menu.png"])

    # 見つかるまで待つ（10 秒で NotFound）
    dialog = clicker.wait_for("dialog.png", timeout=10, interval=0.5)
    clicker.click(dialog.point(0.9, 0.5))  # 画像の右端寄りをクリック
    clicker.click(dialog, offset=(0, 40))  # 中心から 40 下をクリック

    # 探す範囲を絞る（左, 上, 幅, 高さ。マウスの座標）
    clicker.find("icon.png", region=(0, 0, 400, 300))

    # 1回撮った画面から、いくつも探す
    frame = clicker.capture()
    a = clicker.find("a.png", frame=frame)
    b = clicker.find("b.png", frame=frame)

    clicker.move_to((100, 100))
    clicker.wait(0.3)
except NotFound as e:
    print(e)
except StopRequested:
    print("止めました")
```

| 名前 | すること |
| --- | --- |
| `Clicker(threshold, image_dir, screen, mouse)` | 操作の入り口。`screen`・`mouse` を省くと pyautogui で本物を操作する |
| `find(画像 or 一覧, region=, threshold=, frame=)` | 探す。一覧なら並べた順に探し、最初に見つかった `Match` を返す。なければ `None` |
| `find_any(一覧)` | 一覧を渡す `find` と同じ（優先順であることを読み手に示す） |
| `wait_for(画像 or 一覧, timeout=, interval=)` | 見つかるまで撮り直す。時間切れで `NotFound` |
| `click(Match or (x, y), offset=)` | 中心、または指定の座標をクリックする |
| `click_first(一覧)` | 最初に見つかったものの中心をクリックし、その `Match` を返す |
| `move_to(Match or (x, y))`・`wait(秒)` | マウスを動かす・待つ |
| `capture()` | 画面を撮って `Frame` を返す |
| `Match` | `name`・`score`（一致度）・`left`/`top`/`width`/`height`（画素）・`scale`・`center`・`point(rx, ry)` |

画像は `cv2.matchTemplate`（`TM_CCOEFF_NORMED`）で照合し、一致度が `threshold` 以上なら「見つかった」とします。
画像のファイルがないときは `FileNotFoundError: テンプレート画像が見つかりません: <絶対パス>` になります。
スクリーンショットは一時ファイルに書かず、メモリ上で扱います。

## 実例

- [examples/tweet_deleter](examples/tweet_deleter/)：ブラウザの Twitter（X）で、削除のボタンを優先順に探してクリックし続け、合間はマウスを止めるボタンの上で待つ。画像の一覧と優先順の手順だけで書いた、40 行ほどの例

## Retina などの拡大の補正

Mac の Retina では、スクリーンショットの画素がマウスの座標の 2 倍になります（例：画面は 1440x900 の座標、撮った画像は 2880x1800 の画素）。
そのまま画像の位置をクリックすると、右下へずれます。

screen-clicker は、撮るたびに「撮った画像の幅 ÷ `pyautogui.size()` の幅」を `scale` として求め、クリックの座標をこれで割ります。

- `Match` の `left`・`top`・`width`・`height` は画素のまま（デバッグで画像と見比べやすいように）
- `Match.center`・`Match.point()`・`click()`・`move_to()`・`region` は、マウスの座標

テンプレート画像は、同じ画面のスクリーンショットから切り抜いてください。Retina で撮った画面から切り抜いた画像は、Retina の画面でしか合いません。

## 止め方（FAILSAFE）

pyautogui の FAILSAFE を必ず有効にしています。**マウスを画面の四隅のどれかへ素早く動かすと止まります**。
止めると `StopRequested` を投げます。pyautogui はマウスを動かすときにしか角を確かめないため、screen-clicker は画面を撮る前と待つ前にも確かめます。

## Mac で動かすときの許可

「システム設定 → プライバシーとセキュリティ」で、スクリプトを動かすアプリ（ターミナル、iTerm、VS Code など）に次の 2 つを許可します。許可したあとは、そのアプリを再起動します。

- **画面収録**（画面とシステムオーディオの録音）：ないと、スクリーンショットが壁紙だけになり、何も見つからない
- **アクセシビリティ**：ないと、クリックやマウスの移動が効かない

## テスト

本物の画面・マウスには触れず、偽物（`screen_clicker.fakes` の `FakeScreen`・`FakeMouse`）で確かめます。

```sh
.venv/bin/pip install -e '.[test]'
.venv/bin/python -m pytest
```

自分の手順をテストするときも、偽物を渡せます。

```python
from screen_clicker import Clicker
from screen_clicker.fakes import FakeMouse, FakeScreen, random_template

screen = FakeScreen.noise(800, 600, scale=2.0)  # Retina を真似る
button = random_template(40, 20)
screen.paste(button, 400, 300)
mouse = FakeMouse()
Clicker(screen=screen, mouse=mouse).click_first([button])
assert mouse.clicks == [(210.0, 155.0)]
```

## 制限

- pyautogui の都合で、主ディスプレイだけを扱います
- 画像の大きさが変わる（ブラウザの拡大率を変えたなど）と見つかりません。テンプレートを撮り直してください
