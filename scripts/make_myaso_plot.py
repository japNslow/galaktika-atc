#!/usr/bin/env python3
"""Продолжение сюжета заброшенного мясокомбината (+7 923 150-90-81).

Голоса (прокуренный мужик, линия Panasonic):
  myaso_voice1.wav — «Алё?.. Кто звонит?»
  myaso_voice2.wav — «Эй... Ты кто такой? Чего молчишь?»
  myaso_voice3.wav — «Сюда уже давно никто не звонит... Ты откуда, а?»
  myaso_voice4.wav — «Слышь, не звони сюда больше. Понял? Не звони, я сказал!»
Фоновые звуки:
  myaso_clang.wav  — далёкий металлический удар с эхом
  myaso_creak.wav  — скрип двери/крюка
  myaso_grinder.wav — рычание старого мясорубочного станка
  myaso_steps.wav  — тяжёлые шаги по бетону с эхом
"""
import pathlib, subprocess, sys, time
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parent.parent
SR = 8000
SFX = ROOT / "audio" / "sfx"
PROMPTS = ROOT / "audio" / "prompts"
PROMPTS_CLEAN = ROOT / "audio" / "prompts_clean"
RUNTIME = ROOT / "runtime" / "var" / "lib" / "asterisk" / "sounds" / "galaktika"

sys.path.insert(0, str(ROOT / "scripts"))
from make_dying_noise import read_wav, write_wav, band_noise, bitcrush
import make_myaso as m


def norm(x, level=0.9):
    m_ = np.max(np.abs(x)) + 1e-6
    return (x * (level / m_)).astype(np.float32)


def voice(name, text):
    clean = PROMPTS_CLEAN / name
    if clean.exists():
        clean.unlink()
    m.tts(text, clean)
    v = read_wav(clean)
    v = v + band_noise(len(v), 9) * 0.05
    v = np.tanh(v * 1.15)
    out = norm(v, 0.92)
    write_wav(PROMPTS / name, out)
    subprocess.run(["cp", str(PROMPTS / name), str(RUNTIME / name)], check=True)
    print(name, round(len(out) / SR, 2), "s")


def clang(seed=12):
    rng = np.random.default_rng(seed)
    dur = 1.8; n = int(dur * SR); x = np.zeros(n, dtype=np.float32)
    tt = np.arange(int(0.5 * SR)) / SR
    hit = (np.sin(2 * np.pi * 180 * tt) * np.exp(-tt * 16) * 0.5
           + np.sin(2 * np.pi * 410 * tt + 0.3) * np.exp(-tt * 22) * 0.4
           + np.sin(2 * np.pi * 730 * tt) * np.exp(-tt * 30) * 0.25
           + rng.standard_normal(int(0.5 * SR)).astype(np.float32) * np.exp(-tt * 35) * 0.4)
    x[:len(hit)] += hit.astype(np.float32)
    for d, g in ((0.22, 0.45), (0.48, 0.25), (0.78, 0.12)):
        s = int(d * SR)
        x[s:s + len(hit)] += hit.astype(np.float32) * g
    return norm(np.tanh(x * 1.1), 0.8)


def creak(seed=13):
    rng = np.random.default_rng(seed)
    dur = 1.4; n = int(dur * SR); t = np.arange(n) / SR
    f = 190 + 130 * np.sin(2 * np.pi * 0.6 * t) + 40 * t
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * (0.5 + 0.5 * np.sin(2 * np.pi * 7 * t))
    x *= np.sin(np.pi * t / dur) ** 0.6
    x += band_noise(n, seed) * 0.08
    return norm(np.tanh(x * 1.2) * 0.6, 0.55)


def grinder(seed=14):
    rng = np.random.default_rng(seed)
    dur = 2.2; n = int(dur * SR); t = np.arange(n) / SR
    # низкий рёв мотора + металлический визг
    raw = np.sin(2 * np.pi * 62 * t) + 0.5 * np.sin(2 * np.pi * 124 * t + 0.5)
    saw = 2 * ((t * 97) % 1.0) - 1
    x = 0.6 * raw + 0.3 * saw * (0.6 + 0.4 * np.sin(2 * np.pi * 3 * t))
    x += 0.25 * np.sin(2 * np.pi * (900 + 120 * np.sin(2 * np.pi * 1.3 * t)) * t)
    x += band_noise(n, seed) * 0.25 * (0.5 + 0.5 * np.sin(2 * np.pi * 2 * t))
    x *= np.clip(np.minimum(t / 0.25, (dur - t) / 0.4), 0, 1)
    return norm(np.tanh(x * 1.3), 0.7)


def steps(seed=15):
    rng = np.random.default_rng(seed)
    dur = 2.8; n = int(dur * SR); x = np.zeros(n, dtype=np.float32)
    pos = 0.15
    i = 0
    while pos < dur - 0.3:
        ln = int(0.22 * SR); tt = np.arange(ln) / SR
        amp = 0.5 + 0.03 * i
        step = (np.sin(2 * np.pi * (75 - 20 * tt / 0.22) * tt) * np.exp(-tt * 18) * amp
                + rng.standard_normal(ln).astype(np.float32) * np.exp(-tt * 35) * 0.35)
        s = int(pos * SR); e = min(n, s + ln)
        x[s:e] += step[:e - s].astype(np.float32)
        # эхо в пустом цеху
        for d, g in ((0.19, 0.35), (0.42, 0.18)):
            s2 = s + int(d * SR); e2 = min(n, s2 + ln)
            if e2 > s2:
                x[s2:e2] += step[:e2 - s2].astype(np.float32) * g
        pos += 0.48 + rng.uniform(-0.02, 0.02) if i < 2 else 0.72
        i += 1
    return norm(np.tanh(x * 1.1), 0.8)


def main():
    voice("myaso_voice1.wav", "Алё?.. Кто звонит?")
    voice("myaso_voice2.wav", "Эй... Ты кто такой? Чего молчишь?")
    voice("myaso_voice3.wav", "Сюда уже давно никто не звонит... Ты откуда, а?")
    voice("myaso_voice4.wav", "Слышь, не звони сюда больше. Понял? Не звони, я сказал!")
    write_wav(SFX / "myaso_clang.wav", clang())
    write_wav(SFX / "myaso_creak.wav", creak())
    write_wav(SFX / "myaso_grinder.wav", grinder())
    write_wav(SFX / "myaso_steps.wav", steps())
    for f in ("myaso_clang.wav", "myaso_creak.wav", "myaso_grinder.wav", "myaso_steps.wav"):
        subprocess.run(["cp", str(SFX / f), str(RUNTIME / f)], check=True)
        print(f, "ok")


if __name__ == "__main__":
    main()
