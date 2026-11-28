#!/usr/bin/env python3
"""Contact sheet of capture PNGs: contact_sheet.py <dir-with-pngs> <out.jpg> [cols] [thumb_width] [glob]"""
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

src, out = Path(sys.argv[1]), Path(sys.argv[2])
cols = int(sys.argv[3]) if len(sys.argv) > 3 else 3
tw = int(sys.argv[4]) if len(sys.argv) > 4 else 640
pattern = sys.argv[5] if len(sys.argv) > 5 else "*.png"
files = sorted(p for p in src.glob(pattern))
if not files:
    sys.exit("no images")
thumbs = []
for f in files:
    im = Image.open(f).convert("RGB")
    th = round(im.height * tw / im.width)
    thumbs.append((f.stem, im.resize((tw, th), Image.LANCZOS)))
rows = (len(thumbs) + cols - 1) // cols
cell_h = max(t.height for _, t in thumbs) + 22
sheet = Image.new("RGB", (cols * tw, rows * cell_h), (20, 22, 26))
draw = ImageDraw.Draw(sheet)
try:
    font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 14)
except OSError:
    font = ImageFont.load_default()
for i, (name, t) in enumerate(thumbs):
    x, y = (i % cols) * tw, (i // cols) * cell_h
    sheet.paste(t, (x, y + 20))
    draw.text((x + 6, y + 3), name, fill=(230, 230, 230), font=font)
sheet.save(out, quality=88)
print(out, sheet.size)
