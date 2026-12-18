#!/usr/bin/env python3
"""Три дополнительных прикольных российских номера.

1) +7 812 331-13-00 — бар «Экспонат» (СПб): автоответчик + Ленинград «Экспонат»
2) +7 495 970-00-07 — служба поиска мемов: DTMF-меню (1 — «Давай, до свидания!»,
   2 — оператор + удержание, 3 — шаурма)
3) +7 495 951-20-26 — «Пионерская зорька»: старое радио + гимн пионеров + глитч
"""
import json, os, pathlib, shutil, subprocess, sys, time, urllib.request, wave
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parent.parent
SR = 8000
SFX = ROOT / "audio" / "sfx"
PROMPTS = ROOT / "audio" / "prompts"
RUNTIME = ROOT / "runtime" / "var" / "lib" / "asterisk" / "sounds" / "galaktika"
TMP = pathlib.Path("/tmp/opencode")
VOICE_FEMALE = "a028a5fcea6342d299303bda3b1ffe51"  # Русский Автоответчик

sys.path.insert(0, str(ROOT / "scripts"))
from make_dying_noise import write_wav, band_noise, light_crackle  # noqa: E402


def key():
    for p in (ROOT / ".env", ROOT.parent / "videos" / "smeshnoe-video" / ".env"):
        if p.exists():
            for l in p.read_text().splitlines():
                if l.startswith("FISH_API_KEY="):
                    return l.split("=", 1)[1].strip()
    raise SystemExit("no FISH_API_KEY")


def tts(text, out, radio=False):
    body = json.dumps({"text": text, "reference_id": VOICE_FEMALE, "format": "wav", "sample_rate": 44100,
                       "latency": "normal", "temperature": 0.7}).encode()
    h = {"Authorization": "Bearer " + key(), "Content-Type": "application/json", "model": "s3-pro-free"}
    raw = None
    for a in range(6):
        try:
            raw = urllib.request.urlopen(urllib.request.Request("https://api.fish.audio/v1/tts", data=body, headers=h, method="POST"), timeout=120).read()
            break
        except Exception as e:
            print("tts retry", a, repr(e)[:100], flush=True)
            time.sleep(3)
    if raw is None:
        raise SystemExit("tts failed")
    tmp = out.with_suffix(".raw.wav"); tmp.write_bytes(raw)
    flt = ("silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.05,"
           "silenceremove=stop_periods=-1:stop_duration=0.25:stop_threshold=-45dB:stop_silence=0.15,")
    if radio:
        flt += ("highpass=f=250,lowpass=f=2800,acrusher=bits=7:mix=0.15,"
                "aecho=0.8:0.65:55|130:0.35|0.2,loudnorm=I=-14:TP=-1.2:LRA=9")
    else:
        flt += "highpass=f=280,lowpass=f=3400,loudnorm=I=-14:TP=-1.2:LRA=9"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(tmp), "-af", flt,
                    "-ar", str(SR), "-ac", "1", "-c:a", "pcm_s16le", str(out)], check=True)
    tmp.unlink(missing_ok=True)


def fetch(name, url, start=None, end=None, radio=False):
    src = TMP / f"{name}.wav"
    if not src.exists():
        subprocess.run(["yt-dlp", "--no-warnings", "-f", "bestaudio", "-x", "--audio-format", "wav",
                        "-o", str(TMP / f"{name}.%(ext)s"), url], check=True)
    dst = TMP / f"{name}_{start}_{end}_{'r' if radio else 'p'}.wav".replace("None", "x")
    flt = ("silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.05,"
           "silenceremove=stop_periods=-1:stop_duration=0.25:stop_threshold=-45dB:stop_silence=0.15,")
    if radio:
        flt += "highpass=f=220,lowpass=f=2900,acrusher=bits=7:mix=0.15,aecho=0.8:0.6:55|130:0.3|0.2,loudnorm=I=-15:TP=-1.2:LRA=10"
    else:
        flt += "highpass=f=250,lowpass=f=3400,loudnorm=I=-15:TP=-1.2:LRA=10"
    cmd = ["ffmpeg", "-y", "-v", "error", "-i", str(src)]
    if start is not None:
        cmd += ["-ss", str(start)]
    if end is not None:
        cmd += ["-to", str(end)]
    cmd += ["-af", flt, "-ar", str(SR), "-ac", "1", "-c:a", "pcm_s16le", str(dst)]
    subprocess.run(cmd, check=True)
    with wave.open(str(dst), "rb") as w:
        return np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").astype(np.float32) / 32768.0


