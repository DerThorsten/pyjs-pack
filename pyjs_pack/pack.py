"""Pack a Python app into a static web page that runs it in the browser.

    pyjs-pack build my_project        # reads my_project/pyproject.toml
    pyjs-pack serve my_project        # http://localhost:8000

Python in the browser is pyjs (CPython compiled to WebAssembly). Everything
the page loads is a conda package of emscripten-forge: python, pyjs and the
project's dependencies. Which ones is solved here, like for any conda
environment (py-rattler), and pinned in the page: the browser loads exactly
these, no solver runs there.

What is written (see config.py for the options):

  index.html, page.js   the default page: loading screen, errors
  pyjs_loader.js        starts pyjs and the app (also for a page of your own)
  config.json           what the loader loads and starts
  pyjs/                 the pyjs runtime + its JavaScript, and the conda
                        packages, repacked without what a page does not need
  *.tar.zst             the app directory (/app in the browser) and the other
                        local directories
"""

import asyncio
import hashlib
import html
import json
import os
import shutil
import tarfile
import urllib.request
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import url2pathname

import pathspec
import rattler
import rattler.package_streaming

from .config import FORGE

PYTHON = "3.14"
# pyjs: the python module, the runtime and the JavaScript of its npm package
PYJS = ["pyjs >=7", "pyjs-runtime >=7", "pyjs-npm >=7"]
SITE_PACKAGES = f"lib/python{PYTHON}/site-packages"

WEB = Path(__file__).resolve().parent / "web"
DEFAULT_CACHE = Path.home() / ".cache" / "pyjs-pack"

# what local directories always leave out, and what repacked conda packages
# do (gitignore syntax; the options add to these, `!pattern` takes back)
LOCAL_EXCLUDE = [".*", "__pycache__/", "*.pyc"]
PACKAGE_EXCLUDE = [
    "/info/", "/include/", "*.a", "*.h",        # conda metadata, C headers, static libs
    "__pycache__/", "*.pyc",                    # bytecode, the browser writes its own
    "*.pyx", "*.pxd", "*.pxi",                  # Cython sources
    "test/", "tests/",                          # tests
    "idlelib/", "ensurepip/", "tkinter/", "turtledemo/",  # no use in a page
    "/python-scripts/",                         # entry points of noarch packages
]


# --- conda packages ---------------------------------------------------------

def solve(specs, channels, arch):
    """The packages for `specs` with all their dependencies, by name: a solve
    for the browser platform, the channels in order of priority."""
    # (pure python packages of conda-forge depend on __unix)
    unix = rattler.GenericVirtualPackage(rattler.PackageName("__unix"), rattler.Version("0"),
                                         rattler.BuildString("0"))
    try:
        records = asyncio.run(rattler.solve(channels, specs, platforms=[f"emscripten-{arch}", "noarch"],
                                            virtual_packages=[unix]))
    except Exception as error:
        raise SystemExit(f"no solution for {specs}:\n{error}") from None
    return {record.name.normalized: record for record in records}


def download(url, cache):
    """The file at `url`, downloaded once into `cache` (a local file as is)."""
    if url.startswith("file:"):
        return Path(url2pathname(urlparse(url).path))
    path = cache / url.rsplit("/", 1)[-1]
    if not path.exists():
        print(f"downloading {url}")
        cache.mkdir(parents=True, exist_ok=True)
        # (the channel's storage refuses urllib's default user agent)
        request = urllib.request.Request(url, headers={"User-Agent": "pyjs-pack"})
        with urllib.request.urlopen(request) as response:
            path.write_bytes(response.read())
    return path


def extract(record, cache):
    """The conda package `record`, extracted into `cache`: its directory."""
    path = download(record.url, cache)
    stem = record.file_name.removesuffix(".conda").removesuffix(".tar.bz2")
    if record.url.startswith("file:"):
        # a local build: its name says nothing about its content
        stem += "-" + content_hash(path.read_bytes())
    target = cache / f"{stem}.extracted"
    if not target.exists():
        rattler.package_streaming.extract(path, target)
    return target


def content_hash(data):
    return hashlib.sha256(data).hexdigest()[:16]


# --- archives ---------------------------------------------------------------

