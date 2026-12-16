#!/usr/bin/env python3
"""«Умирающая АТС» v3: реалистичнее и легче, но с жёсткими цифровыми артефактами.

Голос: bitcrush 6 бит, редкие обрывы 20-70 мс, пачки треска, отдельные щелчки,
мягкий перегруз. Без плавного гула/шипения.

SFX:
  crackle.wav       — 2.4 с рваного треска в начале звонка
  glitch.wav        — 0.9 с прерывистого зуммера
  ringback.wav      — КПВ: 425 Гц 1с + 4с пауза, 2 цикла = 10с (громко, чисто)
  busy_two.wav      — «занято» пип-пип-пип: 425 Гц 0.35с / пауза 0.35с ×3
  busytone_long.wav — 10с непрерывного 425 Гц
  hangup_fast.wav   — писк 1400 Гц 120мс + буп 425 Гц 180мс
  hangup_droop.wav  — 520→410 Гц
  clunk.wav         — щелчок отбоя
"""
import numpy as np, pathlib, subprocess, wave

SR = 8000
ROOT = pathlib.Path(__file__).resolve().parent.parent
CLEAN = ROOT / "audio" / "prompts_clean"
OUT = ROOT / "audio" / "prompts"
SFX_CLEAN = ROOT / "audio" / "sfx_clean"
SFX = ROOT / "audio" / "sfx"
RUNTIME = ROOT / "runtime" / "var" / "lib" / "asterisk" / "sounds" / "galaktika"


def read_wav(path):
    with wave.open(str(path), "rb") as w:
        return np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").astype(np.float32) / 32768.0


def write_wav(path, x):
    x = np.clip(x, -1, 1)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((x * 32767).astype("<i2").tobytes())


def band_noise(n, seed=0):
    rng = np.random.default_rng(seed)
    w = rng.standard_normal(n).astype(np.float32)
    hi = np.convolve(w, np.ones(3) / 3, mode="same")
    lo = np.convolve(w, np.ones(40) / 40, mode="same")
    return (hi - lo).astype(np.float32)


