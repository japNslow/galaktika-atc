#!/usr/bin/env python3
"""Продолжение сюжета: у мужика садится Panasonic, связь страшно искажается.

Голоса voice5..voice8 с нарастающим искажением, писк низкого заряда,
финальный глитч-обрыв.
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


def norm(x, level=0.95):
    m_ = np.max(np.abs(x)) + 1e-6
    return (x * (level / m_)).astype(np.float32)


def distort_voice(v, level, seed=1):
    """level 1..4 — нарастающее страшное искажение."""
    rng = np.random.default_rng(seed)
    x = v.copy().astype(np.float32)
    n = len(x)
    dur = n / SR

    if level >= 2:
        # лёгкое замедление/понижение тона (трупный голос) через ресемплинг
        rate = 0.93 if level == 2 else (0.86 if level == 3 else 0.78)
        idx = np.arange(0, n - 1, rate)
        x = np.interp(idx, np.arange(n), x).astype(np.float32)
        n = len(x); dur = n / SR

    if level >= 1:
        # телефонная полоса + фоновая грязь
        x = x + band_noise(n, seed + 30) * (0.08 * level)

    if level >= 2:
        # кольцевая модуляция — металлический жуткий тембр
        t = np.arange(n) / SR
        f = 24 if level == 2 else (37 if level == 3 else 58)
        x = x * (0.65 + 0.35 * np.sin(2 * np.pi * f * t)).astype(np.float32)

    if level >= 2:
        # обрывы связи
        drops = int(dur * 1.6 * level)
        for _ in range(drops):
            pos = int(rng.uniform(0.05, max(0.06, dur - 0.12)) * SR)
            ln = int(rng.uniform(0.02, 0.09) * SR)
            x[pos:min(n, pos + ln)] *= 0.0 if rng.random() < 0.7 else 0.15

    if level >= 3:
        # заедания/склейки
        for _ in range(int(dur * 1.5)):
            pos = int(rng.uniform(0.05, max(0.06, dur - 0.2)) * SR)
            ln = int(rng.uniform(0.03, 0.11) * SR)
            seg = x[pos:pos + ln].copy()
            if len(seg) < 20:
                continue
            seg = seg[::-1] if rng.random() < 0.5 else seg
            block = np.tile(seg, int(rng.integers(2, 4)))
            end = min(n, pos + len(block))
            x[pos:end] = block[:end - pos]

    if level >= 1:
        bits = {1: 6, 2: 5, 3: 4, 4: 4}[level]
        hold = {1: 2, 2: 2, 3: 3, 4: 4}[level]
        x = bitcrush(x * 1.1, bits=bits, hold=hold)

    if level >= 3:
        # резкие цифровые всплески
        for _ in range(int(dur * 2.2)):
            pos = int(rng.uniform(0.03, max(0.04, dur - 0.1)) * SR)
            ln = int(rng.uniform(0.006, 0.04) * SR)
            end = min(n, pos + ln)
            x[pos:end] += band_noise(end - pos, seed + pos) * rng.uniform(0.3, 0.75)

    if level >= 4:
        # финальное умирание: провалы в 0 по 80-160 мс, «октавный» дабл
        x2 = np.interp(np.arange(0, n - 1, 0.5), np.arange(n), x).astype(np.float32)
        x = 0.6 * x + 0.4 * x2[:n]
        for _ in range(5):
            pos = int(rng.uniform(0.05, max(0.06, dur - 0.2)) * SR)
            ln = int(rng.uniform(0.05, 0.14) * SR)
            x[pos:min(n, pos + ln)] *= 0.05

    x = np.tanh(x * 1.5)
    return norm(x, 0.95)


def low_battery_beep(seed=1):
    """Писк разряжающегося Panasonic: три резких писка ~2.6 кГц."""
    parts = []
    for _ in range(3):
        d = 0.09
        t = np.arange(int(d * SR)) / SR
        b = np.sin(2 * np.pi * 2650 * t).astype(np.float32) * 0.7
        e = int(0.005 * SR)
        b[:e] *= np.linspace(0, 1, e); b[-e:] *= np.linspace(1, 0, e)
        parts.append(b)
        parts.append(np.zeros(int(0.12 * SR), dtype=np.float32))
    x = np.concatenate(parts)
    x = x + band_noise(len(x), seed) * 0.05
    return norm(x, 0.9)


def final_glitch(seed=7, dur=3.2):
    """Очень жёсткий страшный обрыв звонка: визг, треск, срезы, битые сэмплы."""
    rng = np.random.default_rng(seed)
    n = int(dur * SR); t = np.arange(n) / SR
    f = 2400 * np.exp(-t * 0.7) + 90
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * 0.45
    x += np.sign(np.sin(2 * np.pi * (425 + 300 * np.sin(2 * np.pi * 2.1 * t)) * t)) * 0.2
    gate = (np.sign(np.sin(2 * np.pi * 23 * t)) + 1) / 2
    x += band_noise(n, seed) * 0.6 * gate
    # рваные цифровые срезы: случайные куски заменяются шумом/тишиной/реверсом
    for _ in range(70):
        pos = int(rng.uniform(0, dur - 0.09) * SR); ln = int(rng.uniform(0.006, 0.06) * SR)
        kind = rng.integers(0, 4)
        if kind == 0:
            x[pos:pos + ln] *= 0.0
        elif kind == 1:
            x[pos:pos + ln] = -x[pos:pos + ln]
        elif kind == 2:
            x[pos:pos + ln] += rng.standard_normal(ln).astype(np.float32) * rng.uniform(0.5, 1.2)
        else:
            seg = x[pos:pos + ln].copy(); x[pos:pos + ln] = np.tile(seg, 2)[:len(seg)]
    # заедания (повтор кусков)
    for _ in range(18):
        pos = int(rng.uniform(0, dur - 0.25) * SR); ln = int(rng.uniform(0.03, 0.09) * SR)
        block = np.tile(x[pos:pos + ln], int(rng.integers(2, 5)))
        end = min(n, pos + len(block))
        x[pos:end] = block[:end - pos]
    # жёсткие провалы
    for _ in range(10):
        s = int(rng.uniform(0, dur - 0.2) * SR); l = int(rng.uniform(0.03, 0.11) * SR)
        x[s:s + l] *= 0.02
    # биткраш 3 бита + перегруз + кольцевая модуляция
    x = x * (0.55 + 0.45 * np.sin(2 * np.pi * 47 * t)).astype(np.float32)
    x = bitcrush(x, 3, 4)
    return norm(np.tanh(x * 1.9), 0.97)


def main():
    lines = [
        ("myaso_voice5.wav", "Алло?.. Ты ещё здесь?.. Что-то связь совсем барахлит...", 1, 51),
        ("myaso_voice6.wav", "Слушай... у меня трубка садится... Ты меня слышишь?.. Слышишь, нет?..", 2, 52),
        ("myaso_voice7.wav", "Приходи... в третий цех... только не звони больше... не звони...", 3, 53),
        ("myaso_voice8.wav", "Я тебе сказал... не звони сюда... никогда... я найду тебя...", 4, 54),
    ]
    for name, text, level, seed in lines:
        clean = PROMPTS_CLEAN / name
        if clean.exists():
            clean.unlink()
        m.tts(text, clean)
        v = read_wav(clean)
        out = distort_voice(v, level, seed)
        write_wav(PROMPTS / name, out)
        subprocess.run(["cp", str(PROMPTS / name), str(RUNTIME / name)], check=True)
        print(name, round(len(out) / SR, 2), "s level", level)

    for name, arr in (("myaso_lowbat.wav", low_battery_beep()), ("myaso_glitch.wav", final_glitch())):
        write_wav(SFX / name, arr)
        subprocess.run(["cp", str(SFX / name), str(RUNTIME / name)], check=True)
        print(name, round(len(arr) / SR, 2), "s")


if __name__ == "__main__":
    main()
