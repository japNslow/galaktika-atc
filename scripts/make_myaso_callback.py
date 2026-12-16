#!/usr/bin/env python3
"""Обратный звонок с мясокомбината: мужик зарядил Panasonic и перезванивает."""
import pathlib, subprocess, sys
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parent.parent
SR = 8000
PROMPTS = ROOT / "audio" / "prompts"
PROMPTS_CLEAN = ROOT / "audio" / "prompts_clean"
RUNTIME = ROOT / "runtime" / "var" / "lib" / "asterisk" / "sounds" / "galaktika"
sys.path.insert(0, str(ROOT / "scripts"))
from make_dying_noise import read_wav, write_wav, band_noise
import make_myaso as m


def norm(x, level=0.95):
    m_ = np.max(np.abs(x)) + 1e-6
    return (x * (level / m_)).astype(np.float32)


def main():
    lines = [
        ("myaso_cb1.wav", "Алё?.. Это я, с мясокомбината. Зарядил вот трубку, пока она не сдохла. Ты мне звонил?"),
        ("myaso_cb2.wav", "Что молчишь?.. Говори, зачем звонил, а?"),
        ("myaso_cb3.wav", "Ладно. Если что — я сам тебе перезвоню. И это... не звони сюда больше. Понял?"),
    ]
    for name, text in lines:
        clean = PROMPTS_CLEAN / name
        if clean.exists():
            clean.unlink()
        m.tts(text, clean)
        v = read_wav(clean)
        v = v + band_noise(len(v), 11) * 0.035
        v = np.tanh(v * 1.15)
        out = norm(v, 0.93)
        write_wav(PROMPTS / name, out)
        subprocess.run(["cp", str(PROMPTS / name), str(RUNTIME / name)], check=True)
        print(name, round(len(out) / SR, 2), "s")


if __name__ == "__main__":
    main()
