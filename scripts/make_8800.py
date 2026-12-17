#!/usr/bin/env python3
"""8 800 555-15-05 — непонятно чей номер.

Сначала сигнализация GSM-шлюза (как в «Дельтаран»), потом старый Panasonic.
Источники скачаны через yt-dlp в /tmp/opencode:
  gsm_alarm.wav — Wireless GSM home alarm (Alarm sound)
  pan_old.wav   — Panasonic ringtone (старый аппарат)
  pan_desk.wav  — Panasonic KX-TS880 Desk Phone Ringing
"""
import pathlib, subprocess, sys, wave
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parent.parent
SR = 8000
SFX = ROOT / "audio" / "sfx"
RUNTIME = ROOT / "runtime" / "var" / "lib" / "asterisk" / "sounds" / "galaktika"
TMP = pathlib.Path("/tmp/opencode")
sys.path.insert(0, str(ROOT / "scripts"))
from make_dying_noise import write_wav, band_noise, light_crackle, bitcrush


def to8k(name):
    src = TMP / name
    dst = TMP / name.replace(".wav", "_8k.wav")
    if not dst.exists():
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(src), "-ar", str(SR), "-ac", "1",
                        "-c:a", "pcm_s16le", str(dst)], check=True)
    with wave.open(str(dst), "rb") as w:
        return np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").astype(np.float32) / 32768.0


def clean_phone(x, gain=1.0, crackle=20, noise=0.03, seed=1):
    x = x - np.mean(x)
    m = np.max(np.abs(x)) + 1e-6
    x = (x * (0.9 * gain / m)).astype(np.float32)
    x = x + band_noise(len(x), seed) * noise
    x = light_crackle(x, crackle, 0.12, seed + 5)
    m = np.max(np.abs(x)) + 1e-6
    return (x * (0.95 / m)).astype(np.float32)


def fade(x, t=0.05):
    k = min(len(x) // 4, int(t * SR))
    if k > 0:
        x = x.copy(); x[:k] *= np.linspace(0, 1, k); x[-k:] *= np.linspace(1, 0, k)
    return x


def main():
    gsm = to8k("gsm_alarm.wav")
    pan = to8k("pan_old.wav")
    desk = to8k("pan_desk.wav") if (TMP / "pan_desk.wav").exists() else np.zeros(0, dtype=np.float32)

    # 1) GSM-сигнализация: первые 30 секунд
    g = fade(gsm[: int(30 * SR)], 0.05)
    g = clean_phone(g, 1.0, crackle=28, noise=0.035, seed=11)
    write_wav(SFX / "gsm_alarm_8800.wav", g)
    subprocess.run(["cp", str(SFX / "gsm_alarm_8800.wav"), str(RUNTIME / "gsm_alarm_8800.wav")], check=True)
    print("gsm_alarm_8800.wav", round(len(g) / SR, 2), "s")

    # 2) старый Panasonic: рингтон + звонок аппарата KX-TS880
    parts = [fade(pan[: int(15 * SR)], 0.05)]
    if len(desk) > 0:
        parts.append(fade(desk[: int(20 * SR)], 0.05))
    p = np.concatenate(parts)
    p = clean_phone(p, 1.0, crackle=25, noise=0.03, seed=22)
    write_wav(SFX / "panasonic_old_8800.wav", p)
    subprocess.run(["cp", str(SFX / "panasonic_old_8800.wav"), str(RUNTIME / "panasonic_old_8800.wav")], check=True)
    print("panasonic_old_8800.wav", round(len(p) / SR, 2), "s")


if __name__ == "__main__":
    main()
