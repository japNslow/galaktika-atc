#!/usr/bin/env python3
"""+7 927 384 09-10 — линия почти накрылась: сидит факс и пытается передать.

Собирает реалистичную последовательность из скачанных звуков факса
(/tmp/opencode/fax_*.wav), добавляет шум/треск/обрывы умирающей линии,
паузы, ошибки-бипы и в конце сдаётся.
"""
import pathlib, subprocess, sys, wave
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parent.parent
SR = 8000
SFX = ROOT / "audio" / "sfx"
RUNTIME = ROOT / "runtime" / "var" / "lib" / "asterisk" / "sounds" / "galaktika"
TMP = pathlib.Path("/tmp/opencode")
sys.path.insert(0, str(ROOT / "scripts"))
from make_dying_noise import write_wav, make_tone, sil, band_noise, bitcrush, light_crackle


def to8k(name):
    src = TMP / name
    dst = TMP / name.replace(".wav", "_8k.wav")
    if not dst.exists():
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(src), "-ar", str(SR), "-ac", "1",
                        "-c:a", "pcm_s16le", str(dst)], check=True)
    with wave.open(str(dst), "rb") as w:
        return np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").astype(np.float32) / 32768.0


def fade(x, f=0.02):
    k = min(len(x) // 4, int(f * SR))
    if k > 0:
        x = x.copy(); x[:k] *= np.linspace(0, 1, k); x[-k:] *= np.linspace(1, 0, k)
    return x


def beep_err():
    # три резких бипа ошибки (как отказ факса)
    p = np.concatenate([make_tone(1000, 0.12, 0.7), sil(0.08)])
    return np.concatenate([p, p, p, sil(0.4)])


def main():
    q = to8k("fax_q.wav")
    n = to8k("fax_n.wav")
    x = to8k("fax_x.wav")
    sc = to8k("fax_sc.wav")
    long = to8k("fax_long.wav")

    def norm_seg(s, gain=1.0):
        s = s - np.mean(s)
        m = np.max(np.abs(s)) + 1e-6
        return fade((s / m) * 0.85 * gain).astype(np.float32)

    parts = []
    # линия оживает: гудок-несущая/шум
    parts.append((band_noise(int(1.6 * SR), 1) * 0.15 + make_tone(425, 1.6, 0.12)).astype(np.float32))
    parts.append(norm_seg(q, 0.9))                    # реальный факс-хэндшейк ~15 с
    parts.append(beep_err())
    parts.append(norm_seg(n[: int(17 * SR)], 0.95))   # передача данных
    parts.append((band_noise(int(1.0 * SR), 2) * 0.2).astype(np.float32) + make_tone(1100, 1.0, 0.15))
    parts.append(norm_seg(x, 0.95))                   # ещё попытка
    parts.append(beep_err())
    parts.append(norm_seg(sc, 0.9))                   # скрип факса
    parts.append(norm_seg(long[int(35 * SR): int(50 * SR)], 0.9))
    parts.append(beep_err())
    # финальный обрыв
    parts.append(np.zeros(int(0.4 * SR), dtype=np.float32))

    mix = np.concatenate(parts)
    n_samp = len(mix)
    # умирающая линия: лёгкий шум + треск + редкие провалы
    mix += band_noise(n_samp, 77) * 0.035
    mix = light_crackle(mix, 55, 0.18, 88)
    rng = np.random.default_rng(40910)
    for _ in range(14):
        pos = int(rng.uniform(0.5, n_samp / SR - 0.5) * SR)
        ln = int(rng.uniform(0.03, 0.09) * SR)
        mix[pos:pos + ln] *= 0.1 if rng.random() < 0.6 else 0.4
    mix = bitcrush(mix * 1.05, 6, 2)
    m = np.max(np.abs(mix)) + 1e-6
    mix = (mix * (0.96 / m)).astype(np.float32)
    out = SFX / "fax_40910.wav"
    write_wav(out, mix)
    subprocess.run(["cp", str(out), str(RUNTIME / "fax_40910.wav")], check=True)
    print("fax_40910.wav", round(len(mix) / SR, 1), "s")


if __name__ == "__main__":
    main()
