#!/usr/bin/env python3
"""+7 923 150-90-81 — заброшенный мясокомбинат.

Вместо АТС трубку берёт мужик (старый Panasonic):
  myaso_ambience.wav — гул/капель/скрипы заброшенного цеха (4.5 с)
  myaso_pickup.wav   — щелчок снятия трубки Panasonic
  myaso_voice.wav    — «Алё? Кто звонит?» (голос «Прокуренный», через телефонную линию)
  myaso_slam.wav     — громкий удар трубки об аппарат + обрыв линии
"""
import json, pathlib, subprocess, sys, time, urllib.request
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parent.parent
SR = 8000
SFX = ROOT / "audio" / "sfx"
PROMPTS = ROOT / "audio" / "prompts"
PROMPTS_CLEAN = ROOT / "audio" / "prompts_clean"
RUNTIME = ROOT / "runtime" / "var" / "lib" / "asterisk" / "sounds" / "galaktika"
VOICE = "ef9ffe4583b14cada98a27f098f887f934" if False else "ef9ffe4583b14cada98a27f098fdf934"

sys.path.insert(0, str(ROOT / "scripts"))
from make_dying_noise import read_wav, write_wav, band_noise, bitcrush


def key():
    k = None
    for p in (ROOT / ".env", ROOT / ".env"):
        if p.exists():
            for l in p.read_text().splitlines():
                if l.startswith("FISH_API_KEY="):
                    k = l.split("=", 1)[1].strip()
    return k


def tts(text, out_wav):
    body = json.dumps({"text": text, "reference_id": VOICE, "format": "wav",
                       "sample_rate": 44100, "latency": "normal",
                       "temperature": 0.75, "normalize": True}).encode()
    h = {"Authorization": "Bearer " + key(), "Content-Type": "application/json", "model": "s3-pro-free"}
    for attempt in range(6):
        try:
            req = urllib.request.Request("https://api.fish.audio/v1/tts", data=body, headers=h, method="POST")
            raw = urllib.request.urlopen(req, timeout=120).read()
            tmp = out_wav.with_suffix(".raw.wav")
            tmp.write_bytes(raw)
            flt = ("silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.05,"
                   "silenceremove=stop_periods=-1:stop_duration=0.25:stop_threshold=-45dB:stop_silence=0.15,"
                   "highpass=f=280,lowpass=f=3400,aecho=0.8:0.55:35|75:0.3|0.18,"
                   "loudnorm=I=-15:TP=-1.2:LRA=11")
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(tmp), "-af", flt,
                            "-ar", str(SR), "-ac", "1", "-c:a", "pcm_s16le", str(out_wav)], check=True)
            tmp.unlink()
            return
        except Exception as e:
            print("tts retry", attempt, repr(e)[:120], flush=True)
            time.sleep(3 + attempt * 2)
    raise SystemExit("tts failed")


def mix_noise(x, level=0.05, seed=1):
    return x + band_noise(len(x), seed) * level


def normalize(x, level=0.9):
    m = np.max(np.abs(x)) + 1e-6
    return (x * (level / m)).astype(np.float32)


def make_ambience(dur=4.5, seed=42):
    rng = np.random.default_rng(seed)
    n = int(dur * SR); t = np.arange(n) / SR
    x = np.zeros(n, dtype=np.float32)
    # гул старых холодильников/компрессора
    hum = 0.12 * np.sin(2 * np.pi * 50 * t) + 0.06 * np.sin(2 * np.pi * 100 * t + 0.4) + 0.03 * np.sin(2 * np.pi * 150 * t)
    hum *= 0.8 + 0.2 * np.sin(2 * np.pi * 0.4 * t)
    x += hum.astype(np.float32)
    # шипение/эфир
    x += band_noise(n, seed) * 0.10
    # далёкие металлические удары (эхо)
    for _ in range(3):
        pos = int(rng.uniform(0.3, dur - 0.6) * SR)
        ln = int(rng.uniform(0.06, 0.14) * SR)
        tt = np.arange(ln) / SR
        hit = (np.sin(2 * np.pi * rng.uniform(90, 160) * tt) * np.exp(-tt * 22)
               + rng.standard_normal(ln).astype(np.float32) * np.exp(-tt * 35) * 0.3) * rng.uniform(0.25, 0.45)
        x[pos:pos + ln] += hit.astype(np.float32)
        # эхо
        for d, g in ((0.18, 0.4), (0.36, 0.2)):
            e = pos + int(d * SR)
            if e + ln < n:
                x[e:e + ln] += hit.astype(np.float32) * g
    # капель
    for _ in range(9):
        pos = int(rng.uniform(0.2, dur - 0.1) * SR)
        ln = int(0.03 * SR); tt = np.arange(ln) / SR
        drip = np.sin(2 * np.pi * rng.uniform(900, 1600) * tt) * np.exp(-tt * 90) * rng.uniform(0.08, 0.16)
        x[pos:pos + ln] += drip.astype(np.float32)
    # скрип
    pos = int(rng.uniform(1.2, dur - 1.0) * SR); ln = int(0.35 * SR); tt = np.arange(ln) / SR
    creak = np.sin(2 * np.pi * (240 + 110 * tt / 0.35) * tt) * np.sin(np.pi * tt / 0.35) * 0.12
    x[pos:pos + ln] += creak.astype(np.float32)
    # плавные края
    e = int(0.25 * SR); x[:e] *= np.linspace(0, 1, e); x[-e:] *= np.linspace(1, 0, e)
    return normalize(x, 0.72)


