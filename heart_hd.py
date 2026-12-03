import math
import sys
import time
import tkinter as tk
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont, ImageTk

SIZE = 720                      
HERE = Path(__file__).resolve().parent
you = Image.open(HERE / "you.jpg").convert("RGB")
heart = Image.open(HERE / "heart.jpg").convert("RGB")
FOCUS = (0.545, 0.55)         
RAMP = " .:-=+*#%@"


def ease(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


def pulse(t):                  
    p = (t * 1.15) % 1
    return (math.exp(-((p - 0.14) / 0.042) ** 2)
            + 0.72 * math.exp(-((p - 0.29) / 0.05) ** 2))


def view(img, zoom, fx=0.5, fy=0.5):
    w, h = img.size
    cx = (0.5 + (fx - 0.5) * min(1.0, (zoom - 1) / 1.7)) * w
    cy = (0.5 + (fy - 0.5) * min(1.0, (zoom - 1) / 1.7)) * h
    hw, hh = w / zoom / 2, h / zoom / 2
    return img.resize((SIZE, SIZE), Image.LANCZOS,
                      box=(cx - hw, cy - hh, cx + hw, cy + hh))


def scene(t):
    zoom = 1 + 1.7 * ease((t - 3.0) / 2.8)
    fade = ease((t - 5.2) / 1.0)
    img = view(you, zoom, *FOCUS)
    if fade > 0:
        img = Image.blend(img, view(heart, 1 + 0.045 * pulse(t)), fade)
    return img


def bloom(img, strength):
    small = img.resize((SIZE // 4, SIZE // 4), Image.BILINEAR)
    for radius, k in ((2, 0.8), (8, 1.0)):
        glow = small.filter(ImageFilter.GaussianBlur(radius))
        glow = glow.point(lambda v: min(255, int(v * strength * k)))
        img = ImageChops.screen(img, glow.resize((SIZE, SIZE), Image.BILINEAR))
    return img


def load_font(px):
    for name in ("consolab.ttf", "courbd.ttf", "DejaVuSansMono-Bold.ttf",
                 "Menlo.ttc"):
        try:
            return ImageFont.truetype(name, px)
        except OSError:
            pass
    return ImageFont.load_default()


class Mosaic:
    def __init__(self, cw, ch, painter):
        self.cw, self.ch = cw, ch
        self.cols, self.rows = SIZE // cw, SIZE // ch
        tiles = []
        for i in range(len(RAMP)):
            tile = Image.new("L", (cw * 4, ch * 4), 0)
            painter(ImageDraw.Draw(tile), i, cw * 4, ch * 4)
            tiles.append(np.asarray(tile.resize((cw, ch), Image.LANCZOS),
                                    dtype=np.float32) / 255)
        self.tiles = np.stack(tiles)

    def render(self, img):
        rgb = np.asarray(img.resize((self.cols, self.rows), Image.BOX),
                         dtype=np.float32)
        lum = rgb.max(axis=2) / 255
        idx = np.clip((lum ** 0.8 * len(RAMP)).astype(int), 0, len(RAMP) - 1)
        mask = self.tiles[idx].transpose(0, 2, 1, 3).reshape(
            self.rows * self.ch, self.cols * self.cw)
        color = np.clip(rgb * 1.35, 0, 255)
        color = color.repeat(self.ch, axis=0).repeat(self.cw, axis=1)
        out = Image.fromarray((color * mask[..., None]).astype(np.uint8))
        canvas = Image.new("RGB", (SIZE, SIZE))
        canvas.paste(out, ((SIZE - out.width) // 2, (SIZE - out.height) // 2))
        return canvas


font = load_font(36)
ascii_art = Mosaic(6, 9, lambda d, i, w, h: d.text(
    (w / 2, h / 2), RAMP[i], fill=255, font=font, anchor="mm"))


def dot(d, i, w, h):
    r = (i / (len(RAMP) - 1)) * w * 0.52
    if r > 0:
        d.ellipse((w / 2 - r, h / 2 - r, w / 2 + r, h / 2 + r), fill=255)


dots = Mosaic(6, 6, dot)


def frame(t, mode):
    img = scene(t)
    if mode == 2:
        img = ascii_art.render(img)
    elif mode == 3:
        img = dots.render(img)
    beat = pulse(t)
    img = bloom(img, (0.35 if mode == 1 else 0.75) + 0.45 * beat)

    # เส้นสแกนเปิดภาพช่วงต้น
    scan = int(SIZE * 1.05 * ease((t - 0.2) / 2.2))
    if scan < SIZE:
        d = ImageDraw.Draw(img)
        d.rectangle((0, scan, SIZE, SIZE), fill="black")
        d.line((0, scan, SIZE, scan), fill=(255, 194, 209), width=2)
    return img


def main():
    if sys.platform == "win32":
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)

    root = tk.Tk()
    root.title("Only You In My Heart")
    root.resizable(False, False)
    cv = tk.Canvas(root, width=SIZE, height=SIZE, bg="black",
                   highlightthickness=0)
    cv.pack()
    item = cv.create_image(0, 0, anchor="nw")
    state = {"mode": 2, "t0": time.time(), "img": None}

    def key(e):
        if e.char in ("1", "2", "3"):
            state["mode"] = int(e.char)
        elif e.keysym.lower() == "r":
            state["t0"] = time.time()
        elif e.keysym.lower() == "s":
            name = HERE / f"shot_{int(time.time())}.png"
            state["img"].save(name)
            print("saved", name)

    def draw():
        start = time.time()
        state["img"] = frame(start - state["t0"], state["mode"])
        cv.photo = ImageTk.PhotoImage(state["img"])
        cv.itemconfig(item, image=cv.photo)
        spent = int((time.time() - start) * 1000)
        root.after(max(1, 33 - spent), draw)

    root.bind("<Key>", key)
    draw()
    root.mainloop()


if __name__ == "__main__":
    main()
