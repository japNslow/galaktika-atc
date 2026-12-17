#!/usr/bin/env python3
"""Номер 25580 — «вообще жесть»: каша из мемов, заряд-стайл песни,
«ало ало хуем по лбу не дало?», мем с Романцевым и звуки пердежа.

Источники (скачаны локально через yt-dlp в /tmp/opencode):
  m255_gang.wav  — Опа гангнам стайл (заряд-стайл)
  m255_alo.wav   — Алло хуем по лбу не дало (студент и препод)
  m255_alo2.wav  — ало ало хуем по лбу не дало?
  m255_rom.wav   — Пятёрка реагирует на тиктоки / обзоры Романцева
  m255_fart.wav  — мемный звук пердежа
  m255_farts.wav — звуки пердежа (сборник)
Выход: audio/sfx/chaos_25580.wav (~50 c)
"""
import pathlib, random, subprocess, sys, wave
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parent.parent
SR = 8000
SFX = ROOT / "audio" / "sfx"
RUNTIME = ROOT / "runtime" / "var" / "lib" / "asterisk" / "sounds" / "galaktika"
TMP = pathlib.Path("/tmp/opencode")


def to8k(name):
    src = TMP / name
    dst = TMP / (name.replace(".wav", "_8k.wav"))
    if not dst.exists():
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(src), "-ar", str(SR), "-ac", "1",
                        "-c:a", "pcm_s16le", str(dst)], check=True)
    with wave.open(str(dst), "rb") as w:
        return np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").astype(np.float32) / 32768.0


def cut(src, rng, dur):
    a = rng.uniform(0, max(0.05, len(src) / SR - dur - 0.05))
    s = int(a * SR); e = min(len(src), s + int(dur * SR))
    x = src[s:e].copy()
    f = min(len(x) // 4, int(0.02 * SR))
    if f > 0:
        x[:f] *= np.linspace(0, 1, f); x[-f:] *= np.linspace(1, 0, f)
    return x


def main():
    rng = np.random.default_rng(25580)
    random.seed(25580)
    names = ["m255_gang", "m255_alo", "m255_alo2", "m255_rom", "m255_fart", "m255_farts", "m255_hardstyle"]
    names += sorted(p.stem for p in TMP.glob("meme_*.wav") if not p.stem.endswith("_8k"))
    src = {n: to8k(n + ".wav") for n in names if (TMP / (n + ".wav")).exists()}
    print("sources:", list(src))
    out_dur = 60.0
    n = int(out_dur * SR)
    mix = np.zeros(n, dtype=np.float32)

    def add(pos_t, data, gain=1.0):
        d = data * gain
        pos = int(pos_t * SR); e = min(n, pos + len(d))
        if e > pos:
            mix[pos:e] += d[:e - pos]

    # 1. заряд-стайл песня (фон/основа, куски по 4-7 с)
    if "m255_gang" in src:
        t = 0.0
        while t < out_dur - 1:
            d = min(rng.uniform(4.0, 7.0), out_dur - t)
            add(t, cut(src["m255_gang"], rng, d), 0.55)
            t += d - 0.3

    # 2. ало ало хуем по лбу не дало? — часто и громко
    alo_sources = [src[k] for k in ("m255_alo", "m255_alo2") if k in src]
    t = 1.0
    while t < out_dur - 1.5 and alo_sources:
        s = random.choice(alo_sources)
        d = min(rng.uniform(1.8, 3.5), len(s) / SR - 0.1, out_dur - t)
        if d < 0.3:
            d = 0.3
        add(t, cut(s, rng, d), 0.9)
        t += rng.uniform(3.5, 5.0)

    # 3. мем с Романцевым — куски
    if "m255_rom" in src:
        t = 2.0
        while t < out_dur - 2:
            d = min(rng.uniform(2.2, 4.0), out_dur - t)
            add(t, cut(src["m255_rom"], rng, d), 0.75)
            t += rng.uniform(4.5, 6.0)

    # 3.5. hardstyle — мощная подложка
    if "m255_hardstyle" in src:
        t = 0.0
        while t < out_dur - 1:
            d = min(rng.uniform(3.5, 6.5), out_dur - t)
            add(t, cut(src["m255_hardstyle"], rng, d), 0.7)
            t += d - 0.2

    # 3.7. ещё мемы (сборники тиктоков) — плотно, жёстко
    meme_names = [k for k in src if k.startswith("meme_")]
    t = 0.3
    while t < out_dur - 1 and meme_names:
        s2 = random.choice(meme_names)
        d = min(rng.uniform(1.2, 3.0), len(src[s2]) / SR - 0.1, out_dur - t)
        if d > 0.3:
            add(t, cut(src[s2], rng, d), rng.uniform(0.65, 0.9))
        t += rng.uniform(1.0, 1.7)

    # 4. пердежи — очень часто, громко
    fart_sources = [src[k] for k in ("m255_fart", "m255_farts") if k in src]
    t = 0.4
    while t < out_dur - 0.6 and fart_sources:
        s = random.choice(fart_sources)
        d = min(rng.uniform(0.5, 1.3), len(s) / SR - 0.05)
        add(t, cut(s, rng, d), rng.uniform(0.8, 1.15))
        t += rng.uniform(0.8, 1.4)

    mix = np.tanh(mix * 1.05)
    m = np.max(np.abs(mix)) + 1e-6
    mix = (mix * (0.96 / m)).astype(np.float32)
    out = SFX / "chaos_25580.wav"
    with wave.open(str(out), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((mix * 32767).astype("<i2").tobytes())
    subprocess.run(["cp", str(out), str(RUNTIME / "chaos_25580.wav")], check=True)
    print("chaos_25580.wav", round(len(mix) / SR, 1), "s")


if __name__ == "__main__":
    main()
