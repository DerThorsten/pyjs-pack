"""A page of its own (web/index.html): Python handles its button and draws
on its canvas.

    pixi run build
"""
import pyjs

document = pyjs.js.document
canvas = document.getElementById("canvas")
context = canvas.getContext("2d")
count = 0


def draw():
    context.fillStyle = "#306998"
    context.fillRect(0, 0, canvas.width, canvas.height)
    context.fillStyle = "#ffd43b"
    context.font = "bold 48px system-ui, sans-serif"
    context.textAlign = "center"
    context.fillText(str(count), canvas.width / 2, canvas.height / 2 + 16)


def on_click(event):
    global count
    count += 1
    draw()
    print("count:", count)


draw()
document.getElementById("count").addEventListener("click", pyjs.create_proxy(on_click))
print("ready to count")
