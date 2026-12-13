"""pre-main = "kivy": Kivy apps (Kivy 3, SDL3 + WebGL2 in the pyjs runtime).

The Kivy window fills the page's canvas and follows its size (page.canvas =
"resize", the default). App.run() does not block in the browser: the app
keeps running on pyjs' event loop after the main file returns.
"""


def before_main(width, height):
    import os

    os.environ.update(
        KIVY_NO_ARGS="1",            # sys.argv is the page's, not Kivy's
        KIVY_NO_FILELOG="1",
        KCFG_GRAPHICS_FILL_DOCUMENT="0",  # the canvas stays in the page
        KCFG_GRAPHICS_PAGE_ICON="0",      # the page keeps its icon
        KCFG_GRAPHICS_WIDTH=str(width),
        KCFG_GRAPHICS_HEIGHT=str(height),
    )


def on_resize(width, height):
    from kivy.base import EventLoop

    window = EventLoop.window
    if window is not None and tuple(window.system_size) != (width, height):
        window.system_size = width, height
