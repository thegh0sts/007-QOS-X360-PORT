#!/usr/bin/env python3
"""The launcher's and installer's poster look (user, 6 Dec; mockup: the design canvas "QoS installer: one screen in
steps", rows "Launcher redesign: the poster" and "Installer redesign: the poster"): the pictures Tk can't draw.

  installer/art/paper.png      the header's paper: the poster's light sky, stained at the top corners, fading
                               into the flat window colour (BG) at the bottom so the page below joins it
  installer/art/ground.png     the footer's ground: the poster's rubble, a dark earth gradient with stones
  installer/art/title_<lang>_<size>.png
                               the title's two lines ("QUANTUM OF" / "SOLACE", German "EIN QUANTUM" / "TROST"),
                               copper with the poster's dark letters, on a transparent background; size L for the
                               launcher, S for the installer
  installer/art/paper_dark.png, title_<lang>_<size>_dark.png
                               the same for dark mode (user, 6 Dec): charcoal paper with a faint copper glow where
                               the stains are; the title's copper lightened and its dark letters parchment

The title face is Marcellus (Brian J. Bonislawsky, SIL Open Font License 1.1: github.com/google/fonts, ofl/marcellus),
standing in for the poster's lettering. Only the pictures ship, not the font.

    python3 tools/make_launcher_art.py --font path/to/Marcellus-Regular.ttf

Pillow. The output is checked in; rerun after changing the colours here or in installer/qos_installer.py.
"""
import argparse
import random
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

OUT = Path(__file__).resolve().parent.parent / "installer" / "art"

PAPER = (233, 228, 214)      # qos_installer.py BG
STAIN = (70, 58, 40)
COPPER = (130, 94, 58)       # ACCENT
CHARCOAL = (31, 29, 25)
GROUND_TOP = (77, 63, 48)
GROUND_BOTTOM = (35, 29, 22)
GROUND_EDGE = (110, 92, 70)
# Dark mode: qos_installer.py DARK's BG, ACCENT and FG.
DARK_PAPER = (28, 25, 21)
DARK_GLOW = (196, 141, 87)
DARK_COPPER = (196, 141, 87)
PARCHMENT = (235, 228, 212)

WIDTH = 980                   # the launcher; the installer's 760 shows the left part
PAPER_HEIGHT = 190
GROUND_HEIGHT = 120

# The title's lines, as (text, dark) runs, and where the second line starts (in em of the font size), as the
# poster sets "SOLACE" under the end of "QUANTUM".
TITLES = {
    "en": ([("QUANTUM ", False), ("OF", True)], [("S", False), ("O", True), ("LACE", False)], 2.64),
    "de": ([("EIN", True), (" QUANTUM", False)], [("TR", False), ("O", True), ("ST", False)], 3.0),
}
SIZES = {"L": 50, "S": 42}


def blob(size, at, radius, strength, seed):
    """A soft irregular stain: blurred random ellipses, as an L mask."""
    rnd = random.Random(seed)
    mask = Image.new("L", size, 0)
    d = ImageDraw.Draw(mask)
    for _ in range(26):
        rx = radius[0] * rnd.uniform(0.25, 0.7)
        ry = radius[1] * rnd.uniform(0.25, 0.7)
        cx = at[0] + rnd.uniform(-radius[0], radius[0]) * 0.7
        cy = at[1] + rnd.uniform(-radius[1], radius[1]) * 0.7
        d.ellipse((cx - rx, cy - ry, cx + rx, cy + ry), fill=int(255 * strength * rnd.uniform(0.3, 1.0)))
    return mask.filter(ImageFilter.GaussianBlur(radius=min(radius) * 0.35))


def grain(size, amount, seed):
    rnd = random.Random(seed)
    noise = Image.new("L", size)
    noise.putdata([128 + int(rnd.gauss(0, amount)) for _ in range(size[0] * size[1])])
    return noise.filter(ImageFilter.GaussianBlur(0.6))


