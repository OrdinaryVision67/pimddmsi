"""Adds the in-game UI text to the storyboard renders and builds the contact sheet.

Usage: python tools/blender/storyboard_text.py <repo_root>   (needs Pillow)
Fonts: Luckiest Guy / Fredoka (Google Fonts, OFL) - the same faces the Roblox UI uses.
"""
import os, sys, random
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops

ROOT = os.path.abspath(sys.argv[1])
SB = os.path.join(ROOT, "assets", "storyboard")
FONTS = os.environ.get("ECLIPSE_FONTS", os.path.expanduser("/home/hoplite/tools/fonts"))
LUCKY = os.path.join(FONTS, "LuckiestGuy-Regular.ttf")
FRED = os.path.join(FONTS, "FredokaOne-Regular.ttf")
MONT = os.path.join(FONTS, "Montserrat-Black.ttf")


def font(path, size):
    try:
        f = ImageFont.truetype(path, size)
        if "Montserrat" in path or "Fredoka" in path:
            try:
                f.set_variation_by_axes([900] if "Montserrat" in path else [100, 700])
            except Exception:
                pass
        return f
    except OSError:
        return ImageFont.load_default(size)


def text(im, xy, s, size, fill, path=LUCKY, stroke=None, gradient=None, anchor="mm"):
    d = ImageDraw.Draw(im)
    f = font(path, size)
    sw = stroke if stroke is not None else max(2, size // 12)
    # drop shadow, then outlined text (stroke drawn BEHIND the fill, as the Roblox UI does)
    d.text((xy[0], xy[1] + max(2, size // 14)), s, font=f, fill=(15, 4, 0), anchor=anchor, stroke_width=sw,
           stroke_fill=(15, 4, 0))
    d.text(xy, s, font=f, fill=(20, 6, 0), anchor=anchor, stroke_width=sw, stroke_fill=(20, 6, 0))
    if gradient:
        mask = Image.new("L", im.size, 0)
        ImageDraw.Draw(mask).text(xy, s, font=f, fill=255, anchor=anchor)
        bbox = mask.getbbox()
        grad = Image.new("RGB", im.size)
        gd = ImageDraw.Draw(grad)
        top, bot = bbox[1], bbox[3]
        for y in range(top, bot + 1):
            t = (y - top) / max(1, bot - top)
            c = gradient[0] if t < 0.5 else gradient[1]
            c2 = gradient[1] if t < 0.5 else gradient[2]
            tt = (t * 2) % 1 if t < 1 else 1
            gd.line([(0, y), (im.size[0], y)], fill=tuple(int(a + (b - a) * tt) for a, b in zip(c, c2)))
        im.paste(grad, (0, 0), mask)
    else:
        d.text(xy, s, font=f, fill=fill, anchor=anchor)


def load(name):
    return Image.open(os.path.join(SB, name + "_raw.png")).convert("RGB")


def save(im, name):
    im.save(os.path.join(SB, name + ".png"))
    return im


def vignette(im, strength=0.75):
    w, h = im.size
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).ellipse((-w * 0.15, -h * 0.25, w * 1.15, h * 1.25), fill=255)
    m = m.filter(ImageFilter.GaussianBlur(w // 8))
    dark = Image.new("RGB", (w, h), (0, 0, 0))
    return Image.composite(im, Image.blend(im, dark, strength), m)


def embers(im, n=70, seed=1, color=(255, 150, 60)):
    rng = random.Random(seed)
    d = ImageDraw.Draw(im)
    w, h = im.size
    for _ in range(n):
        x, y, r = rng.uniform(0, w), rng.uniform(0, h), rng.uniform(0.8, 2.6)
        d.ellipse((x - r, y - r, x + r, y + r), fill=color)
    return im


frames = []
W = H = None

# 01 egg + climbing odds
im = vignette(load("01_egg"), 0.5)
W, H = im.size
text(im, (W / 2, H * 0.11), "ECLIPSE LUCK!!!", int(H * 0.085), None,
     gradient=[(255, 90, 80), (255, 215, 90), (255, 120, 40)])
text(im, (W / 2, H * 0.22), "1 IN 63.2K", int(H * 0.075), (255, 255, 255))
frames.append(save(im, "01_egg"))

# 02 odds hit ??????? - glitch split
im = vignette(load("02_breaking"), 0.55)
r, g, b = im.split()
im = Image.merge("RGB", (ImageChops.offset(r, 4, 0), g, ImageChops.offset(b, -4, 0)))
text(im, (W / 2, H * 0.11), "ECLIPSE LUCK!!!", int(H * 0.085), None,
     gradient=[(255, 90, 80), (255, 215, 90), (255, 120, 40)])
text(im, (W / 2, H * 0.22), "1 IN ???????", int(H * 0.08), (255, 60, 90))
frames.append(save(im, "02_breaking"))

# 03 cut to black + typed lore
im = Image.new("RGB", (W, H), (0, 0, 0))
d = ImageDraw.Draw(im)
f = font(MONT, int(H * 0.042))
d.text((W / 2, H * 0.47), "BEFORE THE FIRST DAWN...", font=f, fill=(255, 190, 110), anchor="mm")
d.text((W / 2, H * 0.56), "SOMETHING DEVOURED THE SU", font=f, fill=(255, 255, 255), anchor="mm")
frames.append(save(im, "03_lore"))

# 04 eyes in the dark
im = embers(vignette(load("04_eyes"), 0.6), 40, 2, (255, 120, 50))
frames.append(save(im, "04_eyes"))

# 05 silhouette against the eclipse
im = embers(vignette(load("05_silhouette"), 0.45), 60, 3)
frames.append(save(im, "05_silhouette"))

# 06 gold outline + energy pulled in (speed lines)
im = vignette(load("06_outline"), 0.4)
d = ImageDraw.Draw(im)
rng = random.Random(4)
for _ in range(46):
    import math
    a = rng.uniform(0, math.tau)
    r0, r1 = rng.uniform(0.38, 0.5) * W, rng.uniform(0.55, 0.75) * W
    cx, cy = W / 2, H * 0.48
    d.line([(cx + math.cos(a) * r0, cy + math.sin(a) * r0 * 0.6), (cx + math.cos(a) * r1, cy + math.sin(a) * r1 * 0.6)],
           fill=(255, 235, 200), width=2)
frames.append(save(im, "06_outline"))

# 07 white flash
sil = load("05_silhouette").convert("L").point(lambda v: 255 if v < 18 else 0)
im = Image.new("RGB", (W, H), (255, 252, 240))
im.paste((255, 214, 150), (0, 0), sil.filter(ImageFilter.GaussianBlur(3)))
frames.append(save(im, "07_flash"))

# 08 reveal + title stack
im = embers(vignette(load("08_reveal"), 0.35), 90, 5, (255, 200, 110))
text(im, (W / 2, H * 0.58), "DEVOURER OF THE SUN", int(H * 0.034), (255, 220, 140), path=FRED, stroke=2)
text(im, (W / 2, H * 0.635), "ECLIPSE REALM", int(H * 0.03), (255, 70, 90), path=FRED, stroke=2)
text(im, (W / 2, H * 0.73), "REQUIEM!!", int(H * 0.13), None, gradient=[(255, 250, 205), (255, 184, 56), (190, 40, 10)])
text(im, (W / 2, H * 0.825), "1 IN 10M", int(H * 0.06), (255, 70, 110))
text(im, (W / 2, H * 0.9), "ECLIPSE REQUIEM DRAGON", int(H * 0.058), (255, 255, 255), path=FRED)
frames.append(save(im, "08_reveal"))

labels = ["1  Egg + odds climb", "2  Odds break: 1 IN ???????", "3  Cut to black: lore types out",
          "4  Eyes open in the dark", "5  Silhouette vs the eclipse", "6  Gold outline, energy pulled in",
          "7  White flash", "8  REVEAL + title stack"]
tw, th = W // 2, H // 2
pad = 26
sheet = Image.new("RGB", (tw * 4, (th + pad) * 2), (14, 10, 18))
d = ImageDraw.Draw(sheet)
lf = font(FRED, 16)
for i, (fr, lab) in enumerate(zip(frames, labels)):
    x, y = (i % 4) * tw, (i // 4) * (th + pad)
    sheet.paste(fr.resize((tw, th)), (x, y + pad))
    d.text((x + 8, y + 5), lab, font=lf, fill=(255, 210, 140))
sheet.save(os.path.join(SB, "storyboard.png"))
print("STORYBOARD", os.path.join(SB, "storyboard.png"))
