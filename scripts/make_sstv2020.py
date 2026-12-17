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
    # минимализм: почти чёрный фон и огромный светлый восклицательный знак
    S = 4
    Wb, Hb = W * S, H * S
    img = Image.new("RGB", (Wb, Hb), (4, 6, 8))
    draw = ImageDraw.Draw(img)
    ex = (232, 230, 220)
    # вертикальная часть знака (чуть сужается книзу)
    draw.polygon([(132 * S, 28 * S), (188 * S, 28 * S), (176 * S, 162 * S), (144 * S, 162 * S)], fill=ex)
    # точка
    draw.ellipse((134 * S, 184 * S, 186 * S, 236 * S), fill=ex)
    img = img.resize((W, H), Image.LANCZOS)
    return img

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