def paper(dark=False):
    size = (WIDTH, PAPER_HEIGHT)
    img = Image.new("RGB", size, DARK_PAPER if dark else PAPER)
    stain = Image.new("RGB", size, DARK_GLOW if dark else STAIN)
    mask = ImageChops.add(blob(size, (40, 10), (300, 150), 0.42, 1), blob(size, (WIDTH - 30, 0), (220, 70), 0.16, 2))
    mask = ImageChops.add(mask, blob(size, (420, 0), (260, 40), 0.10, 3))
    if dark:  # a glow, not a stain: much fainter
        mask = mask.point(lambda v: int(v * 0.28))
    # Nothing at the bottom: the page below is the flat BG.
    fade = Image.linear_gradient("L").resize(size).point(lambda v: 255 - v)
    fade = fade.point(lambda v: min(255, int(v * 1.6)))
    img = Image.composite(stain, img, ImageChops.multiply(mask, fade))
    g = grain(size, 9, 4)
    g = Image.composite(g, Image.new("L", size, 128), fade)
    img = ImageChops.overlay(img, Image.merge("RGB", (g, g, g)))
    return img


def ground():
    size = (WIDTH, GROUND_HEIGHT)
    img = Image.new("RGB", size)
    d = ImageDraw.Draw(img)
    for y in range(size[1]):
        t = y / (size[1] - 1)
        d.line([(0, y), (size[0], y)], fill=tuple(int(a + (b - a) * t) for a, b in zip(GROUND_TOP, GROUND_BOTTOM)))
    rnd = random.Random(7)
    stones = Image.new("RGBA", size, (0, 0, 0, 0))
    sd = ImageDraw.Draw(stones)
    for _ in range(420):
        x, y = rnd.uniform(0, size[0]), rnd.uniform(4, size[1])
        r = rnd.choice((1, 1, 1.5, 2, 2, 3, 4, 6)) * (0.6 + 0.6 * (1 - y / size[1]))
        light = rnd.random() < 0.55
        colour = (200, 175, 140, rnd.randint(40, 110)) if light else (15, 12, 9, rnd.randint(60, 140))
        pts = [(x + r * rnd.uniform(0.6, 1.3) * c, y + r * rnd.uniform(0.5, 1.0) * s)
               for c, s in ((1, 0), (0.6, 0.8), (-0.5, 0.9), (-1, 0), (-0.6, -0.8), (0.5, -0.9))]
        sd.polygon(pts, fill=colour)
    img.paste(stones, (0, 0), stones)
    g = grain(size, 12, 8)
    img = ImageChops.overlay(img, Image.merge("RGB", (g, g, g)))
    d = ImageDraw.Draw(img)
    d.line([(0, 0), (size[0], 0)], fill=GROUND_EDGE, width=2)
    return img


def title(font_path, lang, px, dark=False):
    font = ImageFont.truetype(str(font_path), px)
    line1, line2, indent = TITLES[lang]
    tracking = px * 0.02
    line_h = int(px * 0.98)

    def width(runs):
        return sum(font.getlength(ch) + tracking for text, _ in runs for ch in text)

    w = int(max(width(line1), indent * px + width(line2))) + 8
    h = line_h * 2 + int(px * 0.25)
    mask_copper = Image.new("L", (w, h), 0)
    mask_dark = Image.new("L", (w, h), 0)
    for (runs, x0, y0) in ((line1, 2, 0), (line2, 2 + indent * px, line_h)):
        x = x0
        for text, dark_letters in runs:
            d = ImageDraw.Draw(mask_dark if dark_letters else mask_copper)
            for ch in text:
                d.text((x, y0), ch, font=font, fill=255)
                x += font.getlength(ch) + tracking
    # The poster's letters are worn: a little grain in the copper.
    g = grain((w, h), 18, 11)
    copper = ImageChops.overlay(Image.new("RGB", (w, h), DARK_COPPER if dark else COPPER), Image.merge("RGB", (g, g, g)))
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    img.paste(copper, (0, 0), mask_copper)
    img.paste(Image.new("RGB", (w, h), PARCHMENT if dark else CHARCOAL), (0, 0), mask_dark)
    return img.crop(img.getbbox())


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--font", required=True, help="Marcellus-Regular.ttf")
    ap.add_argument("--dark-only", action="store_true", help="only the dark mode pictures")
    args = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    if not args.dark_only:
        paper().save(OUT / "paper.png", optimize=True)
        ground().save(OUT / "ground.png", optimize=True)
    paper(dark=True).save(OUT / "paper_dark.png", optimize=True)
    for lang in TITLES:
        for name, px in SIZES.items():
            if not args.dark_only:
                title(args.font, lang, px).save(OUT / f"title_{lang}_{name}.png", optimize=True)
            title(args.font, lang, px, dark=True).save(OUT / f"title_{lang}_{name}_dark.png", optimize=True)
    for p in sorted(OUT.glob("*.png")):
        print(p.name, Image.open(p).size, p.stat().st_size)


if __name__ == "__main__":
    main()
