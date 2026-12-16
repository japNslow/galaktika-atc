#!/usr/bin/env python3
"""Мясокомбинат взломали: вместо Панасоника — каша из свежих тикток-мемов 2026.

Источники (скачаны локально через yt-dlp):
  /tmp/galaktika/meme_sfx.wav    — Top 40 Viral TikTok Meme Sound Effects (2026)
  /tmp/galaktika/meme_mashup.wav — TikTok Mashup 2026
  /tmp/galaktika/meme_ru.wav     — ТИК ТОК | МЕМЫ (2026)

Выход: audio/sfx/myaso_hacked.wav (~32 c хаотичного микса) + runtime copy.
"""
import pathlib, random, subprocess, sys, wave
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parent.parent
SR = 8000
SFX = ROOT / "audio" / "sfx"
RUNTIME = ROOT / "runtime" / "var" / "lib" / "asterisk" / "sounds" / "galaktika"
TMP = pathlib.Path("/tmp/galaktika")


def to8k(src, dst):
    if not pathlib.Path(dst).exists():
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(src), "-ar", str(SR), "-ac", "1",
                        "-c:a", "pcm_s16le", str(dst)], check=True)
    with wave.open(str(dst), "rb") as w:
        return np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").astype(np.float32) / 32768.0


def seg(src, rng, dur):
    a = rng.uniform(0, max(0.1, len(src) / SR - dur - 0.1))
    s = int(a * SR); e = min(len(src), s + int(dur * SR))
    x = src[s:e].copy()
    # плавные края
    f = min(len(x) // 4, int(0.02 * SR))
    if f > 0:
        x[:f] *= np.linspace(0, 1, f); x[-f:] *= np.linspace(1, 0, f)
    return x


def main():
    rng = np.random.default_rng(2026)
    random.seed(2026)
    out_dur = 80.0
    n = int(out_dur * SR)
    mix = np.zeros(n, dtype=np.float32)
    sources = []
    names = sorted(p.stem for p in TMP.glob("meme_*.wav") if not p.stem.endswith("_8k"))
    for name in names:
        p = TMP / f"{name}.wav"
        if p.exists():
            sources.append((name, to8k(p, TMP / f"{name}_8k.wav")))
            print("source", name, round(len(sources[-1][1]) / SR, 1), "s")
    if not sources:
        sys.exit("no meme sources in /tmp/galaktika")

    def add(s, gain=1.0, pan=0.0):
        s = s * gain
        # pan: лёгкое преобладание в один канал (моно все равно, просто громкость)
        if pan > 0:
            s = s * (1.0 + 0.3 * pan)
        pos = int((s_pos := getattr(add, "t", 0.0)) * SR)
        end = min(n, pos + len(s))
        if end > pos:
            mix[pos:end] += s[:end - pos]

    # слой 1: мемные звуки — каждые ~1.4 c, длительностью 1.5-3.5 c, накладываются
    sfx_sources = [s for nm, s in sources if nm.startswith("meme_sfx")] or [sources[0][1]]
    sfx_src = sfx_sources[0]
    ru_sources = [s for nm, s in sources if nm.startswith("meme_ru")] or [sources[0][1]]
    en_sources = [s for nm, s in sources if nm.startswith("meme_en")] or [sources[0][1]]
    mus_src = next((s for nm, s in sources if nm == "meme_mashup"), sources[-1][1])

    def add_at(pos_t, seg_data, gain=1.0):
        sdd = seg_data * gain
        pos = int(pos_t * SR); end = min(n, pos + len(sdd))
        if end > pos:
            mix[pos:end] += sdd[:end - pos]

    # слой 1: мемные звуки очень плотно
    t = 0.0
    while t < out_dur - 0.5:
        d = rng.uniform(1.2, 3.2)
        add_at(t, seg(random.choice(sfx_sources), rng, d), rng.uniform(0.5, 0.85))
        t += rng.uniform(0.7, 1.3)
    # слой 2: русские тикток-приколы
    t = 0.0
    while t < out_dur - 1.0:
        d = rng.uniform(1.2, 2.8)
        add_at(t, seg(random.choice(ru_sources), rng, d), rng.uniform(0.55, 0.9))
        t += rng.uniform(1.4, 2.4)
    # слой 3: англоязычные мемы
    t = 0.5
    while t < out_dur - 1.0:
        d = rng.uniform(1.5, 3.0)
        add_at(t, seg(random.choice(en_sources), rng, d), rng.uniform(0.45, 0.8))
        t += rng.uniform(1.8, 3.0)
    # слой 4: музыкальные тикток-отрывки
    for _ in range(20):
        d = rng.uniform(3.0, 5.5)
        s = seg(mus_src, rng, d) * rng.uniform(0.4, 0.7)
        pos = int(rng.uniform(0, out_dur - 3) * SR)
        e = min(n, pos + len(s)); mix[pos:e] += s[:e - pos]
    # лёгкий перегруз, чтобы «каша» звучала плотно и смешно
    mix = np.tanh(mix * 1.1)
    m = np.max(np.abs(mix)) + 1e-6
    mix = (mix * (0.95 / m)).astype(np.float32)
    out = SFX / "myaso_hacked.wav"
    with wave.open(str(out), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((mix * 32767).astype("<i2").tobytes())
    subprocess.run(["cp", str(out), str(RUNTIME / "myaso_hacked.wav")], check=True)
    print("myaso_hacked.wav", round(len(mix) / SR, 1), "s")


if __name__ == "__main__":
    main()
