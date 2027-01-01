"""Generate the Eidos app icon and PNG using Pillow."""
import math
import os
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
S = 1024
C = S / 2
im = Image.new("RGBA", (S, S))
d = ImageDraw.Draw(im)
d.rounded_rectangle((24, 24, 1000, 1000), radius=220, fill="#120d1b", outline="#48305f", width=9)
glow = Image.new("RGBA", im.size)
g = ImageDraw.Draw(glow)
for r in range(390, 5, -4):
    a = int(145 * (1-r/400)**1.4)
    g.ellipse((C-r, C-r, C+r, C+r), fill=(154, 61, 244, a))
im = Image.alpha_composite(im, glow.filter(ImageFilter.GaussianBlur(25)))
d = ImageDraw.Draw(im)
for r, color, width in [(399,"#7044a0",4),(380,"#a466e9",5),(348,"#573178",4),
                        (300,"#8050ad",4),(252,"#593279",4),(207,"#77449e",3)]:
    d.ellipse((C-r,C-r,C+r,C+r), outline=color, width=width)
for r, start, end, color, width in [(365,205,296,"#e1a2ff",12),(326,15,72,"#c27bff",10),
    (278,112,175,"#78d8ff",8),(232,285,342,"#f49bdf",8)]:
    d.arc((C-r,C-r,C+r,C+r),start,end,fill=color,width=width)
for i in range(44):
    a = i * 2.39996
    r = 220 + (i*37 % 150)
    x,y = C+math.cos(a)*r,C+math.sin(a)*r
    d.ellipse((x-3,y-3,x+3,y+3),fill="#dca8ff")
fontpath = Path(os.environ.get("WINDIR","C:/Windows")) / "Fonts" / "seguisb.ttf"
font = ImageFont.truetype(str(fontpath), 300) if fontpath.exists() else ImageFont.truetype("DejaVuSans-Bold.ttf", 300)
box = d.textbbox((0,0),"E",font=font)
d.text((C-(box[2]-box[0])/2-box[0],C-(box[3]-box[1])/2-box[1]),"E",font=font,fill="#f1d8ff")
assets = ROOT / "assets"
im.resize((256,256), Image.Resampling.LANCZOS).save(assets / "Eidos.png")
im.resize((256,256), Image.Resampling.LANCZOS).save(assets / "Eidos.ico",
    sizes=[(16,16),(24,24),(32,32),(48,48),(64,64),(128,128),(256,256)])
