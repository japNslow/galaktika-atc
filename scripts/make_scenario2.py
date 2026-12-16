#!/usr/bin/env python3
"""Сценарий 2 (умирающая линия, без кнопок и без операторов):
   случайные шаги-варианты (steps_1..steps_6) + много тресков →
   «эта линия временно не поддерживает эту команду…» → писк 3 с → сброс.

Каждый звонок выбирает случайный вариант шагов через ${RAND(1,6)} в диалплане.
"""
import json, pathlib, subprocess, sys, time, urllib.request, wave
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parent.parent
SR = 8000
SFX = ROOT / "audio" / "sfx"
PROMPTS = ROOT / "audio" / "prompts"
PROMPTS_CLEAN = ROOT / "audio" / "prompts_clean"
RUNTIME = ROOT / "runtime" / "var" / "lib" / "asterisk" / "sounds" / "galaktika"
VOICE = "a028a5fcea6342d299303bda3b1ffe51"  # «Русский Автоответчик»

sys.path.insert(0, str(ROOT / "scripts"))
from make_dying_noise import write_wav, read_wav, degrade, make_tone, bitcrush, band_noise, sil


def tts(text, out_wav):
    key = None
    for envfile in (ROOT / ".env", ROOT / ".env"):
        if envfile.exists():
            for l in envfile.read_text().splitlines():
                if l.startswith("FISH_API_KEY="):
                    key = l.split("=", 1)[1].strip()
    if not key:
        sys.exit("no FISH_API_KEY")
    body = json.dumps({"text": text, "reference_id": VOICE, "format": "wav",
                       "sample_rate": 44100, "latency": "normal", "temperature": 0.7}).encode()
    h = {"Authorization": "Bearer " + key, "Content-Type": "application/json", "model": "s3-pro-free"}
    for attempt in range(6):
        try:
            req = urllib.request.Request("https://api.fish.audio/v1/tts", data=body, headers=h, method="POST")
            raw = urllib.request.urlopen(req, timeout=120).read()
            tmp = out_wav.with_suffix(".raw.wav")
            tmp.write_bytes(raw)
            flt = ("silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.05,"
                   "silenceremove=stop_periods=-1:stop_duration=0.25:stop_threshold=-45dB:stop_silence=0.15,"
                   "loudnorm=I=-16:TP=-1.5:LRA=11")
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(tmp), "-af", flt,
                            "-ar", str(SR), "-ac", "1", "-c:a", "pcm_s16le", str(out_wav)], check=True)
            tmp.unlink()
            return
        except Exception as e:
            print("tts retry", attempt, repr(e)[:120], flush=True)
            time.sleep(3 + attempt * 2)
    raise SystemExit("tts failed")


def add_crackle(x, count, amp_range=(0.25, 0.75), seed=0, allow_burst=True):
    """Наложить на сигнал кучу тресков: короткие щелчки и рваные пачки."""
    rng = np.random.default_rng(seed)
    n = len(x)
    dur = n / SR
    for _ in range(count):
        pos = int(rng.uniform(0, max(0.01, dur - 0.08)) * SR)
        ln = int(rng.uniform(0.008, 0.06) * SR)
        end = min(n, pos + ln)
        if end <= pos:
            continue
        seg = band_noise(end - pos, seed + pos) * rng.uniform(*amp_range)
        seg *= (rng.random(end - pos) > 0.25)
        x[pos:end] += seg
    if allow_burst:
        for _ in range(max(2, int(dur * 0.5))):
            pos = int(rng.uniform(0, max(0.01, dur - 0.15)) * SR)
            ln = int(rng.uniform(0.03, 0.12) * SR)
            end = min(n, pos + ln)
            seg = band_noise(end - pos, seed + 1000 + pos) * rng.uniform(0.35, 0.8)
            seg *= (rng.random(end - pos) > 0.35)
            x[pos:end] += seg
    return x


