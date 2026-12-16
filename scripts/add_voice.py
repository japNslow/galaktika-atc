#!/usr/bin/env python3
"""Универсальная генерация голосовой реплики для нового номера/сценария.

Пример:
  python3 scripts/add_voice.py "Алло, это новая линия!" audio/prompts/new_line.wav
  python3 scripts/add_voice.py --voice ef9ffe4583b14cada98a27f098fdf934 \
      --degrade "Тяжёлый голос с помехами" audio/prompts/voice_hard.wav

Ключ Fish Audio (модель s3-pro-free, бесплатная) берётся из FISH_API_KEY
или из файла .env в корне репозитория. См. .env.example.
"""
import argparse, json, os, pathlib, subprocess, sys, time, urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
DEFAULT_VOICE = "a028a5fcea6342d299303bda3b1ffe51"  # «Русский Автоответчик»


def get_key():
    k = os.environ.get("FISH_API_KEY")
    if k:
        return k
    env = ROOT / ".env"
    if env.exists():
        for l in env.read_text().splitlines():
            if l.startswith("FISH_API_KEY="):
                return l.split("=", 1)[1].strip()
    sys.exit("FISH_API_KEY не найден: положите его в .env или переменную окружения")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("text")
    ap.add_argument("out", help="например audio/prompts/hello.wav")
    ap.add_argument("--voice", default=DEFAULT_VOICE, help="reference_id голоса Fish Audio")
    ap.add_argument("--model", default="s3-pro-free")
    ap.add_argument("--format", default="wav")
    ap.add_argument("--degrade", action="store_true", help="наложить эффект умирающей АТС")
    ap.add_argument("--no-phone", action="store_true", help="не резать полосу под телефон")
    a = ap.parse_args()

    out = pathlib.Path(a.out)
    if not out.is_absolute():
        out = ROOT / out
    out.parent.mkdir(parents=True, exist_ok=True)
    body = json.dumps({"text": a.text, "reference_id": a.voice, "format": a.format,
                       "sample_rate": 44100, "latency": "normal", "temperature": 0.7}).encode()
    h = {"Authorization": "Bearer " + get_key(), "Content-Type": "application/json", "model": a.model}
    raw = None
    for attempt in range(6):
        try:
            raw = urllib.request.urlopen(urllib.request.Request("https://api.fish.audio/v1/tts", data=body,
                                                               headers=h, method="POST"), timeout=180).read()
            break
        except Exception as e:
            print("retry", attempt, repr(e)[:120], flush=True)
            time.sleep(3 + attempt * 2)
    if raw is None:
        sys.exit("TTS failed")
    tmp = out.with_suffix(".raw.wav")
    tmp.write_bytes(raw)
    flt = ("silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.05,"
           "silenceremove=stop_periods=-1:stop_duration=0.25:stop_threshold=-45dB:stop_silence=0.15,")
    if not a.no_phone:
        flt += "highpass=f=280,lowpass=f=3400,"
    flt += "loudnorm=I=-16:TP=-1.5:LRA=11"
    clean = out.with_suffix(".clean.wav") if a.degrade else out
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(tmp), "-af", flt,
                    "-ar", "8000", "-ac", "1", "-c:a", "pcm_s16le", str(clean)], check=True)
    tmp.unlink(missing_ok=True)
    if a.degrade:
        sys.path.insert(0, str(ROOT / "scripts"))
        from make_dying_noise import read_wav, write_wav, degrade
        write_wav(out, degrade(read_wav(clean), strength=0.9, seed=42))
        clean.unlink(missing_ok=True)
    print("ok:", out)


if __name__ == "__main__":
    main()
