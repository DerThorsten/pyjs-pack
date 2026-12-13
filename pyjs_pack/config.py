"""The options of a project: `[tool.pyjs-pack]` of its pyproject.toml.

    [tool.pyjs-pack]
    appdir = "app"                    # required: the directory with the app
    main = "main.py"                  # the file of appdir that is started
    outdir = "deployment"             # where the page is written
    wasm-type = "wasm32"              # or "wasm64"
    dependencies = ["numpy"]          # conda specs (python and pyjs are always there)
    channels = [...]                  # conda channels in order of priority (urls or local directories)
    repack = "all"                    # "all": every package filtered, in the page
                                      # "minimal": only python + pyjs, the others loaded from their channel
    exclude = ["tests/"]              # what of appdir is left out (gitignore syntax)
    package-exclude = ["docs/"]       # what the repacked conda packages leave out, besides the defaults
    pre-main = "kivy"                 # python run before main: a built-in name or a file
    env = { NAME = "value" }          # environment variables of python

    [[tool.pyjs-pack.python-packages]]    # a local package directory, into site-packages
    path = "../mylib/mylib"
    exclude = ["tests/"]

    [[tool.pyjs-pack.dirs]]               # any local directory, at `mount` in the browser
    path = "data"
    mount = "/data"
    exclude = ["*.psd"]

    [tool.pyjs-pack.page]
    title = "My app"                  # default: project.name
    canvas = "resize"                 # resize | fit | fixed
    fullscreen = false                # a fullscreen button
    splash = "logo.png"               # the loading screen's image and the page's icon
    background = "#000"
    accent = "#33b5e5"                # the loading bar
    css = "web/custom.css"            # a stylesheet for the default page, loaded last
    js = "web/custom.js"              # a module loaded before the app starts
    dir = "web"                       # a page of your own: a directory with index.html

    [tool.pyjs-pack.test]
    expect = ["hello"]                # lines the app prints, checked by `pyjs-pack test`
    timeout = 120                     # seconds until the app must run

Paths are relative to the project directory. Unknown keys are an error.
"""

import copy
import tomllib
from pathlib import Path

FORGE = "https://repo.prefix.dev/emscripten-forge/6x"
CONDA_FORGE = "https://conda.anaconda.org/conda-forge"

PRE_MAIN = Path(__file__).resolve().parent / "pre_main"

DEFAULTS = {
    "appdir": None,
    "main": "main.py",
    "outdir": "deployment",
    "wasm-type": "wasm32",
    "dependencies": [],
    "channels": [FORGE, CONDA_FORGE],
    "repack": "all",
    "exclude": [],
    "package-exclude": [],
    "pre-main": None,
    "env": {},
    "python-packages": [],
    "dirs": [],
    "page": {
        "title": None,
        "canvas": "resize",
        "fullscreen": False,
        "splash": None,
        "background": "#000",
        "accent": "#33b5e5",
        "css": None,
        "js": None,
        "dir": None,
    },
    "test": {"expect": [], "timeout": 120},
}
ENTRIES = {  # the keys of a list entry: required ones are None
    "python-packages": {"path": None, "exclude": []},
    "dirs": {"path": None, "mount": None, "exclude": []},
}
CHOICES = {"wasm-type": ["wasm32", "wasm64"], "repack": ["all", "minimal"], "canvas": ["resize", "fit", "fixed"]}


def built_in_pre_mains():
    return sorted(path.stem for path in PRE_MAIN.glob("*.py"))


def _check_keys(given, known, where):
    unknown = sorted(set(given) - set(known))
    if unknown:
        raise SystemExit(f"{where}: unknown option {', '.join(unknown)} (known: {', '.join(known)})")


def load(project=".", **overrides):
    """The options of the project directory `project`, as a dict with the
    keys of DEFAULTS; `overrides` (outdir, wasm_type, channels: put first)
    come from the command line. Paths are absolute."""
    project = Path(project).resolve()
    file = project / "pyproject.toml"
    if not file.is_file():
        raise SystemExit(f"no pyproject.toml in {project}")
    data = tomllib.loads(file.read_text(encoding="utf-8"))
    given = data.get("tool", {}).get("pyjs-pack")
    if given is None:
        raise SystemExit(f"{file} has no [tool.pyjs-pack]")
    where = f"{file} [tool.pyjs-pack]"

    _check_keys(given, DEFAULTS, where)
    config = copy.deepcopy(DEFAULTS)
    for key, value in given.items():
        if isinstance(DEFAULTS[key], dict) and key != "env":
            _check_keys(value, DEFAULTS[key], f"{where} {key}")
            config[key].update(value)
        else:
            config[key] = value
    for key, known in ENTRIES.items():
        entries = []
        for entry in config[key]:
            _check_keys(entry, known, f"{where} {key}")
            entry = {**known, **entry}
            missing = [name for name, value in entry.items() if value is None]
            if missing:
                raise SystemExit(f"{where} {key}: an entry needs {', '.join(missing)}")
            entries.append({**entry, "path": _directory(project / entry["path"], f"{key} path")})
        config[key] = entries

    if overrides.get("outdir"):
        config["outdir"] = overrides["outdir"]
    if overrides.get("wasm_type"):
        config["wasm-type"] = overrides["wasm_type"]
    config["channels"] = [*overrides.get("channels", []), *config["channels"]]

    page = config["page"]
    for key, value in [("wasm-type", config["wasm-type"]), ("repack", config["repack"]), ("canvas", page["canvas"])]:
        if value not in CHOICES[key]:
            raise SystemExit(f"{where}: {key} is {value!r}, not one of {', '.join(CHOICES[key])}")
    if page["dir"]:
        # a page of its own: the options of the default page mean nothing there
        unused = sorted(set(given.get("page", {})) - {"dir", "canvas"})
        if unused:
            raise SystemExit(f"{where} page: {', '.join(unused)} cannot be used with dir (they are for the default page)")

    if not config["appdir"]:
        raise SystemExit(f"{where}: appdir is required")
    config["project"] = project
    config["appdir"] = _directory(project / config["appdir"], "appdir")
    if not (config["appdir"] / config["main"]).is_file():
        raise SystemExit(f"no {config['main']} in {config['appdir']}")
    config["outdir"] = (project / config["outdir"]).resolve()
    # (a channel that is a directory here is a local one)
    config["channels"] = [(project / c).resolve().as_uri() if (project / c).is_dir() else c for c in config["channels"]]
    config["pre-main"] = _pre_main(project, config["pre-main"])
    for key in ("splash", "css", "js"):
        if page[key]:
            page[key] = _file(project / page[key], f"page {key}")
    if page["dir"]:
        page["dir"] = _directory(project / page["dir"], "page dir")
        if not (page["dir"] / "index.html").is_file():
            raise SystemExit(f"no index.html in {page['dir']}")
    page["title"] = page["title"] or data.get("project", {}).get("name") or config["appdir"].name
    return config


def _pre_main(project, value):
    """The file of the pre-main option: a built-in one by its name."""
    if not value:
        return None
    built_in = PRE_MAIN / f"{value}.py"
    if built_in.is_file():
        return built_in
    return _file(project / value, f"pre-main (a file, or one of {', '.join(built_in_pre_mains())})")


def _directory(path, what):
    if not path.is_dir():
        raise SystemExit(f"{what}: no directory {path}")
    return path.resolve()


def _file(path, what):
    if not path.is_file():
        raise SystemExit(f"{what}: no file {path}")
    return path.resolve()