def files(root, exclude):
    """The files below `root` (links as they are) whose path does not match
    `exclude` (gitignore syntax): sorted (path, path relative to root)."""
    spec = pathspec.GitIgnoreSpec.from_lines(exclude)
    found = []
    for directory, dirnames, filenames in os.walk(root):
        links = [name for name in dirnames if (Path(directory) / name).is_symlink()]
        for name in [*filenames, *links]:
            path = Path(directory) / name
            relative = path.relative_to(root).as_posix()
            if not spec.match_file(relative):
                found.append((path, relative))
    return sorted(found)


def write_archive(path, entries):
    """The zstd archive `path` of `entries` (file, name in the archive), with
    no owner and no time: the same content gives the same archive."""
    with tarfile.open(path, "w:zst", level=19) as tar:
        for source, name in entries:
            info = tar.gettarinfo(source, name)
            info.mtime, info.uid, info.gid, info.uname, info.gname = 0, 0, 0, "", ""
            if info.isreg():
                with open(source, "rb") as file:
                    tar.addfile(info, file)
            else:
                tar.addfile(info)


def repack(record, exclude, cache, target):
    """The conda package `record` as a zstd archive in `target`, without the
    paths matching `exclude`: its file name, or None if nothing is left.
    (A noarch python package has its modules in site-packages/: they go
    where python looks for them.)"""
    entries = []
    for path, name in files(extract(record, cache), exclude):
        if name.startswith("site-packages/"):
            name = f"lib/python{PYTHON}/{name}"
        entries.append((path, name))
    if not entries:
        return None
    name = record.file_name.removesuffix(".conda").removesuffix(".tar.bz2") + ".tar.zst"
    write_archive(target / name, entries)
    return name


def pack_directory(directory, exclude, out, prefix):
    """`directory` as a zstd archive in `out`, named by its content (browsers
    cache it by url): its file name."""
    path = out / f"{prefix}.tar.zst"
    write_archive(path, files(directory, LOCAL_EXCLUDE + exclude))
    name = f"{prefix}-{content_hash(path.read_bytes())}.tar.zst"
    path.rename(out / name)
    return name


# --- the page ---------------------------------------------------------------

def copy_pyjs(records, repacked, exclude, cache, out, arch):
    """pyjs into the page: its JavaScript, the runtime of `arch`, and the
    environment the runtime starts with (the packages `repacked`, filtered).
    The url of the JavaScript's entry module."""
    versions = {str(records[name].version) for name in ("pyjs", "pyjs-runtime", "pyjs-npm")}
    if len(versions) != 1:
        raise SystemExit(f"pyjs, pyjs-runtime and pyjs-npm differ in version: {sorted(versions)}")

    target = out / "pyjs"
    shutil.copytree(extract(records["pyjs-npm"], cache) / "lib_js/pyjs/npm/dist", target / "dist")

    assets = target / "assets" / arch
    assets.mkdir(parents=True)
    runtime = extract(records["pyjs-runtime"], cache) / "lib_js/pyjs"
    for name in ("pyjs_runtime_browser.mjs", "pyjs_runtime_browser.wasm"):
        if not (runtime / name).exists():
            raise SystemExit(f"{records['pyjs-runtime'].file_name} has no {name} (too old)")
        shutil.copyfile(runtime / name, assets / name)

    packages = []
    for name in repacked:
        record = records[name]
        filename = repack(record, exclude, cache, assets)
        if filename:
            packages.append({"name": name, "version": str(record.version), "build": str(record.build),
                             "filename": filename, "filename_stem": filename.removesuffix(".tar.zst")})
    meta = {"prefix": "/", "packages": packages, "mounts": []}
    (assets / "empack_env_meta.json").write_text(json.dumps(meta, indent=2))

    # (index.js: the wasm32 runtime, wasm64.js: the wasm64 one)
    return f"./pyjs/dist/{'index' if arch == 'wasm32' else 'wasm64'}.js"


def package_url(record, out, cache):
    """Where the page loads the package `record` from when it is not
    repacked: emscripten-forge's from there, any other (conda-forge, a local
    channel) copied into the page (in a directory named by its content: pyjs
    caches packages by url)."""
    if record.url.startswith(FORGE):
        return record.url
    data = download(record.url, cache).read_bytes()
    url = f"packages/{content_hash(data)}/{record.file_name}"
    (out / url).parent.mkdir(parents=True, exist_ok=True)
    (out / url).write_bytes(data)
    return url