def readwav(p):
    with wave.open(str(p), "rb") as w:
        return np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").astype(np.float32) / 32768.0


def save(x, name, noise=0.025, crackle=22, seed=7):
    x = x - np.mean(x)
    x = x / (np.max(np.abs(x)) + 1e-9) * 0.9
    x = x + band_noise(len(x), seed) * noise
    x = light_crackle(x, crackle, 0.15, seed + 3)
    x = x / (np.max(np.abs(x)) + 1e-9) * 0.95
    out = SFX / f"{name}.wav"
    write_wav(out, x.astype(np.float32))
    shutil.copy(out, RUNTIME / f"{name}.wav")
    print(name, round(len(x) / SR, 2), "s")


def main():
    gap = np.zeros(int(0.15 * SR), dtype=np.float32)

    # ===== 1) +7 812 331-13-00 — бар «Экспонат» =====
    g = PROMPTS / "spb_bar_greet.wav"
    tts("Бар «Экспонат», Санкт-Петербург. Свободных столиков нет, но специально для вас — наша главная песня. "
        "Оставайтесь на линии, и мы покажем вам, как следует отдыхать в Питере.", g, radio=True)
    shutil.copy(g, RUNTIME / "spb_bar_greet.wav")
    song = fetch("eksponat", "https://soundcloud.com/user-hardcore/rozw0hdssxoy", 0.0, 125.0)
    save(np.concatenate([readwav(g), gap, song]), "spb_bar")

    # ===== 2) +7 495 970-00-07 — служба поиска мемов =====
    g = PROMPTS / "memes_greet.wav"
    tts("Служба поиска мемов. Нажмите один, чтобы услышать классику. Нажмите два, чтобы подождать оператора. "
        "Нажмите три, чтобы получить случайный мем.", g)
    shutil.copy(g, RUNTIME / "memes_greet.wav")
    op = PROMPTS / "memes_operator.wav"
    tts("Все операторы заняты поиском мемов. Пожалуйста, оставайтесь на линии.", op)
    shutil.copy(op, RUNTIME / "memes_operator.wav")
    kto = fetch("kto_takoy", "https://www.youtube.com/watch?v=SzOpp2Iv9WE")
    save(kto, "memes_kto")
    shaw = fetch("shawarma", "https://www.youtube.com/watch?v=kDnpQvGCVek")
    save(shaw, "memes_shawarma")
    # 25 секунд удержания из уже готовой музыки ожидания МТС
    hold = readwav(SFX / "dvanulya_hold.wav")[: int(25 * SR)].copy()
    write_wav(SFX / "memes_hold.wav", hold)
    shutil.copy(SFX / "memes_hold.wav", RUNTIME / "memes_hold.wav")
    print("memes_hold 25.0 s")

    # ===== 3) +7 495 951-20-26 — «Пионерская зорька» =====
    g = PROMPTS / "pioner_greet.wav"
    tts("Пионерская зорька. Доброе утро, товарищи! Ваш телефон поставлен на прослушивание. "
        "Передаём гимн пионеров.", g, radio=True)
    shutil.copy(g, RUNTIME / "pioner_greet.wav")
    song = fetch("pionery", "https://www.youtube.com/watch?v=3wWYAzv-QdM", 0.0, 38.0, radio=True)
    glitch = readwav(SFX / "glitch.wav") if (SFX / "glitch.wav").exists() else np.zeros(0, dtype=np.float32)
    save(np.concatenate([readwav(g), gap, song, gap, glitch]), "pioner_zorka", noise=0.035, crackle=30, seed=26)


if __name__ == "__main__":
    main()
