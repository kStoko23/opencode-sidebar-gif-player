#!/usr/bin/env python3
import argparse
import json

from PIL import Image, ImageFilter, ImageOps

RAMP = " .:-=+*#%@"

# Braille dot bits for each (x, y) position inside a 2x4 cell (U+2800 + bits).
DOTS = {
    (0, 0): 0x01, (0, 1): 0x02, (0, 2): 0x04, (1, 0): 0x08,
    (1, 1): 0x10, (1, 2): 0x20, (0, 3): 0x40, (1, 3): 0x80,
}


def span(value):
    """Parse 'a,b' into an (a, b) tuple of ints."""
    a, b = value.split(",")
    return int(a), int(b)


parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
parser.add_argument("src", help="input GIF or image")
parser.add_argument("out", nargs="?", default="frames.json", help="output JSON file (default: frames.json)")
parser.add_argument("cols", nargs="?", type=int, default=36, help="width in terminal columns (default: 36)")
parser.add_argument("mode", nargs="?", choices=["braille", "ascii"], default="braille")
parser.add_argument("--gamma", type=float, default=0.5, help="< 1 brightens midtones, for dark scenes (default: 0.5)")
parser.add_argument("--black", type=float, default=25, help="percent of darkest pixels clipped to black (default: 25)")
parser.add_argument("--invert", action="store_true", help="invert brightness (for light terminal backgrounds)")
parser.add_argument("--crop", type=span, metavar="X0,X1", help="keep only this horizontal range, in source pixels")
parser.add_argument("--ycrop", type=span, metavar="Y0,Y1", help="keep only this vertical range, in source pixels")
args = parser.parse_args()

im = Image.open(args.src)
crop_h = (args.ycrop[1] - args.ycrop[0]) if args.ycrop else im.size[1]
crop_w = (args.crop[1] - args.crop[0]) if args.crop else im.size[0]
aspect = crop_h / crop_w  # height / width of the region that is kept


def prepare(frame, w, h):
    """Crop, resize to w x h pixels and tone-map to a grayscale image."""
    frame = frame.convert("RGB")
    if args.crop or args.ycrop:
        x0, x1 = args.crop or (0, frame.size[0])
        y0, y1 = args.ycrop or (0, frame.size[1])
        frame = frame.crop((x0, y0, x1, y1))
    g = frame.convert("L").resize((w, h), Image.LANCZOS)
    g = ImageOps.autocontrast(g, cutoff=(0, 1))
    # Dark scenes: lift the midtones (gamma), then clip the blacks so the
    # background does not turn into dithering noise.
    g = g.point(lambda v: int(255 * (v / 255) ** args.gamma))
    g = ImageOps.autocontrast(g, cutoff=(args.black, 0))
    g = g.filter(ImageFilter.UnsharpMask(radius=1, percent=140, threshold=2))
    return ImageOps.invert(g) if args.invert else g


def to_braille(frame):
    w = args.cols * 2
    rows = max(1, round(w * aspect / 4))
    bw = prepare(frame, w, rows * 4).convert("1")  # Pillow dithers with Floyd-Steinberg by default
    px = bw.load()
    lines = []
    for cy in range(rows):
        line = []
        for cx in range(args.cols):
            bits = 0
            for (dx, dy), bit in DOTS.items():
                if px[cx * 2 + dx, cy * 4 + dy]:
                    bits |= bit
            line.append(chr(0x2800 + bits))
        lines.append("".join(line))
    return "\n".join(lines), rows


def to_ascii(frame):
    rows = max(1, round(args.cols * aspect / 2))
    px = prepare(frame, args.cols, rows).load()
    lines = [
        "".join(RAMP[px[x, y] * (len(RAMP) - 1) // 255] for x in range(args.cols)).rstrip()
        for y in range(rows)
    ]
    return "\n".join(lines), rows


convert = to_braille if args.mode == "braille" else to_ascii
frames, delays, rows = [], [], 0
for i in range(getattr(im, "n_frames", 1)):
    if hasattr(im, "n_frames"):
        im.seek(i)
    text, rows = convert(im)
    frames.append(text)
    delays.append(im.info.get("duration", 70))

delay = round(sum(delays) / len(delays))
with open(args.out, "w") as f:
    json.dump({"width": args.cols, "rows": rows, "delay": delay, "frames": frames}, f)
print(f"{len(frames)} frame(s), {args.cols}x{rows} ({args.mode}), delay {delay} ms -> {args.out}")
