#!/usr/bin/env python3
"""Статические английские фразы для +7 495 120-20-20: занято и подготовка файла."""
import pathlib, sys, wave, numpy as np

ROOT = pathlib.Path(__file__).resolve().parent.parent
SFX = ROOT / "audio" / "sfx"
PROMPTS = ROOT / "audio" / "prompts"
RUNTIME = ROOT / "runtime" / "var" / "lib" / "asterisk" / "sounds" / "galaktika"
sys.path.insert(0, str(ROOT / "scripts"))
from sstv_2020_tts import tts  # noqa: E402

SR = 8000


def readwav(p):
    with wave.open(str(p), "rb") as w:
        return np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").astype(np.float32) / 32768.0


def writewav(p, x):
    x = np.clip(x, -1, 1)
    with wave.open(str(p), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((x * 32767).astype("<i2").tobytes())


def busy_tone():
    t = np.arange(int(0.35 * SR)) / SR
    tone = 0.32 * (np.sin(2 * np.pi * 480 * t) + np.sin(2 * np.pi * 620 * t))
    gap = np.zeros(int(0.35 * SR), dtype=np.float32)
    cyc = np.concatenate([tone.astype(np.float32), gap])
    return np.concatenate([cyc, cyc, cyc, np.zeros(int(0.2 * SR), dtype=np.float32)])


def main():
    busy_v = PROMPTS / "sstv_busy_voice.wav"
    tts("The line is busy. Please try again later.", str(busy_v))
    x = np.concatenate([readwav(busy_v), busy_tone()])
    x = x / (np.max(np.abs(x)) + 1e-9) * 0.9
    busy = SFX / "sstv_busy.wav"
    writewav(busy, x)
    (RUNTIME / "sstv_busy.wav").write_bytes(busy.read_bytes())
    print("sstv_busy.wav", round(len(x) / SR, 2), "s")

    prep = PROMPTS / "sstv_prepare.wav"
    tts("Connection established. Please stand by. Preparing audio file.", str(prep))
    (RUNTIME / "sstv_prepare.wav").write_bytes(prep.read_bytes())
    print("sstv_prepare.wav", round(len(readwav(prep)) / SR, 2), "s")


if __name__ == "__main__":
    main()
