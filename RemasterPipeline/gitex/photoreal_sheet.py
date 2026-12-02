#!/usr/bin/env python3
"""Side-by-side sheet of locked-camera captures: photoreal_sheet.py <out.jpg> <view> <dir1> <dir2> [...] (columns = dirs)."""
import sys
from PIL import Image, ImageDraw
out, view, dirs = sys.argv[1], sys.argv[2], sys.argv[3:]
sectors = ['gitex-02', 'gitex-05', 'gitex-09', 'gitex-11', 'gitex-12']
tiles = [[Image.open('%s/%s/%s.png' % (d, s, view)).convert('RGB') for d in dirs] for s in sectors]
w, h = tiles[0][0].size; w, h = w // 2, h // 2
sheet = Image.new('RGB', (len(dirs) * (w + 6), len(sectors) * (h + 6) + 24), (20, 24, 30))
dr = ImageDraw.Draw(sheet)
for j, d in enumerate(dirs): dr.text((j * (w + 6) + 6, 6), d.rstrip('/').split('/')[-1], fill=(230, 230, 230))
for i, row in enumerate(tiles):
    for j, t in enumerate(row): sheet.paste(t.resize((w, h)), (j * (w + 6), 24 + i * (h + 6)))
sheet.save(out, quality=88)
