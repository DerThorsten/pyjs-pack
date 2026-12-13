# pyjs-pack

Pack a Python app into a static web page that runs it in the browser:
for GitHub Pages or any other static hosting.

    pip install pyjs-pack

    pyjs-pack build              # reads ./pyproject.toml, writes ./deployment
    pyjs-pack serve --open       # http://localhost:8000, opened in the browser

Python in the browser is [pyjs](https://github.com/emscripten-forge/pyjs):
CPython compiled to WebAssembly, with SDL3 and WebGL2 in its runtime and a
bridge to JavaScript (`pyjs.js`). Every package comes from
[emscripten-forge](https://emscripten-forge.org), the conda channel built for
the browser.

## The project

The options are in the `pyproject.toml` of the project. The smallest one:

```toml
[tool.pyjs-pack]
appdir = "app"          # the directory with main.py
```

The app directory goes into the page as a whole (data files, images, ...)
and is the working directory in the browser. Usually the same code runs on
the desktop.

- **Nothing blocks**: the browser needs its thread back. `main.py` returns,
  the app goes on in callbacks (event loop, animation frames).
- **Async apps**: a main file with a top level `async def main()` gets it
  scheduled on pyjs' event loop (which always runs in the browser), instead
  of its `asyncio.run(main())`. A loop in it awaits once per frame
  (`await asyncio.sleep(0)`).

## Options

```toml
[tool.pyjs-pack]
appdir = "app"                    # required
main = "main.py"                  # the file of appdir that is started
outdir = "deployment"             # where the page is written (recreated)
wasm-type = "wasm32"              # or "wasm64"
dependencies = ["numpy", "scipy >=1.15"]   # conda specs; python and pyjs are always there
channels = ["https://repo.prefix.dev/emscripten-forge/6x", "https://conda.anaconda.org/conda-forge"]
repack = "all"                    # or "minimal", see below
exclude = ["tests/", "*.md"]      # what of appdir is left out
package-exclude = ["docs/"]       # what the conda packages leave out, besides the defaults
pre-main = "kivy"                 # python run before main: kivy, pygame, praylib, or a file
env = { MY_SETTING = "1" }        # environment variables of python

[[tool.pyjs-pack.python-packages]]   # a local package directory, into site-packages
path = "../mylib/mylib"
exclude = ["tests/"]

[[tool.pyjs-pack.dirs]]              # any local directory, at `mount` in the browser
path = "data"
mount = "/data"
exclude = ["*.psd"]
```

Paths are relative to the project directory. Unknown options are an error.

- **dependencies** are solved together with Python and pyjs when the page is
  built, and pinned in it: the browser loads exactly these, no solver runs
  there. (`project.dependencies` is not used: those are PyPI names.)
- **channels** in order of priority. A local directory (e.g. a rattler-build
  output) works too.
- **exclude** patterns have the syntax of `.gitignore` (`tests/`, `*.md`,
  `/only/at/the/top`, `!but/not/this`). Hidden files, `__pycache__` and
  `*.pyc` are always left out of local directories.
- **repack**: with `"all"` every conda package is written into the page as a
  zstd archive without what a page does not need (tests, headers, bytecode,
  Cython sources, ...): Python is 1.8 MB instead of 8 MB, and the page
  depends on no other server. With `"minimal"` only Python and pyjs are
  repacked; the other packages are loaded from emscripten-forge as they are,
  so the browser caches them across pages (packages from elsewhere are
  copied into the page).

On the command line: `pyjs-pack build [PROJECT] [--outdir DIR] [--wasm-type
wasm64] [--channel CHANNEL] [--cache DIR]`. From Python:
`pyjs_pack.build(pyjs_pack.load("my_project"))`.

## pre-main: frameworks

What a GUI framework needs before the app starts is a Python file, run in
the browser before the main file. Three are built in:

| `pre-main`  | for                        | with                                      |
|-------------|----------------------------|-------------------------------------------|
| `"kivy"`    | Kivy apps                  | `dependencies = ["kivy"]`                 |
| `"pygame"`  | pygame-ce games            | `dependencies = ["pygame-ce"]`, `canvas = "fit"` |
| `"praylib"` | praylib (raylib) programs  | `dependencies = ["praylib"]`, `canvas = "fit"`   |

Anything else is a file of your own, `pre-main = "web/setup.py"`:

```python
import os


def before_main(width, height):     # just before the main file; the size of the canvas' room
    os.environ["MYGUI_SIZE"] = f"{width}x{height}"


def on_resize(width, height):       # the page was resized (page.canvas = "resize")
    import mygui
    mygui.window.resize(width, height)
```

Both functions are optional; the file is also just run (as the module
`pyjs_pack_pre_main`).

## The page

```toml
[tool.pyjs-pack.page]
title = "My game"            # default: project.name
canvas = "resize"            # see below
fullscreen = false           # a fullscreen button
splash = "logo.png"          # the loading screen's image and the page's icon
background = "#000"
accent = "#33b5e5"           # the loading bar
css = "web/custom.css"       # a stylesheet of your own, loaded last
js = "web/custom.js"         # a module of your own, loaded before the app starts
dir = "web"                  # or: a page of your own
```

**canvas**: with `"resize"` the app follows the page (`on_resize` of the
pre-main file is called); with `"fit"` the app sets its resolution and the
canvas is scaled to the page, its aspect kept; with `"fixed"` the canvas is
left alone.

The default page is a canvas filling the page, with a loading screen and
errors over it. `css` and `js` add to it, all other options still apply (a
rule of your stylesheet wins over `background` / `accent`).

**A page of your own** is a directory with an `index.html` and whatever it
needs, copied as it is. Then only `canvas` still applies: the other options
are for the default page, and an error together with `dir`. The page needs a
`<canvas id="canvas">` and starts the app itself:

```html
<script type="module">
  import { start } from "./pyjs_loader.js";

  window.addEventListener("pyjs-pack:progress", (e) => console.log(e.detail.fraction, e.detail.text));
  window.addEventListener("pyjs-pack:error", (e) => console.error(e.detail.text));
  const pyjs = await start();      // resolves when the app runs
</script>
```

| event                | detail                                                   |
|----------------------|----------------------------------------------------------|
| `pyjs-pack:progress` | `{item, phase, done, total, fraction, text}` (fraction: 0..1) |
| `pyjs-pack:ready`    | `{pyjs}`: the app runs                                   |
| `pyjs-pack:error`    | `{text}`: loading failed, or a Python error              |

The same events are there for the module of `js`. `globalThis.pyjsPack` has
`canvas`, `stage`, `error(text)` and `fullscreen.toggle()` / `.active()`.

What is written:

    deployment/
      index.html, page.js     the default page
      pyjs_loader.js          starts pyjs and the app
      config.json             what the loader loads and starts
      pyjs/dist/              pyjs' JavaScript (from pyjs-npm)
      pyjs/assets/wasm32/     the runtime (from pyjs-runtime) and the conda packages
      app-<hash>.tar.zst      the app directory, and one archive per local directory

Archives are named by their content, so a browser loads a new version, and
keeps the old one as long as nothing changed. A first visit downloads about
19 MB for plain Python (17 MB of it the pyjs runtime), before the server's
compression.

## Testing the page

    pip install "pyjs-pack[test]"
    playwright install chromium
    pyjs-pack test               # after pyjs-pack build

loads the page in headless chromium and fails when the app does not start,
on errors in the console, or when a line of `test.expect` is not printed:

```toml
[tool.pyjs-pack.test]
expect = ["hello from python"]
timeout = 120                # seconds until the app must run
```

For checks of your own (clicks, keys, ...) see `pyjs_pack/testing.py` and
`tests/test_kivy.py`.

## GitHub Pages

```yaml
name: pages
on:
  push:
    branches: [main]
  workflow_dispatch:
jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.14"
      - run: pip install pyjs-pack
      - run: pyjs-pack build
      - uses: actions/upload-pages-artifact@v3
        with:
          path: deployment
  deploy:
    needs: build
    runs-on: ubuntu-latest
    permissions:
      pages: write
      id-token: write
    environment:
      name: github-pages
    steps:
      - uses: actions/deploy-pages@v4
```

And *Settings → Pages → Source: GitHub Actions*.

## Examples and development

Each directory of `examples/` is a project of its own (`python`,
`custom-page`, `kivy`, `pygame`, `praylib`), with pixi tasks:

    cd examples/kivy
    pixi run run              # builds, serves and opens the browser
    pixi run serve            # builds, then http://localhost:8000

From the repository's root, into `site/<example>`:

    pixi run run kivy         # builds, serves and opens the browser
    pixi run build kivy
    pixi run serve kivy
    pixi run -e test test     # unit tests, then every example in headless chromium

pyjs-pack needs Python 3.14 (it writes zstd archives).
