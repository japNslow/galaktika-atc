#!/usr/bin/env python3
"""Вацок «Почувствуй банк» на мясокомбинате:
  vatsok_intro.wav   — приветствие Вацока (прокуренный голос, мат)
  myaso_vatsok.wav  — скачанная slowed+bass boost «ВАЦОК ПОЧУВСТВУЙ» (8k mono)
  myaso_fax_beat.wav — факс играет в такт музыке (~32 с), бит 0.68 с (88 BPM)
"""
import pathlib, subprocess, sys, wave, time, urllib.request, json
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parent.parent
SR = 8000
SFX = ROOT / "audio" / "sfx"
PROMPTS = ROOT / "audio" / "prompts"
RUNTIME = ROOT / "runtime" / "var" / "lib" / "asterisk" / "sounds" / "galaktika"
VOICE = "ef9ffe4583b14cada98a27f098fdf934"  # Прокуренный


def key():
    for p in (ROOT / ".env", ROOT / ".env"):
        if p.exists():
            for l in p.read_text().splitlines():
                if l.startswith("FISH_API_KEY="):
                    return l.split("=", 1)[1].strip()


def tts(text, out):
    body = json.dumps({"text": text, "reference_id": VOICE, "format": "wav", "sample_rate": 44100,
                       "latency": "normal", "temperature": 0.8}).encode()
    h = {"Authorization": "Bearer " + key(), "Content-Type": "application/json", "model": "s3-pro-free"}
    for a in range(6):
        try:
            raw = urllib.request.urlopen(urllib.request.Request("https://api.fish.audio/v1/tts", data=body, headers=h, method="POST"), timeout=120).read()
            tmp = out.with_suffix(".raw.wav"); tmp.write_bytes(raw)
            flt = ("silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.05,"
                   "silenceremove=stop_periods=-1:stop_duration=0.25:stop_threshold=-45dB:stop_silence=0.15,"
                   "highpass=f=280,lowpass=f=3400,aecho=0.8:0.55:35|75:0.3|0.18,"
                   "loudnorm=I=-15:TP=-1.2:LRA=11")
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(tmp), "-af", flt, "-ar", str(SR), "-ac", "1",
                            "-c:a", "pcm_s16le", str(out)], check=True)
            tmp.unlink(missing_ok=True)
            return
        except Exception as e:
            print("tts retry", a, repr(e)[:100], flush=True)
            time.sleep(3 + a * 2)
    raise SystemExit("tts failed")


def readwav(p):
    with wave.open(str(p), "rb") as w:
        return np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").astype(np.float32) / 32768.0


def writewav(p, x):
    x = np.clip(x, -1, 1)
    with wave.open(str(p), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((x * 32767).astype("<i2").tobytes())


def fax_screech(dur, seed=1):
    """Сырой факс-скрип: CNG 1100 Гц + FSK/шумовой гул модема."""
    rng = np.random.default_rng(seed)
    n = int(dur * SR); t = np.arange(n) / SR
    if dur < 0.25:
        # короткий факс-бип
        f = rng.choice([1100.0, 1650.0, 2100.0])
        return (np.sin(2 * np.pi * f * t) * 0.7 + rng.standard_normal(n).astype(np.float32) * 0.25).astype(np.float32)
    # длинный скрип: свистящие несущие + частотная манипуляция
    f1 = 1100 + 300 * np.sign(np.sin(2 * np.pi * 13 * t))
    f2 = 2100 + 250 * np.sin(2 * np.pi * 7 * t)
    x = np.sin(2 * np.pi * np.cumsum(f1) / SR) * 0.45 + np.sin(2 * np.pi * np.cumsum(f2) / SR) * 0.35
    x += rng.standard_normal(n).astype(np.float32) * 0.35 * (0.5 + 0.5 * np.sin(2 * np.pi * 9 * t))
    x = np.tanh(x * 1.3)
    return x.astype(np.float32)


def make_fax_beat(src, dur=32.0, beat=0.68, start=24.0):
    rng = np.random.default_rng(88)
    n = int(dur * SR); out = np.zeros(n, dtype=np.float32)
    s = int(start * SR)
    bed = src[s:s + n].copy()
    m = np.max(np.abs(bed)) + 1e-6
    bed = bed * (0.45 / m)
    # keep only useful band for phone (still has bass harmonics)
    out += bed[:n]

    def place(pos, y, gain=1.0):
        i = int(pos * SR); e = min(n, i + len(y))
        if e > i:
            out[i:e] += y[:e - i] * gain

    # ритм: 4-дольный паттерн на каждую долю 0.68с
    beat_i = 0
    t = 0.0
    while t < dur - 0.1:
        # бочка: короткий факс-бип + низкий удар в долю
        ln = int(0.09 * SR); tt = np.arange(ln) / SR
        kick = np.sin(2 * np.pi * (75 - 30 * tt / 0.09) * tt) * np.exp(-tt * 24) * 0.8
        place(t, kick, 0.9)
        place(t, fax_screech(0.09, beat_i), 0.75)
        # восьмые: то короткий бип, то обрывок скрипа (то в такт, то syncopation)
        if beat_i % 4 in (1, 3):
            place(t + beat * 0.5, fax_screech(0.11, beat_i + 100), 0.55)
        if beat_i % 4 == 2:
            place(t + beat * 0.25, fax_screech(0.07, beat_i + 200), 0.4)
        # длинный скрип на 2 и 4 долю (snare-роль)
        if beat_i % 2 == 1:
            sc = fax_screech(beat * 0.42, beat_i + 300)
            place(t, sc, 0.45)
        # 16-е «хэты» из факса
        for k in range(4):
            place(t + k * beat / 4, fax_screech(0.035, beat_i * 10 + k), 0.18)
        t += beat
        beat_i += 1
    # первые 2 секунды: настоящий факс-хендшейк 2100 Гц + CNG перед битом
    hs = np.concatenate([fax_screech(1.2, 999), np.zeros(int(0.25 * SR), dtype=np.float32),
                         fax_screech(0.7, 1000)])
    hs = hs * 0.8
    out[:len(hs)] = hs[:n] * 0.8 + out[:len(hs)] * 0.5
    m = np.max(np.abs(out)) + 1e-6
    out = (out * (0.95 / m)).astype(np.float32)
    return out


def main():
    PROMPTS.mkdir(exist_ok=True)
    intro = PROMPTS / "vatsok_intro.wav"
    text = ("Приветствует Вацок! Почувствуй банк! Тебе надо пойти нахуй, закатать губу "
            "и ожидать алкаша-оператора. А теперь слушай Вацока.")
    tts(text, intro)
    subprocess.run(["cp", str(intro), str(RUNTIME / "vatsok_intro.wav")], check=True)
    print("vatsok_intro", round(readwav(intro).shape[0] / SR, 2), "s")

    vatsok = SFX / "myaso_vatsok.wav"
    if not vatsok.exists():
        sys.exit("myaso_vatsok.wav missing")
    src = readwav(vatsok)
    fax = make_fax_beat(src)
    writewav(SFX / "myaso_fax_beat.wav", fax)
    subprocess.run(["cp", str(SFX / "myaso_fax_beat.wav"), str(RUNTIME / "myaso_fax_beat.wav")], check=True)
    print("myaso_fax_beat", round(len(fax) / SR, 2), "s")


if __name__ == "__main__":
    main()
