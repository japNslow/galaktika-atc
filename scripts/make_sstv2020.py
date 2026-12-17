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
    # фон: почти чёрный с холодным гулким свечением в центре
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    dist = np.sqrt((xx - W / 2) ** 2 + (yy - H / 2) ** 2) / 150.0
    glow = np.clip(1.0 - dist, 0, 1) ** 2
    bg = np.zeros((H, W, 3), dtype=np.float32)
    bg[..., 0] = 3 + glow * 8
    bg[..., 1] = 6 + glow * 38
    bg[..., 2] = 10 + glow * 46
    img = Image.fromarray(np.clip(bg, 0, 255).astype(np.uint8), "RGB")
    draw = ImageDraw.Draw(img)

    # звёзды-помехи
    for _ in range(70):
        x = int(rng.integers(0, W)); y = int(rng.integers(0, H))
        b = int(rng.integers(70, 170))
        draw.point((x, y), fill=(b, min(255, b + 15), min(255, b + 25)))

    # тонкое разорванное кольцо-предупреждение вокруг знака
    ring = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    rd = ImageDraw.Draw(ring)
    box = (38, 14, 282, 244)
    for a0, a1 in ((205, 250), (280, 320), (350, 390), (425, 460), (500, 535)):
        rd.arc(box, a0, a1, fill=(70, 155, 150, 150), width=2)
    img = Image.alpha_composite(img.convert("RGBA"), ring).convert("RGB")

    # ОГРОМНЫЙ ВОСКЛИЦАТЕЛЬНЫЙ ЗНАК: свечение + тело
    glow_layer = Image.new("L", (W, H), 0)
    gd = ImageDraw.Draw(glow_layer)
    gd.polygon([(131, 22), (189, 22), (174, 162), (146, 162)], fill=255)
    gd.ellipse((128, 176, 192, 240), fill=255)
    glow_blur = glow_layer.filter(ImageFilter.GaussianBlur(10))
    base = np.asarray(img).astype(np.float32)
    gl = np.asarray(glow_blur).astype(np.float32) / 255.0
    base += gl[..., None] * np.array([40, 130, 120], dtype=np.float32)
    img = Image.fromarray(np.clip(base, 0, 255).astype(np.uint8), "RGB")
    draw = ImageDraw.Draw(img)

    # сам знак — костяной, чуть потемневший по краям
    draw.polygon([(136, 24), (184, 24), (171, 156), (149, 156)], fill=(230, 224, 186))
    draw.rectangle((149, 156, 171, 164), fill=(212, 206, 168))
    draw.ellipse((138, 180, 182, 224), fill=(230, 224, 186))
    # внутренняя тень для объёма
    draw.polygon([(168, 26), (184, 24), (171, 156), (163, 156)], fill=(198, 194, 158))
    draw.ellipse((166, 182, 182, 222), fill=(198, 194, 158))

    try:
        font_tiny = ImageFont.truetype("/usr/share/fonts/TTF/DejaVuSansMono.ttf", 10)
    except Exception:
        font_tiny = ImageFont.load_default()
    draw.text((14, 8), "UNKNOWN SIGNAL", font=font_tiny, fill=(120, 180, 165))
    draw.text((14, 22), "OBJEKT 20-20", font=font_tiny, fill=(80, 125, 120))
    draw.text((262, 236), "20:20", font=font_tiny, fill=(140, 185, 170))

    img = img.filter(ImageFilter.GaussianBlur(0.3))
    arr = np.asarray(img).astype(np.float32)
    arr += rng.normal(0, 3.5, arr.shape)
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
