#!/usr/bin/env python3
"""+7 383 444-44-44: легендарная музыка из лифта + постоянная реклама МТТ.

Музыка: Kevin MacLeod — Local Forecast - Elevator (скачано с SoundCloud).
Голос: женский автоответчик, «Этот номер можно приобрести у МТТ!».
"""
import pathlib, subprocess, sys, wave
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parent.parent
SR = 8000
SFX = ROOT / "audio" / "sfx"
PROMPTS = ROOT / "audio" / "prompts"
RUNTIME = ROOT / "runtime" / "var" / "lib" / "asterisk" / "sounds" / "galaktika"
TMP = pathlib.Path("/tmp/opencode")


def to8k(src, dst):
    if not pathlib.Path(dst).exists():
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(src), "-ar", str(SR), "-ac", "1",
                        "-c:a", "pcm_s16le", str(dst)], check=True)
    with wave.open(str(dst), "rb") as w:
        return np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").astype(np.float32) / 32768.0


def main():
    music = to8k(TMP / "elevator_km.wav", TMP / "elevator_km_8k.wav")
    ad = to8k(PROMPTS / "mtt_ad.wav", TMP / "mtt_ad_8k.wav")
    dur = 60.0
    n = int(dur * SR)
    mix = np.zeros(n, dtype=np.float32)
    # музыка из лифта — начиная с 8-й секунды, зацикливаем на 63 с
    start = int(8 * SR)
    seg = music[start:start + n]
    while len(seg) < n:
        seg = np.concatenate([seg, music])
    seg = seg[:n].copy()
    f = int(0.3 * SR); seg[:f] *= np.linspace(0, 1, f); seg[-f:] *= np.linspace(1, 0, f)
    seg = seg / (np.max(np.abs(seg)) + 1e-6) * 0.45
    mix += seg
    # реклама МТТ — почти без остановки, каждые ~9 секунд
    t = 1.0
    while t < dur - 2.0:
        s = int(t * SR); e = min(n, s + len(ad))
        g = ad[:e - s] / (np.max(np.abs(ad)) + 1e-6) * 0.95
        mix[s:e] += g
        t += 15.0  # реклама с паузой ~7 секунд
    mix = np.tanh(mix * 1.05)
    m = np.max(np.abs(mix)) + 1e-6
    mix = (mix * (0.96 / m)).astype(np.float32)
    out = SFX / "mtt_383.wav"
    with wave.open(str(out), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((mix * 32767).astype("<i2").tobytes())
    subprocess.run(["cp", str(out), str(RUNTIME / "mtt_383.wav")], check=True)
    print("mtt_383.wav", round(len(mix) / SR, 1), "s")


if __name__ == "__main__":
    main()
