#!/usr/bin/env python3
"""Render the current GitHub contribution grid as a looping tree stomp GIF."""

from __future__ import annotations

import re
import sys
from pathlib import Path

from PIL import Image, ImageDraw


CANVAS_W = 880
CELL_X = 16
CELL_Y = 23
LEFT = 14
TOP = 27
TREE_COLORS = {
    1: (170, 217, 154),
    2: (104, 188, 112),
    3: (56, 145, 79),
    4: (29, 99, 58),
}
TRUNK = (128, 91, 58)
ELEPHANT = (174, 184, 185)
ELEPHANT_SHADE = (106, 120, 123)
ELEPHANT_LIGHT = (223, 229, 224)
INK = (49, 61, 62)


def parse_cells(svg: str) -> tuple[int, int, dict[tuple[int, int], int]]:
    """Read cell intensity classes from Platane/snk's generated SVG."""
    class_levels = {
        class_name: int(level)
        for class_name, level in re.findall(
            r"\.c\.([a-z0-9]+)\{fill:var\(--c(\d+)\);", svg
        )
    }
    rects = []
    for match in re.finditer(
        r'<rect class="([^"]+)" x="([\d.]+)" y="([\d.]+)"', svg
    ):
        classes = match.group(1).split()
        if classes and classes[0] == "c":
            rects.append((classes, float(match.group(2)), float(match.group(3))))
    if not rects:
        raise ValueError("No contribution cells found in the source SVG")

    xs = sorted({x for _, x, _ in rects})
    ys = sorted({y for _, _, y in rects})
    x0, y0 = xs[0], ys[0]
    x_step = min(b - a for a, b in zip(xs, xs[1:]) if b > a)
    y_step = min(b - a for a, b in zip(ys, ys[1:]) if b > a)
    columns = round((xs[-1] - x0) / x_step) + 1
    rows = round((ys[-1] - y0) / y_step) + 1
    cells: dict[tuple[int, int], int] = {}
    for classes, x, y in rects:
        col = round((x - x0) / x_step)
        row = round((y - y0) / y_step)
        level = class_levels.get(classes[1], 0) if len(classes) > 1 else 0
        cells[(col, row)] = max(0, min(4, level))
    return columns, rows, cells