def make_pickup(seed=5):
    rng = np.random.default_rng(seed)
    n = int(0.28 * SR); t = np.arange(n) / SR
    x = np.zeros(n, dtype=np.float32)
    # щелчок снятия трубки + лёгкий дребезг кнопочного аппарата
    x[:int(0.02 * SR)] += rng.standard_normal(int(0.02 * SR)).astype(np.float32) * np.linspace(1.0, 0.1, int(0.02 * SR))
    x[int(0.01 * SR):int(0.09 * SR)] += np.sin(2 * np.pi * 760 * t[:int(0.08 * SR)]) * np.exp(-t[:int(0.08 * SR)] * 30).astype(np.float32) * 0.5
    x[int(0.05 * SR):int(0.12 * SR)] += rng.standard_normal(int(0.07 * SR)).astype(np.float32) * np.exp(-np.linspace(0, 5, int(0.07 * SR))).astype(np.float32) * 0.4
    return normalize(bitcrush(x, 6, 2), 0.85)


def make_slam(dur=1.6, seed=77):
    rng = np.random.default_rng(seed)
    n = int(dur * SR); t = np.arange(n) / SR
    x = np.zeros(n, dtype=np.float32)
    # громкий удар трубки о базу: низкий бум + дребезг пластмассы
    ln = int(0.5 * SR); tt = np.arange(ln) / SR
    thump = np.sin(2 * np.pi * (110 - 60 * tt / 0.5) * tt) * np.exp(-tt * 13) * 1.0
    rattle = rng.standard_normal(ln).astype(np.float32) * np.exp(-tt * 24) * (0.45 + 0.35 * np.sin(2 * np.pi * 55 * tt))
    x[:ln] += thump.astype(np.float32) + rattle
    # второй отскок-дребезг
    s2 = int(0.12 * SR); ln2 = int(0.28 * SR); tt2 = np.arange(ln2) / SR
    x[s2:s2 + ln2] += (np.sin(2 * np.pi * 90 * tt2) * np.exp(-tt2 * 20) * 0.5
                       + rng.standard_normal(ln2).astype(np.float32) * np.exp(-tt2 * 30) * 0.4).astype(np.float32)
    # щелчок обрыва линии и короткий гудок
    s3 = int(0.55 * SR); ln3 = int(0.12 * SR)
    x[s3:s3 + ln3] += rng.standard_normal(ln3).astype(np.float32) * np.exp(-np.linspace(0, 6, ln3)).astype(np.float32) * 0.5
    # после удара — тишина (обрыв)
    x[int(1.0 * SR):] *= 0.0
    x = np.tanh(x * 1.2)
    return normalize(x, 0.96)


def main():
    PROMPTS_CLEAN.mkdir(parents=True, exist_ok=True)
    SFX.mkdir(parents=True, exist_ok=True)
    # голос
    clean = PROMPTS_CLEAN / "myaso_voice.wav"
    if clean.exists():
        clean.unlink()
    tts("Алё?.. Кто звонит?", clean)
    v = read_wav(clean)
    v = mix_noise(v, 0.055, 5)
    v = np.tanh(v * 1.2)
    write_wav(PROMPTS / "myaso_voice.wav", normalize(v, 0.92))

    write_wav(SFX / "myaso_ambience.wav", make_ambience())
    write_wav(SFX / "myaso_pickup.wav", make_pickup())
    write_wav(SFX / "myaso_slam.wav", make_slam())

    for f in ("myaso_voice.wav",):
        subprocess.run(["cp", str(PROMPTS / f), str(RUNTIME / f)], check=True)
    for f in ("myaso_ambience.wav", "myaso_pickup.wav", "myaso_slam.wav"):
        subprocess.run(["cp", str(SFX / f), str(RUNTIME / f)], check=True)
    for f in ("myaso_voice.wav", "myaso_ambience.wav", "myaso_pickup.wav", "myaso_slam.wav"):
        p = RUNTIME / f
        import wave
        with wave.open(str(p)) as w:
            print(f, round(w.getnframes() / SR, 2), "s")


if __name__ == "__main__":
    main()
