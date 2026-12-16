#!/usr/bin/env python3
"""+7 495 491-67-12 — Московская Служба Отказа.

Прокуренный голос, без мата и без глюков: номер не хочет говорить,
отказывает и сбрасывает.
"""
import pathlib, subprocess, sys
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parent.parent
SR = 8000
PROMPTS = ROOT / "audio" / "prompts"
PROMPTS_CLEAN = ROOT / "audio" / "prompts_clean"
RUNTIME = ROOT / "runtime" / "var" / "lib" / "asterisk" / "sounds" / "galaktika"
sys.path.insert(0, str(ROOT / "scripts"))
from make_dying_noise import read_wav, write_wav
import make_myaso as m


def norm(x, level=0.93):
    m_ = np.max(np.abs(x)) + 1e-6
    return (x * (level / m_)).astype(np.float32)


def main():
    lines = [
        ("otkaz_1.wav", "Здравствуйте. Это Московская служба отказа. Номер, на который вы звоните, не хочет с вами разговаривать. Он отказывается."),
        ("otkaz_2.wav", "Пожалуйста, больше сюда не звоните. Это окончательный отказ. До свидания."),
    ]
    for name, text in lines:
        clean = PROMPTS_CLEAN / name
        if clean.exists():
            clean.unlink()
        m.tts(text, clean)
        v = read_wav(clean)
        v = np.tanh(v * 1.1)
        out = norm(v, 0.93)
        write_wav(PROMPTS / name, out)
        subprocess.run(["cp", str(PROMPTS / name), str(RUNTIME / name)], check=True)
        print(name, round(len(out) / SR, 2), "s")


if __name__ == "__main__":
    main()
