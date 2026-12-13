"""Hello from praylib (raylib for Python): a bouncing ball. The same code
runs on the desktop.

    pixi run build
"""
import praylib as pray

WIDTH, HEIGHT, RADIUS = 800, 500, 30

pray.init_window(WIDTH, HEIGHT, "Hello from praylib")
position = [WIDTH / 2, HEIGHT / 2]
velocity = [260.0, 190.0]


def frame(dt):
    for axis, size in enumerate((WIDTH, HEIGHT)):
        position[axis] += velocity[axis] * dt
        if not RADIUS <= position[axis] <= size - RADIUS:
            velocity[axis] = -velocity[axis]
            position[axis] = max(RADIUS, min(size - RADIUS, position[axis]))

    with pray.drawing_ctx():
        pray.clear_background(pray.RAYWHITE)
        pray.draw_text("Hello from praylib", 20, 20, 30, pray.DARKGRAY)
        pray.draw_circle_v(tuple(position), RADIUS, pray.MAROON)


pray.set_main_loop_callback(frame)  # the browser calls frame; on the desktop this loops
print("hello from praylib")