def tree(draw: ImageDraw.ImageDraw, cx: int, ground: int, level: int) -> None:
    """Draw a small tiered tree; greater activity makes a taller, richer tree."""
    height = 10 + level * 2
    width = 7 + level * 2
    green = TREE_COLORS[level]
    draw.rectangle((cx - 1, ground - 3, cx + 1, ground), fill=TRUNK)
    for tier in range(3):
        tier_top = ground - height + tier * (height // 3)
        tier_bottom = min(ground - 2, tier_top + height // 2)
        tier_width = max(3, width - tier * 3)
        draw.polygon(
            [(cx, tier_top), (cx + tier_width // 2, tier_bottom), (cx - tier_width // 2, tier_bottom)],
            fill=green,
        )
    draw.point((cx - 1, ground - height + 4), fill=(220, 240, 205))


def stump(draw: ImageDraw.ImageDraw, cx: int, ground: int, level: int) -> None:
    draw.rectangle((cx - 2, ground - 5, cx + 2, ground), fill=TRUNK)
    draw.line((cx - 2, ground - 5, cx, ground - 7, cx + 2, ground - 5), fill=(190, 143, 88), width=1)
    shade = TREE_COLORS[level]
    draw.ellipse((cx - 7, ground - 8, cx - 4, ground - 5), fill=shade)
    draw.ellipse((cx + 4, ground - 9, cx + 7, ground - 6), fill=shade)


def elephant(draw: ImageDraw.ImageDraw, x: int, ground: int, stomp: bool = False) -> None:
    """Draw a friendly side-on elephant with a lowered trunk and stomping foot."""
    y = ground - (20 if stomp else 22)
    draw.ellipse((x + 2, ground - 2, x + 27, ground + 2), fill=(81, 96, 89))
    # Body and rump
    draw.ellipse((x + 3, y + 6, x + 22, y + 18), fill=ELEPHANT)
    draw.ellipse((x + 3, y + 7, x + 12, y + 17), fill=ELEPHANT_SHADE)
    # Head and ear
    draw.ellipse((x + 17, y + 3, x + 28, y + 15), fill=ELEPHANT)
    draw.ellipse((x + 16, y + 5, x + 23, y + 14), fill=ELEPHANT_SHADE)
    draw.ellipse((x + 17, y + 6, x + 21, y + 12), fill=(193, 165, 159))
    # Four short legs; front foot drops during the stomp.
    draw.rectangle((x + 6, y + 14, x + 10, ground - 2), fill=ELEPHANT_SHADE)
    draw.rectangle((x + 12, y + 14, x + 16, ground - 2), fill=ELEPHANT)
    foot_y = ground + (1 if stomp else -1)
    draw.rectangle((x + 18, y + 13, x + 22, foot_y), fill=ELEPHANT_SHADE)
    draw.rectangle((x + 23, y + 13, x + 26, ground - 2), fill=ELEPHANT)
    # Curled trunk points down to the tree being stamped.
    draw.line((x + 26, y + 10, x + 29, y + 13, x + 29, ground - 3), fill=ELEPHANT_SHADE, width=4, joint="curve")
    draw.line((x + 26, y + 9, x + 28, y + 12), fill=ELEPHANT_LIGHT, width=1)
    draw.polygon([(x + 20, y + 12), (x + 24, y + 13), (x + 22, y + 16)], fill=(241, 233, 207))
    draw.ellipse((x + 23, y + 7, x + 24, y + 8), fill=INK)
    draw.line((x + 3, y + 9, x, y + 7), fill=ELEPHANT_SHADE, width=1)


def render_frame(
    columns: int,
    rows: int,
    cells: dict[tuple[int, int], int],
    stomped: set[tuple[int, int]],
    elephant_at: tuple[int, int],
    stomp_now: bool = False,
) -> Image.Image:
    height = TOP + rows * CELL_Y + 12
    frame = Image.new("RGBA", (CANVAS_W, height), (13, 22, 19, 255))
    draw = ImageDraw.Draw(frame)

    # Quiet inactive-day marks keep the full contribution calendar visible.
    for col in range(columns):
        for row in range(rows):
            cx = LEFT + col * CELL_X + 7
            cy = TOP + row * CELL_Y + 4
            draw.rounded_rectangle((cx - 1, cy - 1, cx + 1, cy + 1), radius=1, fill=(190, 205, 197))

    for (col, row), level in cells.items():
        if level <= 0:
            continue
        cx = LEFT + col * CELL_X + 7
        ground = TOP + row * CELL_Y + 18
        if (col, row) in stomped:
            stump(draw, cx, ground, level)
        else:
            tree(draw, cx, ground, level)

    target = (LEFT + elephant_at[0] * CELL_X - 5, TOP + elephant_at[1] * CELL_Y + 18)
    elephant(draw, target[0], target[1], stomp=stomp_now)
    if stomp_now:
        draw.line((target[0] + 30, target[1] - 4, target[0] + 34, target[1] - 8), fill=(184, 144, 83), width=1)
        draw.line((target[0] + 31, target[1] - 1, target[0] + 37, target[1] - 1), fill=(184, 144, 83), width=1)
    return frame


def main() -> None:
    if len(sys.argv) != 3:
        raise SystemExit("usage: generate_elephant.py CONTRIBUTIONS.svg OUTPUT.gif")
    source = Path(sys.argv[1])
    output = Path(sys.argv[2])
    columns, rows, cells = parse_cells(source.read_text(encoding="utf-8"))
    active = [(col, row) for col in range(columns) for row in range(rows) if cells.get((col, row), 0) > 0]
    if not active:
        active = [(0, 0)]
        cells[(0, 0)] = 1

    stomped: set[tuple[int, int]] = set()
    frames = [render_frame(columns, rows, cells, stomped, active[0])]
    durations = [450]
    for cell in active:
        stomped.add(cell)
        frames.append(render_frame(columns, rows, cells, stomped, cell, stomp_now=True))
        durations.append(85)

    # Walk the elephant back to the first tree before the grove regrows.
    end_col, end_row = active[-1]
    start_col, start_row = active[0]
    for step in range(1, 9):
        t = step / 8
        at = (round(end_col + (start_col - end_col) * t), round(end_row + (start_row - end_row) * t))
        frames.append(render_frame(columns, rows, cells, stomped, at))
        durations.append(65)
    frames.append(render_frame(columns, rows, cells, set(), active[0]))
    durations.append(450)

    # Use one shared palette and reserve magenta as the transparent index.
    sample = Image.new("RGBA", (CANVAS_W, frames[0].height + 4), (0, 0, 0, 255))
    for frame in frames:
        sample.alpha_composite(frame, (0, 0))
    palette_source = sample.convert("RGB").quantize(colors=63, method=Image.Quantize.MEDIANCUT)
    colors = palette_source.getpalette()[: 63 * 3]
    palette_data = [255, 0, 255] + colors + [0] * (768 - 3 - len(colors))
    palette = Image.new("P", (1, 1))
    palette.putpalette(palette_data)

    paletted = []
    for frame in frames:
        rgb = frame.convert("RGB")
        converted = rgb.quantize(palette=palette, dither=Image.Dither.NONE)
        paletted.append(converted)

    output.parent.mkdir(parents=True, exist_ok=True)
    paletted[0].save(
        output,
        save_all=True,
        append_images=paletted[1:],
        duration=durations,
        loop=0,
        optimize=True,
        disposal=1,
    )
    print(f"Rendered {len(active)} contribution trees across {columns}×{rows} cells: {output}")
    source.unlink(missing_ok=True)


if __name__ == "__main__":
    main()

