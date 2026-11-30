"""
Turn a photo into the ASCII portrait used on the left of the profile card.

  python tools/make_ascii.py path/to/photo.jpg            # writes ascii.txt
  python tools/make_ascii.py photo.jpg --cols 52 --rows 34 --levels 50 165
  (more rows = finer detail; profile.py shrinks the type to keep the same box)

Tips: a head-and-shoulders shot on a plain background works best.
Use --invert if the face comes out as a "negative".
"""
import argparse
from PIL import Image, ImageOps, ImageEnhance, ImageFilter, ImageDraw

# Dark -> light ramp. On the dark card, dense glyphs read as bright.
RAMP = " .`'^,:;!|ilrjkx*%mHM&@"

def main():
    p = argparse.ArgumentParser()
    p.add_argument("image")
    p.add_argument("--out", default="ascii.txt")
    p.add_argument("--cols", type=int, default=52)
    p.add_argument("--rows", type=int, default=34)
    p.add_argument("--contrast", type=float, default=1.0)
    p.add_argument("--levels", type=int, nargs=2, default=[50, 165], metavar=("BLACK", "WHITE"),
                   help="grey below BLACK -> solid ink, above WHITE -> blank; quiets skin and flat fills")
    p.add_argument("--brightness", type=float, default=1.0)
    p.add_argument("--invert", action="store_true", help="bright pixels become dense glyphs (photo negative look)")
    p.add_argument("--keep-bg", action="store_true", help="don't cut out a plain background")
    a = p.parse_args()

    src = Image.open(a.image)
    src = ImageOps.exif_transpose(src) or src
    if src.mode in ("RGBA", "LA", "P"):
        src = src.convert("RGBA"); bgfill = Image.new("RGBA", src.size, "white"); bgfill.alpha_composite(src); src = bgfill
    img = src.convert("L")
    # Cut the background: flood-fill from the corners through near-white/near-flat pixels.
    mask = Image.new("L", img.size, 0)
    if not a.keep_bg:
        probe = img.copy()
        for c in [(0, 0), (img.width - 1, 0), (0, img.height - 1), (img.width - 1, img.height - 1)]:
            ImageDraw.floodfill(probe, c, 1, thresh=40)
        mask = probe.point(lambda v: 255 if v == 1 else 0)
    # Crop to the subject
    box = ImageOps.invert(mask).getbbox() or (0, 0, img.width, img.height)
    img, mask = img.crop(box), mask.crop(box)
    # Crop to the card's aspect: cols*0.6em wide, rows*1.25em tall
    target = (a.cols * 0.6) / (a.rows * 1.25)
    w, h = img.size
    if w / h > target:
        pad = int(h * target) - 0
        nw = int(h * target); b = ((w - nw) // 2, 0, (w + nw) // 2, h)
    else:
        nh = int(w / target); b = (0, 0, w, nh)  # keep the top (head)
    img, mask = img.crop(b), mask.crop(b)
    img = ImageOps.autocontrast(img, cutoff=2)
    lo, hi = a.levels
    img = img.point(lambda v: max(0, min(255, round((v - lo) * 255 / max(1, hi - lo)))))
    img = ImageEnhance.Contrast(img).enhance(a.contrast)
    img = ImageEnhance.Brightness(img).enhance(a.brightness)
    img = img.filter(ImageFilter.SHARPEN)
    img = img.resize((a.cols, a.rows), Image.LANCZOS)
    mask = mask.resize((a.cols, a.rows), Image.BOX)
    if not a.invert:      # default "ink" look: dark lines and hair become dense glyphs
        img = ImageOps.invert(img)

    n = len(RAMP) - 1
    lines = []
    for y in range(a.rows):
        row = "".join(" " if mask.getpixel((x, y)) > 160 else RAMP[round(img.getpixel((x, y)) / 255 * n)]
                      for x in range(a.cols))
        lines.append(row.rstrip())
    open(a.out, "w").write("\n".join(lines) + "\n")
    print("\n".join(lines))

if __name__ == "__main__":
    main()
