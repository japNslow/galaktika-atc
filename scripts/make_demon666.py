#!/usr/bin/env python3
"""Номер 666: фонк Last Message + демон, который слушает, орёт «Кто ему звонит?!»
и «Как же это бесит!» и кладёт трубку."""
import pathlib, subprocess, sys, wave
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


def norm(x, level=0.95):
    m_ = np.max(np.abs(x)) + 1e-6
    return (x * (level / m_)).astype(np.float32)


def demonize(v, rate=0.68, seed=666, echo=True):
    """Голос -> жуткий демон, но чёткий: ниже тон, лёгкая модуляция, меньше шума."""
    rng = np.random.default_rng(seed)
    x = v.copy().astype(np.float32)
    # понижаем тон (ресемплинг) — умеренно, чтобы речь оставалась разборчивой
    idx = np.arange(0, len(x) - 1, rate)
    x = np.interp(idx, np.arange(len(x)), x).astype(np.float32)
    n = len(x); t = np.arange(n) / SR
    # лёгкая кольцевая модуляция
    x = x * (0.85 + 0.15 * np.sin(2 * np.pi * 43 * t)).astype(np.float32)
    # едва слышный рык-подложка
    growl = band_noise(n, seed) * 0.07 * (0.5 + 0.5 * np.sign(np.sin(2 * np.pi * 14 * t)))
    x += growl.astype(np.float32)
    # короткое эхо (тише)
    if echo:
        for d, g in ((0.08, 0.18), (0.16, 0.08)):
            k = int(d * SR)
            y = np.zeros_like(x); y[k:] = x[:-k] * g
            x += y
    # мягкий биткраш + перегруз, но голос не жуётся
    x = bitcrush(x * 1.1, bits=6, hold=2)
    x = np.tanh(x * 1.35)
    # компрессия RMS: поднимаем среднюю громкость, чтобы не тонул в фонке
    x = x / (np.max(np.abs(x)) + 1e-6) * 0.9
    x = np.tanh(x * 2.2)
    return norm(x, 0.99)


def make_roar(dur=2.2, seed=13):
    rng = np.random.default_rng(seed)
    n = int(dur * SR); t = np.arange(n) / SR
    env = np.clip(np.minimum(t / 0.15, (dur - t) / 0.4), 0, 1)
    # низкий рёв с формантным фильтром-подобием + скрежет
    f0 = 62 + 22 * np.sin(2 * np.pi * 1.7 * t) + 10 * t
    raw = np.sin(2 * np.pi * np.cumsum(f0) / SR) + 0.5 * np.sin(2 * np.pi * np.cumsum(f0 * 2.01) / SR)
    noise = band_noise(n, seed) * (0.55 + 0.45 * np.sin(2 * np.pi * 9 * t))
    x = (0.7 * raw + 0.8 * noise) * env
    x = np.tanh(x * 1.8)
    x = bitcrush(x, 5, 3)
    # эхо
    for d, g in ((0.12, 0.3), (0.25, 0.18)):
        k = int(d * SR); y = np.zeros_like(x); y[k:] = x[:-k] * g; x += y
    return norm(x, 0.95)


def main():
    PROMPTS_CLEAN.mkdir(parents=True, exist_ok=True)
    lines = [
        ("demon_scream1.wav", "Кто ему звонит?!"),
        ("demon_scream2.wav", "Как же это бесит! Достали!"),
    ]
    for name, text in lines:
        clean = PROMPTS_CLEAN / name
        if clean.exists():
            clean.unlink()
        m.tts(text, clean)
        out = demonize(read_wav(clean), seed=666 + len(text))
        write_wav(PROMPTS / name, out)
        subprocess.run(["cp", str(PROMPTS / name), str(RUNTIME / name)], check=True)
        print(name, round(len(out) / SR, 2), "s")

    roar = make_roar()
    write_wav(SFX / "demon_roar.wav", roar)
    subprocess.run(["cp", str(SFX / "demon_roar.wav"), str(RUNTIME / "demon_roar.wav")], check=True)
    print("demon_roar.wav", round(len(roar) / SR, 2), "s")


if __name__ == "__main__":
    main()
