#!/usr/bin/env python3
"""+7 495 183-18-90 — факс без dial-up: 6 секунд циклично повторяет звук и молча сбрасывает.

Берём громкий кусок факса без dial-up (fax_nodialup.wav), делаем из него
1.5-секундный цикл и повторяем 4 раза (итого ровно 6 секунд). В конце — тишина
и Hangup без clunk/бипов.
"""
import pathlib, shutil, wave
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parent.parent
SR = 8000
SFX = ROOT / "audio" / "sfx"
RUNTIME = ROOT / "runtime" / "var" / "lib" / "asterisk" / "sounds" / "galaktika"


def main():
    with wave.open(str(SFX / "fax_nodialup.wav"), "rb") as w:
        x = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").astype(np.float32) / 32768.0
    loop = x[: int(1.5 * SR)].copy()
    # выравниваем края цикла без плавных фейдов (просто нормировка)
    loop = loop / (np.max(np.abs(loop)) + 1e-9) * 0.95
    y = np.tile(loop, 4)  # 6.0 секунд
    out = SFX / "fax_1831890.wav"
    with wave.open(str(out), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((np.clip(y, -1, 1) * 32767).astype("<i2").tobytes())
    shutil.copy(out, RUNTIME / "fax_1831890.wav")
    print("fax_1831890.wav", round(len(y) / SR, 2), "s")


if __name__ == "__main__":
    main()