def make_steps_variant(variant, dur, seed):
    rng = np.random.default_rng(seed)
    n = int(dur * SR)
    x = band_noise(n, seed) * 0.03
    # разный ритм шагов и разная громкость от варианта к варианту
    base_interval = [1.35, 1.0, 1.7, 1.15, 2.1, 0.85][variant % 6]
    start_delay = [0.8, 1.5, 0.5, 2.2, 1.0, 0.3][variant % 6]
    pos = start_delay
    i = 0
    while pos < dur - 1.3:
        ln = 0.16 if rng.random() > 0.3 else 0.22
        m = int(ln * SR)
        tt = np.arange(m) / SR
        amp = (0.22 + 0.40 * (i / 9.0)) * rng.uniform(0.85, 1.15)
        step = np.sin(2 * np.pi * (95 - 25 * tt / ln) * tt) * np.exp(-tt * 26) * amp
        step += rng.standard_normal(m).astype(np.float32) * np.exp(-tt * 40) * 0.13 * amp / 0.3
        s = int(pos * SR); e = min(n, s + m)
        if e > s:
            x[s:e] += step[:e - s].astype(np.float32)
        # случайный скрип/шорох
        if rng.random() < 0.45:
            cl = int(rng.uniform(0.08, 0.25) * SR)
            tt2 = np.arange(cl) / SR
            f0 = rng.uniform(240, 430)
            creak = np.sin(2 * np.pi * (f0 + 70 * tt2 / (cl / SR)) * tt2) * np.exp(-tt2 * 10) * rng.uniform(0.06, 0.16)
            s2 = min(n - 1, s + int(rng.uniform(0.2, 0.5) * SR))
            e2 = min(n, s2 + cl)
            x[s2:e2] += creak[:e2 - s2].astype(np.float32)
        pos += base_interval + rng.uniform(-0.22, 0.22)
        i += 1
    # много тресков поверх (и во время молчания тоже)
    x = add_crackle(x, count=120 + variant * 12, amp_range=(0.25, 0.8), seed=seed + 7)
    x[:int(0.15 * SR)] *= np.linspace(0, 1, int(0.15 * SR))
    x[-int(1.0 * SR):] *= np.linspace(1, 0, int(1.0 * SR))
    m = np.max(np.abs(x)) + 1e-6
    return (x * (0.9 / m)).astype(np.float32)


def make_beep_hold(dur=3.0):
    x = make_tone(1000, dur, vol=0.85, edge=0.005)
    x = add_crackle(x, count=45, amp_range=(0.25, 0.65), seed=17, allow_burst=False)
    m = np.max(np.abs(x)) + 1e-6
    return (x * (0.94 / m)).astype(np.float32)


def main():
    # шаги: 6 вариантов, разная длина/ритм/скрипы/трески
    durs = [14.0, 12.5, 15.5, 13.0, 16.0, 11.5]
    for v in range(6):
        st = make_steps_variant(v, durs[v], seed=100 + v * 37)
        name = f"steps_{v+1}.wav"
        write_wav(SFX / name, st)
        subprocess.run(["cp", str(SFX / name), str(RUNTIME / name)], check=True)
        print(name, len(st) / SR, "s")

    # голос без операторов + побольше тресков
    text = ("Эта линия временно не поддерживает эту команду. "
            "Повторите попытку позже. Соединение будет прервано. До свидания.")
    clean = PROMPTS_CLEAN / "line_unsupported.wav"
    if clean.exists():
        clean.unlink()
    tts(text, clean)
    v = read_wav(clean)
    out = degrade(v, strength=1.2, seed=55)
    out = add_crackle(out, count=80, amp_range=(0.3, 0.8), seed=555)
    m = np.max(np.abs(out)) + 1e-6
    out = (out * (0.94 / m)).astype(np.float32)
    write_wav(PROMPTS / "line_unsupported.wav", out)
    subprocess.run(["cp", str(PROMPTS / "line_unsupported.wav"), str(RUNTIME / "line_unsupported.wav")], check=True)
    print("line_unsupported.wav", len(out) / SR, "s")

    # «не в сети» — голос + трески
    off_text = ("Аппарат абонента выключен или находится вне зоны действия сети. "
                "Пожалуйста, перезвоните позже.")
    clean_off = PROMPTS_CLEAN / "offline.wav"
    if clean_off.exists():
        clean_off.unlink()
    tts(off_text, clean_off)
    ov = read_wav(clean_off)
    oout = degrade(ov, strength=1.2, seed=77)
    oout = add_crackle(oout, count=70, amp_range=(0.3, 0.8), seed=777)
    mm = np.max(np.abs(oout)) + 1e-6
    oout = (oout * (0.94 / mm)).astype(np.float32)
    write_wav(PROMPTS / "offline.wav", oout)
    subprocess.run(["cp", str(PROMPTS / "offline.wav"), str(RUNTIME / "offline.wav")], check=True)
    print("offline.wav", len(oout) / SR, "s")

    beep = make_beep_hold(3.0)
    write_wav(SFX / "beep_hold_3s.wav", beep)
    subprocess.run(["cp", str(SFX / "beep_hold_3s.wav"), str(RUNTIME / "beep_hold_3s.wav")], check=True)
    print("beep_hold_3s.wav", len(beep) / SR, "s")


if __name__ == "__main__":
    main()
