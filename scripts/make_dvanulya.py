#!/usr/bin/env python3
"""+7 484 234-99-81 — компания «Два Нуля».

1. Женский автоответчик: «Вы позвонили в компанию „Два Нуля“…»
2. 60 секунд ожидания оператора под музыку из лифта (Kevin MacLeod — Local Forecast)
3. Сломанный факс (fax_40910.wav)
"""
import pathlib, subprocess, sys, wave, time, urllib.request, json, shutil
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parent.parent
SR = 8000
SFX = ROOT / "audio" / "sfx"
PROMPTS = ROOT / "audio" / "prompts"
RUNTIME = ROOT / "runtime" / "var" / "lib" / "asterisk" / "sounds" / "galaktika"
TMP = pathlib.Path("/tmp/opencode")
VOICE_FEMALE = "a028a5fcea6342d299303bda3b1ffe51"  # Русский Автоответчик


def key():
    for p in (ROOT / ".env", ROOT.parent / "videos" / "smeshnoe-video" / ".env"):
        if p.exists():
            for l in p.read_text().splitlines():
                if l.startswith("FISH_API_KEY="):
                    return l.split("=", 1)[1].strip()
    raise SystemExit("FISH_API_KEY not found")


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
    tmp = out.with_suffix(".raw.wav")
    tmp.write_bytes(raw)
    flt = ("silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.05,"
           "silenceremove=stop_periods=-1:stop_duration=0.25:stop_threshold=-45dB:stop_silence=0.15,"
           "highpass=f=280,lowpass=f=3400,loudnorm=I=-14:TP=-1.2:LRA=9")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(tmp), "-af", flt, "-ar", str(SR), "-ac", "1",
                    "-c:a", "pcm_s16le", str(out)], check=True)
    tmp.unlink(missing_ok=True)


def readwav(p):
    with wave.open(str(p), "rb") as w:
        return np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").astype(np.float32) / 32768.0


def writewav(p, x):
    x = np.clip(x, -1, 1)
    with wave.open(str(p), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((x * 32767).astype("<i2").tobytes())


def main():
    # 1) приветствие автоответчика
    text = ("Здравствуйте! Вы позвонили в компанию «Два Нуля». "
            "Чтобы связаться с сотрудником, наберите его номер в тональном режиме. "
            "Или оставайтесь на линии и ожидайте оператора.")
    greet = PROMPTS / "dvanulya_greet.wav"
    tts(text, greet)
    shutil.copy(greet, RUNTIME / "dvanulya_greet.wav")
    print("dvanulya_greet.wav", round(len(readwav(greet)) / SR, 2), "s")

    # 2) 60 секунд ожидания оператора под музыку из лифта
    src = TMP / "elevator_km.wav"
    if not src.exists():
        subprocess.run(["yt-dlp", "--no-warnings", "-f", "bestaudio", "-x", "--audio-format", "wav",
                        "-o", str(TMP / "elevator_km.%(ext)s"),
                        "https://soundcloud.com/user-428259514/kevin-macleod-local-forecast"], check=True)
    src8k = TMP / "elevator_km_8k.wav"
    if not src8k.exists():
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(src), "-ar", str(SR), "-ac", "1",
                        "-c:a", "pcm_s16le", str(src8k)], check=True)
    music = readwav(src8k)
    dur = 60.0; n = int(dur * SR)
    start = int(8 * SR)
    seg = music[start:]
    while len(seg) < n:
        seg = np.concatenate([seg, music])
    seg = seg[:n].copy()
    f = int(0.3 * SR); seg[:f] *= np.linspace(0, 1, f); seg[-f:] *= np.linspace(1, 0, f)
    seg = seg / (np.max(np.abs(seg)) + 1e-6) * 0.8
    hold = SFX / "dvanulya_hold.wav"
    writewav(hold, seg)
    shutil.copy(hold, RUNTIME / "dvanulya_hold.wav")
    print("dvanulya_hold.wav", round(len(seg) / SR, 1), "s")

    # 3) сломанный факс уже есть: audio/sfx/fax_40910.wav


if __name__ == "__main__":
    main()
