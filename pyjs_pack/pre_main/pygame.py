"""pre-main = "pygame": pygame-ce games (SDL in the pyjs runtime).

A game must not loop forever in the browser: the page would freeze. Either
the browser calls its frame function,

    pyjs.set_main_loop_callback(frame)      # frame(dt); False ends the game

or the game is a coroutine whose loop awaits once per frame (as for pygbag):

    async def main():
        while True:
            ...
            pygame.display.flip()
            await asyncio.sleep(0)

Here: `frame` may also be an `async def` (awaited once per browser frame),
and an error in a frame ends the game and is shown by the page. The game
sets its resolution (pygame.display.set_mode), page.canvas = "fit" scales it.
"""

import asyncio
import inspect
import sys
import time
import traceback

import pyjs

_next_frame = pyjs.js.Function("return new Promise((resolve) => requestAnimationFrame(resolve))")
_set_main_loop_callback, _cancel_main_loop = pyjs.set_main_loop_callback, pyjs.cancel_main_loop
_async_loop = None  # the task of _drive


def _failed():
    text = traceback.format_exc()
    print(text, file=sys.stderr)
    pyjs.js.globalThis.pyjsPack.error(text)


async def _drive(function):
    """an async frame function, awaited once per browser frame"""
    last = time.perf_counter()
    while True:
        now = time.perf_counter()
        try:
            if await function(now - last) is False:
                return
        except Exception:
            return _failed()
        last = now
        await _next_frame()


def set_main_loop_callback(function, fps=0):
    global _async_loop
    if _async_loop is not None:
        cancel_main_loop()
    if inspect.iscoroutinefunction(function):
        _async_loop = asyncio.ensure_future(_drive(function))
        return

    def frame(dt):
        try:
            if function(dt) is False:
                _cancel_main_loop()
        except Exception:
            _cancel_main_loop()
            _failed()

    _set_main_loop_callback(frame, fps)


def cancel_main_loop():
    global _async_loop
    if _async_loop is not None:
        _async_loop.cancel()
        _async_loop = None
    else:
        _cancel_main_loop()


pyjs.set_main_loop_callback, pyjs.cancel_main_loop = set_main_loop_callback, cancel_main_loop
