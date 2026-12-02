"""Rebuild the original instrument and enamel identification plate artwork."""
import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

SIZE = 512
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
OUT = Path(__file__).resolve().parents[2] / "Assets/TatweerXR/Gitex/ProcessArt/ProcessPlates.png"
art = Image.new("RGB", (4*SIZE, 4*SIZE), (36, 49, 52))
labels = [
    ("WP-07", "WELLHEAD / LOCAL PRESSURE"), ("P-204", "PROCESS WATER / DUTY"),
    ("P-205", "PROCESS WATER / STANDBY"), ("ST-03", "CLADDING / SECTION 03"),
    ("GT-02", "INTAKE / FILTER BAY 02"), ("DG-03", "GENERATOR / POST-TEST"),
    ("DG-04", "GENERATOR / STANDBY"), ("POT-07", "HOOD / NORTH POTLINE"),
    ("POT-06", "HOOD / NORTH POTLINE"), ("POT-08", "HOOD / NORTH POTLINE"),
    ("RUN ON", "RADIATOR / COAST DOWN"), ("READY", "ENGINE / STANDBY"),
    ("PRESSURE", "bar"), ("FILTER DP", "kPa"), ("SERVICE", "AUXILIARY EQUIPMENT"), ("RESTRICTED", "PLANT EQUIPMENT AREA")
]
def font(px): return ImageFont.truetype(FONT, px)
for i,(heading,sub) in enumerate(labels):
    tile = Image.new("RGB",(SIZE,SIZE),"#d5d6c8")
    draw = ImageDraw.Draw(tile)
    if i in (12,13):
        draw.rectangle((0,0,512,512),fill="#dddcd0")
        draw.ellipse((8,8,504,504), outline="#3d3b39",width=7)
        maxval = 100 if i == 12 else 10
        for tick in range(51):
            angle = math.radians(-125 + 250 * tick / 50)
            sx,sy = math.sin(angle),-math.cos(angle)
            r0 = 176 if tick%5==0 else 191
            draw.line([(256+r0*sx,256+r0*sy),(256+205*sx,256+205*sy)],fill="#252c30",width=6 if tick%5==0 else 3)
            if tick%10==0:
                draw.text((256+147*sx,256+147*sy),str(round(maxval*tick/50)),font=font(28),fill="#202a2b",anchor="mm")
        draw.text((256,336),sub,font=font(36),fill="#253033",anchor="mm")
        draw.text((256,378),heading,font=font(16),fill="#313638",anchor="mm")
    else:
        draw.rounded_rectangle((8,64,504,448),radius=18,fill="#344d4e",outline="#c2c3ad",width=6)
        for x in (29,483):
            for y in (89,422): draw.ellipse((x-5,y-5,x+5,y+5), fill="#96a09a")
        draw.text((256,226),heading,font=font(64 if len(heading)<=6 else 47),fill="#f1efe2",anchor="mm")
        draw.line((41,294,471,294),fill="#b7c9bd",width=4)
        draw.text((256,341),sub,font=font(22),fill="#dcded0",anchor="mm")
    art.paste(tile, ((i%4)*SIZE,(i//4)*SIZE))
art.save(OUT, optimize=True)
