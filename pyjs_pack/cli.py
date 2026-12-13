"""The command line: pyjs-pack build|serve|test [PROJECT]"""

import argparse
import functools
import http.server
import sys
import webbrowser
from pathlib import Path

from .config import load
from .pack import build


class NoCache(http.server.SimpleHTTPRequestHandler):
    """The browser keeps no file: the page at this address is another one
    after the next build (or the page of another project). (Asking again,
    "no-cache", is not enough: the files of a build can be older than the
    ones the browser has, and the answer is "not modified".)"""

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="pyjs-pack",
        description="Pack a Python app into a static web page that runs it in the browser (pyjs). "
        "The options are in [tool.pyjs-pack] of the project's pyproject.toml.",
    )
    commands = parser.add_subparsers(dest="command", required=True)

    def command(name, help):
        sub = commands.add_parser(name, help=help, description=help)
        sub.add_argument("project", type=Path, nargs="?", default=Path("."),
                         help="the project directory, with the pyproject.toml (default: .)")
        sub.add_argument("--outdir", type=Path, help="the page directory, instead of the project's outdir")
        return sub

    sub = command("build", "write the page (its directory is recreated)")
    sub.add_argument("--wasm-type", choices=["wasm32", "wasm64"], help="instead of the project's wasm-type")
    sub.add_argument("--channel", action="append", default=[], dest="channels", metavar="CHANNEL",
                     help="a conda channel used first, e.g. a rattler-build output directory; repeatable")
    sub.add_argument("--cache", type=Path, help="where downloads are kept (default: ~/.cache/pyjs-pack)")

    sub = command("serve", "serve the page on http://localhost:PORT")
    sub.add_argument("--port", type=int, default=8000)
    sub.add_argument("--open", action="store_true", help="open the page in the default browser")

    sub = command("test", "load the page in headless chromium: fail on errors or when the app does not start")
    sub.add_argument("--expect", action="append", default=[], metavar="LINE",
                     help="a line the app must print, besides the project's test.expect; repeatable")
    sub.add_argument("--screenshot", type=Path)

    args = parser.parse_args(argv)
    # (the outdir of the command line: relative to here, not to the project)
    outdir = args.outdir and str(args.outdir.resolve())

    if args.command == "build":
        channels = [str(Path(c).resolve()) if Path(c).is_dir() else c for c in args.channels]
        build(load(args.project, outdir=outdir, wasm_type=args.wasm_type, channels=channels), cache=args.cache)
        return

    config = load(args.project, outdir=outdir)
    if not (config["outdir"] / "config.json").is_file():
        raise SystemExit(f"no page in {config['outdir']}: run pyjs-pack build first")
    if args.command == "serve":
        handler = functools.partial(NoCache, directory=str(config["outdir"]))
        url = f"http://localhost:{args.port}"
        server = http.server.ThreadingHTTPServer(("127.0.0.1", args.port), handler)
        print(f"serving {config['outdir']} on {url}")
        if args.open:
            webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
    else:
        from .testing import run  # (needs playwright)

        test = config["test"]
        problems = run(config["outdir"], expect=[*test["expect"], *args.expect], timeout=test["timeout"],
                       screenshot=args.screenshot)
        sys.exit(1 if problems else 0)
