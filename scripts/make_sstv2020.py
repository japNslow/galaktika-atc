#!/usr/bin/env python3
"""+7 495 120-20-20 — странный номер: реальный SSTV (Martin M1).

Генерирует загадочную простую картинку 320x256 и кодирует её в настоящий
SSTV-сигнал (VIS-заголовок + построчная передача R/G/B, 8 кГц mono 16 бит).
Использует библиотеку pysstv (установлена в /tmp/opencode/pylibs).
"""
import pathlib, sys, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = pathlib.Path(__file__).resolve().parent.parent
SFX = ROOT / "audio" / "sfx"
RUNTIME = ROOT / "runtime" / "var" / "lib" / "asterisk" / "sounds" / "galaktika"
sys.path.insert(0, "/tmp/opencode/pylibs")
from pysstv.color import MartinM1  # noqa: E402

W, H = 320, 256


def make_image():
    rng = np.random.default_rng(2020)
    # небо: тёмный градиент от индиго к болотному
    top = np.array([4, 7, 20], dtype=np.float32)
    bot = np.array([10, 44, 48], dtype=np.float32)
    t = np.linspace(0, 1, H)[:, None, None]
    sky = (top * (1 - t) + bot * t)
    img = Image.fromarray(np.repeat(np.repeat(sky, W, axis=1), 1, axis=2).astype(np.uint8), "RGB")
    draw = ImageDraw.Draw(img)

    # звёзды
    for _ in range(90):
        x = int(rng.integers(0, W)); y = int(rng.integers(0, 170))
        b = int(rng.integers(110, 230))
        draw.point((x, y), fill=(b, b, min(255, b + 20)))
        if rng.random() < 0.12:
            draw.point((min(W - 1, x + 1), y), fill=(90, 110, 130))

    # тусклое гало вокруг луны
    cx, cy = 222, 82
    for r, col in ((62, (16, 34, 42)), (52, (26, 52, 54)), (44, (38, 70, 64))):
        draw.ellipse((cx - r, cy - r, cx + r, cy + r), fill=col)
    # луна с лёгкой тенью-полумесяцем
    draw.ellipse((cx - 30, cy - 30, cx + 30, cy + 30), fill=(226, 233, 196))
    draw.ellipse((cx - 20, cy - 34, cx + 42, cy + 28), fill=(14, 34, 42))
    draw.ellipse((cx - 14, cy - 16, cx + 2, cy), fill=(204, 214, 174))

    # далёкие горы
    draw.polygon([(0, 200), (36, 168), (72, 190), (112, 156), (152, 192),
                  (196, 166), (238, 194), (284, 170), (320, 196), (320, 256), (0, 256)],
                 fill=(6, 14, 20))
    # передний план
    draw.rectangle((0, 212, W, H), fill=(2, 5, 8))

    # радиовышка слева
    tx, base, top_y = 82, 214, 118
    draw.line((tx, base, tx, top_y), fill=(3, 10, 12), width=3)
    for i, yy in enumerate(range(top_y + 12, base - 10, 18)):
        half = 10 + i * 3
        draw.line((tx - half, yy, tx + half, yy), fill=(3, 10, 12), width=2)
        if i < 4:
            draw.line((tx - half, yy, tx + half, yy + 18), fill=(3, 10, 12), width=1)
            draw.line((tx + half, yy, tx - half, yy + 18), fill=(3, 10, 12), width=1)
    draw.ellipse((tx - 3, top_y - 3, tx + 3, top_y + 3), fill=(150, 30, 30))
    # расходящиеся волны сигнала
    for r in (22, 38, 56):
        draw.arc((tx - r, top_y - r + 10, tx + r, top_y + r + 10), 200, 340, fill=(70, 170, 170), width=1)

    # одинокая фигура вглядывается в небо
    fx, fy = 168, 214
    draw.ellipse((fx - 6, fy - 44, fx + 6, fy - 32), fill=(1, 3, 5))      # голова
    draw.polygon([(fx - 9, fy - 32), (fx + 9, fy - 32), (fx + 12, fy), (fx - 12, fy)], fill=(1, 3, 5))
    # два тусклых огонька-глаза
    draw.point((fx - 2, fy - 39), fill=(170, 220, 180))
    draw.point((fx + 2, fy - 39), fill=(170, 220, 180))

    # загадочные надписи
    try:
        font_big = ImageFont.truetype("/usr/share/fonts/TTF/DejaVuSansMono-Bold.ttf", 16)
        font_small = ImageFont.truetype("/usr/share/fonts/TTF/DejaVuSansMono.ttf", 10)
    except Exception:
        font_big = ImageFont.load_default(); font_small = ImageFont.load_default()
    draw.text((12, 12), "UNKNOWN SIGNAL", font=font_big, fill=(150, 205, 190))
    draw.text((12, 32), "OBJEKT 20-20", font=font_small, fill=(95, 145, 140))
    draw.text((232, 232), "20:20", font=font_big, fill=(160, 200, 180))

    img = img.filter(ImageFilter.GaussianBlur(0.35))
    # лёгкое зерно
    arr = np.asarray(img).astype(np.float32)
    arr += rng.normal(0, 4.0, arr.shape)
    arr = np.clip(arr, 0, 255).astype(np.uint8)
    return Image.fromarray(arr, "RGB")


def main():
    img = make_image()
    png = ROOT / "audio" / "sstv_2020.png"
    png.parent.mkdir(parents=True, exist_ok=True)
    img.save(png)
    print("image:", png)

    wav = SFX / "sstv_2020.wav"
    sstv = MartinM1(img, 8000, 16)
    sstv.write_wav(str(wav))
    # нормализуем до -1.5 дБ, без искажений (чтобы реально декодировалось SSTV)
    with wave.open(str(wav), "rb") as w:
        params = w.getparams()
        x = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").astype(np.float32) / 32768.0
    m = np.max(np.abs(x)) + 1e-9
    x = x * (0.84 / m)
    with wave.open(str(wav), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(8000)
        w.writeframes((x * 32767).astype("<i2").tobytes())
    out = RUNTIME / "sstv_2020.wav"
    out.write_bytes(wav.read_bytes())
    print("sstv_2020.wav", round(len(x) / 8000, 2), "s")


if __name__ == "__main__":
    main()
