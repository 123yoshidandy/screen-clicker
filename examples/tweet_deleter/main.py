from pathlib import Path

from screen_clicker import Clicker, StopRequested

IMAGE_DIR = Path(__file__).parent

# ブラウザの止めるボタン。マウスをこの上に戻して待つ
STOP_BUTTON = "stop.png"

# 削除の手順。並べた順に探し、最初に見つかったものをクリックする
DELETE_STEPS = [
    "delete1.png",
    "delete2.png",
    "delete3.png",
    "dot.png",
]

THRESHOLD = 0.90
WAIT_SECONDS = 0.3


def main(clicker=None):
    clicker = clicker or Clicker(threshold=THRESHOLD, image_dir=IMAGE_DIR)

    stop = clicker.find(STOP_BUTTON)
    if stop is None:
        print("停止ボタンが見つかりません。プログラムを終了します。")
        return

    try:
        while True:
            if clicker.click_first(DELETE_STEPS):
                clicker.move_to(stop)
                clicker.wait(WAIT_SECONDS)
    except StopRequested:
        print("マウスが画面の角に動かされたため、終了します。")


if __name__ == "__main__":
    main()
