#!/usr/bin/env python3
"""+7 495 300-30-30 — Московская служба олдскульных песен.

DTMF-меню 1-5:
  1 — Руки Вверх «Крошка моя»
  2 — Русский размер «Ангел дня»
  3 — Ленинград «WWW»
  4 — Кино (Виктор Цой) «Группа крови»
  5 — Юрий Шатунов «Белые розы»
  6 — Сектор Газа «Лирика»
  7 — Иванушки International «Тополиный пух»
  8 — Мираж «Музыка нас связала»
  9 — Технология «Нажми на кнопку»
"""
import json, pathlib, shutil, subprocess, sys, time, urllib.request, wave
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parent.parent
SR = 8000
SFX = ROOT / "audio" / "sfx"
PROMPTS = ROOT / "audio" / "prompts"
RUNTIME = ROOT / "runtime" / "var" / "lib" / "asterisk" / "sounds" / "galaktika"
TMP = pathlib.Path("/tmp/opencode")
VOICE_FEMALE = "a028a5fcea6342d299303bda3b1ffe51"

sys.path.insert(0, str(ROOT / "scripts"))
from make_dying_noise import write_wav, band_noise, light_crackle  # noqa: E402

# (файл, звук-название, soundcloud url, начало, конец)
TRACKS = [
    ("old_ruki", "Руки Вверх — Крошка моя", "https://soundcloud.com/ryki-vverh/ruki-vverkh-kroshka-moya", 5.0, 95.0),
    ("old_razmer", "Русский размер — Ангел дня", "https://soundcloud.com/eugene-schapov/angel-dnya-2000", 15.0, 105.0),
    ("old_leningrad", "Ленинград — WWW", "https://soundcloud.com/user-1804142/leningrad-www", 0.0, 90.0),
    ("old_kino", "Кино — Группа крови", "https://soundcloud.com/kino-119988254/gruppa-krovi", 50.0, 140.0),
    ("old_shatunov", "Юрий Шатунов — Белые розы", "https://soundcloud.com/yurii-shatunov/belye-rozy", 10.0, 100.0),
    ("old_sektor", "Сектор Газа — Лирика", "https://soundcloud.com/user-23135502/sektor-gaza-lirika", 15.0, 105.0),
    ("old_ivanushki", "Иванушки International — Тополиный пух", "https://soundcloud.com/tigirana-moore/ivanushki-topolinny-puh", 10.0, 100.0),
    ("old_mirage", "Мираж — Музыка нас связала", "https://soundcloud.com/minsktechno/d60f5egvjwoa", 10.0, 100.0),
    ("old_tehnologia", "Технология — Нажми на кнопку", "https://soundcloud.com/alexandertip/technologiyanagminaknopky", 10.0, 100.0),
]

EXTRA = [
    ("old_chastushki", "Сектор Газа — Частушки", "https://soundcloud.com/haregar37/chastushki", 10.0, 100.0),
    ("old_nazhmi", "Сектор Газа — Нажми на газ", "https://soundcloud.com/ishii-974317771/nazhmi-na-gaz-sektor-gaza", 0.0, 85.0),
    ("old_radioactive", "Сектор Газа — Радиоактивная улыбка", "https://soundcloud.com/gogougogoog/radioaktivnaya-ulybka", 10.0, 100.0),
    ("old_eksponat", "Ленинград — Экспонат", "https://soundcloud.com/user-hardcore/rozw0hdssxoy", 0.0, 90.0),
]


def key():
    for p in (ROOT / ".env", ROOT.parent / "videos" / "smeshnoe-video" / ".env"):
        if p.exists():
            for l in p.read_text().splitlines():
                if l.startswith("FISH_API_KEY="):
                    return l.split("=", 1)[1].strip()
    raise SystemExit("no FISH_API_KEY")


def tts(text, out):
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
           "silenceremove=stop_periods=-1:stop_duration=0.25:stop_threshold=-45dB:stop_silence=0.15,"
           "highpass=f=280,lowpass=f=3400,loudnorm=I=-14:TP=-1.2:LRA=9")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(tmp), "-af", flt,
                    "-ar", str(SR), "-ac", "1", "-c:a", "pcm_s16le", str(out)], check=True)
    tmp.unlink(missing_ok=True)


def fetch(name, url, start, end):
    src = TMP / f"{name}.wav"
    if not src.exists():
        subprocess.run(["yt-dlp", "--no-warnings", "-f", "bestaudio", "-x", "--audio-format", "wav",
                        "-o", str(TMP / f"{name}.%(ext)s"), url], check=True)
    dst = TMP / f"{name}_{start}_{end}.wav"
    flt = "highpass=f=250,lowpass=f=3400,loudnorm=I=-15:TP=-1.2:LRA=10"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(src), "-ss", str(start), "-to", str(end),
                    "-af", flt, "-ar", str(SR), "-ac", "1", "-c:a", "pcm_s16le", str(dst)], check=True)
    with wave.open(str(dst), "rb") as w:
        return np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").astype(np.float32) / 32768.0


def save(x, name, noise=0.02, crackle=18, seed=31):
    x = x - np.mean(x)
    x = x / (np.max(np.abs(x)) + 1e-9) * 0.9
    x = x + band_noise(len(x), seed) * noise
    x = light_crackle(x, crackle, 0.12, seed + 2)
    x = x / (np.max(np.abs(x)) + 1e-9) * 0.95
    out = SFX / f"{name}.wav"
    write_wav(out, x.astype(np.float32))
    shutil.copy(out, RUNTIME / f"{name}.wav")
    print(name, round(len(x) / SR, 2), "s")


def main():
    g = PROMPTS / "old_greet.wav"
    tts("Московская служба олдскульных песен. Нажмите один — Руки Вверх. Два — Русский размер. "
        "Три — Ленинград. Четыре — Виктор Цой. Пять — Юрий Шатунов. "
        "Шесть — Сектор Газа. Семь — Иванушки Интернешнл. Восемь — Мираж. Девять — Технология. "
        "Нажмите ноль, чтобы услышать меню ещё раз. "
        "Нажмите звёздочку, чтобы услышать дополнительные песни.", g)
    shutil.copy(g, RUNTIME / "old_greet.wav")
    print("old_greet", round(len(g.read_bytes()) / 16000, 2), "s")
    g2 = PROMPTS / "old_greet2.wav"
    tts("Дополнительные песни. Нажмите один — Сектор Газа, Частушки. "
        "Два — Сектор Газа, Нажми на газ. Три — Сектор Газа, Радиоактивная улыбка. "
        "Четыре — Ленинград, Экспонат. Нажмите ноль, чтобы вернуться в главное меню.", g2)
    shutil.copy(g2, RUNTIME / "old_greet2.wav")
    print("old_greet2", round(len(g2.read_bytes()) / 16000, 2), "s")
    for name, title, url, st, en in TRACKS + EXTRA:
        x = fetch(name, url, st, en)
        save(x, name)


if __name__ == "__main__":
    main()
