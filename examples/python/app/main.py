"""Plain Python in the browser: draws on the page's canvas with the
browser's own 2D API, through pyjs.js. The text comes from a local package
(greeter) and a local directory (/data), see pyproject.toml.

    pixi run build
"""
import sys
from pathlib import Path

import pyjs

import greeter

document = pyjs.js.document
canvas = document.getElementById("canvas")
message = greeter.greet(Path("/data/name.txt").read_text().strip())


def draw(event=None):
    width, height = pyjs.js.innerWidth, pyjs.js.innerHeight
    canvas.width, canvas.height = width, height
    context = canvas.getContext("2d")

    gradient = context.createLinearGradient(0, 0, width, height)
    gradient.addColorStop(0, "#306998")  # the two blues and yellows of Python
    gradient.addColorStop(1, "#ffd43b")
    context.fillStyle = gradient
    context.fillRect(0, 0, width, height)

    context.fillStyle = "#fff"
    context.font = "bold 32px system-ui, sans-serif"
    context.textAlign = "center"
    context.fillText(f"{message} {sys.version.split()[0]}", width / 2, height / 2)


draw()
pyjs.js.addEventListener("resize", pyjs.create_proxy(draw))
print(message.lower())
