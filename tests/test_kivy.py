"""The page of examples/kivy: typing and a click reach Kivy (it prints
them), the window follows the page's size.

    python tests/test_kivy.py site/kivy
"""

import sys

from pyjs_pack.testing import run


def check(page):
    box = page.page.locator("#canvas").bounding_box()
    x, bottom = box["x"] + box["width"] / 2, box["y"] + box["height"]

    page.page.mouse.click(x, bottom - 100)  # the text input
    page.page.wait_for_timeout(500)         # takes the focus
    page.page.keyboard.type("abc")
    if not page.wait_for(lambda: page.printed("text: abc")):
        page.problems.append("input lost: no 'text: abc'")

    page.page.mouse.click(x, bottom - 45)   # the button
    if not page.wait_for(lambda: page.printed("clicks: 1")):
        page.problems.append("input lost: no 'clicks: 1'")

    page.page.set_viewport_size({"width": 1000, "height": 700})
    canvas_size = "[canvas.clientWidth, canvas.clientHeight]"
    if not page.wait_for(lambda: page.page.evaluate(canvas_size) == [1000, 700]):
        page.problems.append(f"canvas is {page.page.evaluate(canvas_size)}, not the page's 1000x700")


if __name__ == "__main__":
    sys.exit(1 if run(sys.argv[1], check=check) else 0)
