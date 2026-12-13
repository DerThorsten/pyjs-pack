"""Load a page written by pyjs-pack in headless chromium (playwright): fail
on errors or when the app does not start. The browser console is printed.

    pyjs-pack test my_project

For checks of your own (clicks, what the app prints, ...):

    from pyjs_pack.testing import run

    def check(page):                    # the app runs
        page.page.mouse.click(100, 100)
        if not page.wait_for(lambda: page.printed("clicked")):
            page.problems.append("the click got lost")

    problems = run("deployment", check=check)
"""

import functools
import http.server
import re
import threading
import time
from pathlib import Path

READY = "pyjs-pack running:"  # the loader logs it when the app runs
# console errors that are not: log lines written to stderr (e.g. Kivy's logger)
LOG_LINE = re.compile(r"^\[(DEBUG|INFO|WARNING) *\]")


def serve(directory):
    """`directory` on a local web server: its url."""

    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *args):
            pass

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(directory)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{server.server_address[1]}/"


class Page:
    """A page in headless chromium, with its console lines and problems.
    `page` is playwright's."""

    def __init__(self, browser, url):
        self.lines, self.problems = [], []
        self.page = browser.new_context(viewport={"width": 800, "height": 600}).new_page()
        self.page.on("console", self._on_console)
        self.page.on("pageerror", lambda error: self.problems.append(f"page error: {error}"))
        self.page.goto(url)

    def _on_console(self, message):
        print(f"   [{message.type}] {message.text}")
        self.lines.append(message.text)
        if message.type == "error" and not LOG_LINE.match(message.text):
            self.problems.append(f"console error: {message.text}")

    def wait_for(self, condition, seconds=10.0):
        """Until `condition()` holds, or not after `seconds` (the app runs in
        its own time): whether it holds."""
        end = time.perf_counter() + seconds
        while not condition() and not self.problems and time.perf_counter() < end:
            self.page.wait_for_timeout(100)
        return condition()

    def printed(self, line):
        return line in self.lines


def run(site, expect=(), timeout=120.0, screenshot=None, check=None):
    """Load the page directory `site`: the problems found (none: all fine).

    expect      lines the app must print (console)
    timeout     seconds until the app must run
    screenshot  a file the page is saved to at the end
    check       called with the Page once the app runs, adds to page.problems
    """
    from playwright.sync_api import sync_playwright

    start = time.perf_counter()
    with sync_playwright() as p:
        # WebGL without a GPU: swiftshader
        browser = p.chromium.launch(args=["--enable-unsafe-swiftshader", "--use-angle=swiftshader"])
        page = Page(browser, serve(site))

        if not page.wait_for(lambda: any(line.startswith(READY) for line in page.lines), timeout):
            if not page.problems:
                page.problems.append(f"not running after {timeout:.0f} s")
        else:
            for line in expect:
                if not page.wait_for(lambda: page.printed(line)):
                    page.problems.append(f"not printed: {line!r}")
            if check and not page.problems:
                check(page)

        if screenshot:
            Path(screenshot).parent.mkdir(parents=True, exist_ok=True)
            page.page.screenshot(path=str(screenshot))
        browser.close()

    print(f"{time.perf_counter() - start:.1f} s{'' if page.problems else ', ok'}")
    for problem in page.problems:
        print(f"   {problem}")
    return page.problems