def copy_hashed(file, out):
    """`file` copied into `out` under a name with its content: that name."""
    name = f"{file.stem}-{content_hash(file.read_bytes())}{file.suffix}"
    shutil.copyfile(file, out / name)
    return name


def write_page(out, page):
    """The page: the directory `page.dir`, or the default one, made from
    web/index.html (`__NAME__` is the option, `<!--name-->...<!--/name-->`
    is left out without it). pyjs_loader.js in any case."""
    if page["dir"]:
        shutil.copytree(page["dir"], out, ignore=shutil.ignore_patterns(".*"))
        shutil.copyfile(WEB / "pyjs_loader.js", out / "pyjs_loader.js")
        return
    shutil.copytree(WEB, out)
    index = (out / "index.html").read_text(encoding="utf-8")
    values = {
        "title": html.escape(page["title"]),
        "background": page["background"],
        "accent": page["accent"],
        "splash": page["splash"] and copy_hashed(page["splash"], out),
        "css": page["css"] and copy_hashed(page["css"], out),
        "fullscreen": page["fullscreen"],
    }
    for name, value in values.items():
        start, end = f"<!--{name}-->", f"<!--/{name}-->"
        while start in index:
            before, rest = index.split(start, 1)
            block, after = rest.split(end, 1)
            index = before + (block if value else "") + after
        if isinstance(value, str):
            index = index.replace(f"__{name.upper()}__", value)
    (out / "index.html").write_text(index, encoding="utf-8")


def build(config, cache=None):
    """Write the page of `config` (config.load) into its outdir (recreated)."""
    cache = Path(cache) if cache else DEFAULT_CACHE
    out, arch, page = config["outdir"], config["wasm-type"], config["page"]
    if out.exists():
        if any(out.iterdir()) and not (out / "config.json").exists():
            raise SystemExit(f"{out} is not empty and not a page written by pyjs-pack")
        shutil.rmtree(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    write_page(out, page)
    (out / "config.json").write_text("{}")  # (ours from here on, also if the build fails)

    specs = [f"python {PYTHON}.*", *PYJS, *config["dependencies"]]
    records = solve(specs, config["channels"], arch)
    not_loaded = {"pyjs-runtime", "pyjs-npm"}  # copied by copy_pyjs
    if config["repack"] == "all":
        repacked = sorted(set(records) - not_loaded)
    else:
        repacked = ["python", "pyjs"]
    pyjs_url = copy_pyjs(records, repacked, PACKAGE_EXCLUDE + config["package-exclude"], cache, out, arch)
    remote = [record for name, record in records.items() if name not in {*repacked, *not_loaded}]
    urls = sorted(package_url(record, out, cache) for record in remote)

    archives = [{"url": pack_directory(config["appdir"], config["exclude"], out, "app"), "path": "/app"}]
    for entry in config["python-packages"]:
        name = entry["path"].name
        archives.append({"url": pack_directory(entry["path"], entry["exclude"], out, name),
                         "path": f"/{SITE_PACKAGES}/{name}"})
    for entry in config["dirs"]:
        archives.append({"url": pack_directory(entry["path"], entry["exclude"], out, entry["path"].name),
                         "path": entry["mount"]})

    # modules the loader imports before the app starts: the one next to a
    # built-in pre-main, the project's own
    pre_main = config["pre-main"]
    scripts = [pre_main.with_suffix(".js")] if pre_main and pre_main.with_suffix(".js").is_file() else []
    if page["js"]:
        scripts.append(page["js"])

    config_json = {
        "pyjs": pyjs_url,
        "urls": urls,
        "archives": archives,
        "main": config["main"],
        "env": config["env"],
        "pre_main": pre_main.read_text(encoding="utf-8") if pre_main else "",
        "js": [f"./{copy_hashed(script, out)}" for script in scripts],
        "canvas": page["canvas"],
    }
    # about what a first visit downloads, for the loading bar (pyjs' own
    # JavaScript is small, but for a part that is only loaded when needed)
    dist = out / "pyjs" / "dist"
    size = sum(path.stat().st_size for path in out.rglob("*") if path.is_file() and dist not in path.parents)
    size += sum(record.size or 0 for record in remote if record.url.startswith(FORGE))
    config_json["size"] = size
    (out / "config.json").write_text(json.dumps(config_json, indent=2))
    print(f"page for {config['appdir'].name}/{config['main']} written to {out} "
          f"(a first visit downloads about {size / 1e6:.1f} MB)")
