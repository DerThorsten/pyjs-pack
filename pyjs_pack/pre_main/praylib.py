"""pre-main = "praylib": praylib programs (raylib for Python).

The program registers its frame function (praylib.set_main_loop_callback)
and returns. With page.canvas = "resize" the window follows the page; with
"fit" the program's own resolution is scaled. praylib.js (next to this file)
is the page's side: fullscreen, errors, the pointer lock.
"""


def on_resize(width, height):
    import praylib

    size = praylib.get_screen_width(), praylib.get_screen_height()
    if praylib.is_window_ready() and size != (width, height):
        praylib.set_window_size(width, height)