def bitcrush(x, bits=6, hold=2):
    levels = 2 ** (bits - 1)
    q = np.round(x * levels) / levels
    if hold > 1:
        idx = (np.arange(len(q)) // hold) * hold
        q = q[np.clip(idx, 0, len(q) - 1)]
    return q.astype(np.float32)


def hard_limit(x, gain=1.0, level=0.97):
    x = np.tanh(x * gain) * 1.1
    m = np.max(np.abs(x))
    if m > level:
        x = x * (level / m)
    return x.astype(np.float32)


def degrade(voice, strength=0.8, seed=1):
    """Реалистичная уставшая линия: чистый голос + лёгкий шум, редкие щелчки,
    короткие обрывы. Без каши и сильных искажений."""
    rng = np.random.default_rng(seed)
    x = voice.copy()
    n = len(x); dur = n / SR
    # лёгкий фоновый шум линии (едва слышный)
    noise = band_noise(n, seed + 50)
    mod = 0.6 + 0.4 * np.sin(2 * np.pi * 0.5 * np.arange(n) / SR)
    x += noise * 0.06 * strength * mod
    # редкие обрывы по 30-60 мс (2-4 на промпт)
    for _ in range(max(1, int(dur * 0.12))):
        pos = int(rng.uniform(0.6, max(0.7, dur - 0.5)) * SR)
        ln = int(rng.uniform(0.03, 0.06) * SR)
        x[pos:min(n, pos + ln)] *= 0.1
    # редкие пачки треска
    for _ in range(max(2, int(dur * 0.45))):
        pos = int(rng.uniform(0.2, max(0.3, dur - 0.3)) * SR)
        ln = int(rng.uniform(0.02, 0.05) * SR)
        end = min(n, pos + ln)
        burst = band_noise(end - pos, seed + pos) * rng.uniform(0.15, 0.35)
        x[pos:end] += burst
    # редкие щелчки
    for _ in range(max(2, int(dur * 0.35))):
        pos = int(rng.uniform(0.1, max(0.2, dur - 0.1)) * SR)
        ln = int(rng.uniform(0.002, 0.006) * SR)
        end = min(n, pos + ln)
        x[pos:end] += rng.standard_normal(end - pos).astype(np.float32) * np.linspace(1.0, 0.2, end - pos).astype(np.float32) * 0.6
    # нормализация по громкости (голос не должен быть тихим)
    x = np.tanh(x * 1.9)
    m = np.max(np.abs(x)) + 1e-6
    x = x * (0.95 / m)
    return x.astype(np.float32)


def make_tone(freq, d, vol=0.85, edge=0.004):
    n = int(d * SR); t = np.arange(n) / SR
    x = np.sin(2 * np.pi * freq * t).astype(np.float32) * vol
    e = int(edge * SR)
    if e > 0 and n > 2 * e:
        x[:e] *= np.linspace(0, 1, e); x[-e:] *= np.linspace(1, 0, e)
    return x


def sil(d):
    return np.zeros(int(d * SR), dtype=np.float32)


def light_crackle(x, count=18, amp=0.22, seed=99):
    """Немного треска поверх тона, не убивая гудок."""
    rng = np.random.default_rng(seed)
    n = len(x)
    dmask = np.abs(x) > 0.05  # щёлкаем только пока играет тон
    for _ in range(count):
        pos = int(rng.uniform(0, max(0.01, n / SR - 0.05)) * SR)
        ln = int(rng.uniform(0.003, 0.015) * SR)
        end = min(n, pos + ln)
        if end <= pos:
            continue
        burst = rng.standard_normal(end - pos).astype(np.float32) * amp
        x[pos:end] += burst * dmask[pos:end]
    return x


def make_ringback():
    """КПВ: 425 Гц 1.0с + 4.0с пауза, два цикла = 10с."""
    cyc = np.concatenate([make_tone(425, 1.0, 0.85), sil(4.0)])
    x = np.concatenate([cyc, cyc])
    return light_crackle(x, 10, 0.05, 5).astype(np.float32)


def make_busy_two():
    """«Занято»: пип-пип — два коротких гудка 425 Гц 0.35с, пауза 0.35с."""
    x = np.concatenate([make_tone(425, 0.35, 0.85), sil(0.35), make_tone(425, 0.35, 0.85), sil(0.3)])
    return light_crackle(x, 6, 0.05, 7).astype(np.float32)


def make_crackle(dur=2.4, seed=7):
    rng = np.random.default_rng(seed)
    n = int(dur * SR)
    x = np.zeros(n, dtype=np.float32)
    t = 0.0
    while t < dur - 0.05:
        ln = rng.uniform(0.02, 0.12)
        cnt = int(ln * SR)
        seg = band_noise(cnt, seed + int(t * 100)) * rng.uniform(0.35, 0.8)
        seg *= (rng.random(cnt) > 0.4)
        pos = int(t * SR)
        x[pos:pos + min(cnt, n - pos)] += seg[:min(cnt, n - pos)]
        t += ln + rng.uniform(0.02, 0.12)
    for _ in range(45):
        pos = int(rng.uniform(0, dur - 0.02) * SR)
        ln = int(rng.uniform(0.001, 0.006) * SR)
        x[pos:pos + ln] += rng.standard_normal(ln).astype(np.float32) * rng.uniform(0.5, 1.1)
    for _ in range(5):
        s = int(rng.uniform(0.05, dur - 0.12) * SR); l = int(rng.uniform(0.02, 0.06) * SR)
        x[s:s + l] = 0
    return hard_limit(bitcrush(x, 6, 2), 1.15)


def make_glitch(dur=0.9, seed=11):
    rng = np.random.default_rng(seed)
    n = int(dur * SR); t = np.arange(n) / SR
    sq = np.sign(np.sin(2 * np.pi * 425 * t)) * 0.3 + np.sign(np.sin(2 * np.pi * 173 * t)) * 0.15
    gate = (np.sin(2 * np.pi * 13 * t) > 0.0).astype(np.float32)
    x = sq * gate
    for _ in range(10):
        pos = int(rng.uniform(0, dur - 0.04) * SR); ln = int(rng.uniform(0.008, 0.03) * SR)
        x[pos:pos + ln] = band_noise(ln, seed + pos) * rng.uniform(0.4, 0.9)
    for _ in range(4):
        s = int(rng.uniform(0, dur - 0.05) * SR); l = int(rng.uniform(0.008, 0.03) * SR)
        x[s:s + l] = 0
    return hard_limit(bitcrush(x, 5, 2), 1.0)


def main():
    CLEAN.mkdir(parents=True, exist_ok=True)
    for p in OUT.glob("*.wav"):
        if not (CLEAN / p.name).exists():
            subprocess.run(["cp", str(p), str(CLEAN / p.name)], check=True)
    for name in sorted(CLEAN.glob("*.wav")):
        v = read_wav(name)
        strength = 0.9 if name.stem in ("welcome", "menu_1", "menu_2", "menu_3") else 0.75
        out = degrade(v, strength=strength, seed=(sum(ord(c) for c in name.stem) % 900) + 1)
        write_wav(OUT / name.name, out)
        subprocess.run(["cp", str(OUT / name.name), str(RUNTIME / name.name)], check=True)
        print("prompt", name.name, "ok")

    def save(name, x):
        write_wav(SFX / name, x)
        subprocess.run(["cp", str(SFX / name), str(RUNTIME / name)], check=True)
        print("sfx", name, "ok")

    save("crackle.wav", make_crackle())
    save("glitch.wav", make_glitch())
    save("ringback.wav", make_ringback())
    save("busy_two.wav", make_busy_two())
    save("busytone_long.wav", hard_limit(light_crackle(make_tone(425, 10.0, 0.85), 40, 0.1, 8), 1.0).astype(np.float32))
    hf = np.concatenate([make_tone(1400, 0.12, 0.8), sil(0.1), make_tone(425, 0.18, 0.8)])
    save("hangup_fast.wav", hard_limit(bitcrush(light_crackle(hf, 6, 0.06, 3), 6, 2), 1.0).astype(np.float32))
    hd = np.concatenate([make_tone(520, 0.12, 0.8), make_tone(410, 0.12, 0.8)])
    save("hangup_droop.wav", hard_limit(light_crackle(hd, 5, 0.06, 4), 1.0).astype(np.float32))
    rng = np.random.default_rng(9)
    ln = int(0.09 * SR)
    cl = rng.standard_normal(ln).astype(np.float32) * np.exp(-np.linspace(0, 8, ln)).astype(np.float32)
    save("clunk.wav", hard_limit(cl, 1.5))
    save("scary_5s.wav", make_scary())
    print("done")




def make_scary(dur=5.0, seed=666):
    """5 секунд «страшных» звуков: вой, скрежет, сбои, обрывы, битые тоны."""
    rng = np.random.default_rng(seed)
    n = int(dur * SR); t = np.arange(n) / SR
    x = np.zeros(n, dtype=np.float32)
    # 1. низкий воющий гул с вибрацией (60-90 Гц)
    f_low = 55 + 25 * np.sin(2 * np.pi * 0.7 * t)
    x += 0.35 * np.sin(2 * np.pi * np.cumsum(f_low) / SR)
    # 2. леденящий свист с падающей частотой
    f_sweep = np.linspace(1800, 420, n)
    x += 0.22 * np.sin(2 * np.pi * np.cumsum(f_sweep) / SR) * (0.5 + 0.5 * np.sin(2 * np.pi * 3 * t))
    # 3. скрежет: пилообразные тоны с LFO
    saw = 2 * ((t * 311) % 1.0) - 1
    x += 0.18 * saw * (np.sin(2 * np.pi * 5.5 * t) > 0)
    # 4. рваные всплески статики/помех
    for _ in range(28):
        pos = int(rng.uniform(0, dur - 0.12) * SR)
        ln = int(rng.uniform(0.02, 0.12) * SR)
        end = min(n, pos + ln)
        seg = band_noise(end - pos, int(pos)) * rng.uniform(0.5, 1.2)
        seg *= (rng.random(end - pos) > 0.35)
        x[pos:end] += seg
    # 5. злые цифровые глитчи (стуттер)
    for _ in range(18):
        pos = int(rng.uniform(0, dur - 0.08) * SR); ln = int(rng.uniform(0.015, 0.06) * SR)
        x[pos:pos + ln] = rng.choice([-1.0, 1.0]) * rng.uniform(0.3, 0.9) * (rng.random(ln) > 0.5)
    # 6. резкие падения/обрывы (тишина посреди хаоса)
    for _ in range(7):
        s = int(rng.uniform(0, dur - 0.15) * SR); l = int(rng.uniform(0.04, 0.12) * SR)
        x[s:s + l] *= 0.05
    # 7. биткраш и перегруз
    x = bitcrush(x, bits=5, hold=3)
    x = np.tanh(x * 1.7)
    m = np.max(np.abs(x)) + 1e-6
    return (x * (0.97 / m)).astype(np.float32)


if __name__ == "__main__":
    main()
