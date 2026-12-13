"""pyjs-pack: pack a Python app into a static web page that runs it in the
browser (pyjs, emscripten-forge).

    from pyjs_pack import build, load
    build(load("my_project"))
"""

__version__ = "0.2.0"

from .config import load
from .pack import build

__all__ = ["build", "load"]
