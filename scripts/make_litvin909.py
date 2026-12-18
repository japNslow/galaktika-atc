#!/usr/bin/env python3
"""909 — Михаил Литвин: АТС называет имя, популярные мемы, в конце
«ну ка иди сюда, я тебе ща разъебу калитку, нахуй» + сброс.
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

# популярные мемы Литвина (порядок воспроизведения)
MEMES = [
    ("lit_sound", "oiiJOsyP6gw"),      # звук литвина
    ("lit_cha", "SpwyPOxPaSM"),        # Литвин — ЧА ЩА
    ("lit_orig", "KRgpvUslV0k"),       # оригинальный мем с Литвином
    ("lit_mem", "-Qg26ObXSYs"),        # ИДИ СЮДА Я ТЕБЕ КАЛИТКУ РАЗНЕСУ
]
FINAL = ("lit_final", "rSMOGpdcvkU")   # ну ка иди сюда я тебе ща разьебу калитку нахуй


def key():
    for p in (ROOT / ".env", ROOT.parent / "videos" / "smeshnoe-video" / ".env"):
        if p.exists():
            for l in p.read_text().splitlines():
                if l.startswith("FISH_API_KEY="):
                    return l.split("=", 1)[1].strip()
    raise SystemExit("no FISH_API_KEY")


def fetch(name, vid):
    src = TMP / f"{name}.wav"
    if not src.exists():
        subprocess.run(["yt-dlp", "--no-warnings", "-f", "bestaudio", "-x", "--audio-format", "wav",
                        "-o", str(TMP / f"{name}.%(ext)s"),
                        f"https://www.youtube.com/watch?v={vid}"], check=True)
    dst = TMP / f"{name}_8k.wav"
    flt = ("silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.05,"
           "silenceremove=stop_periods=-1:stop_duration=0.25:stop_threshold=-45dB:stop_silence=0.15,"
           "highpass=f=250,lowpass=f=3400,loudnorm=I=-15:TP=-1.2:LRA=10")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(src), "-af", flt,
                    "-ar", str(SR), "-ac", "1", "-c:a", "pcm_s16le", str(dst)], check=True)
    with wave.open(str(dst), "rb") as w:
        return np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").astype(np.float32) / 32768.0


def tts_name(out):
    text = "Михаил Литвин."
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


def readwav(p):
    with wave.open(str(p), "rb") as w:
        return np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").astype(np.float32) / 32768.0


def writewav(p, x):
    x = np.clip(x, -1, 1)
    with wave.open(str(p), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((x * 32767).astype("<i2").tobytes())


def main():
    name = PROMPTS / "litvin_name.wav"
    tts_name(name)
    shutil.copy(name, RUNTIME / "litvin_name.wav")
    parts = [readwav(name)]
    gap = np.zeros(int(0.15 * SR), dtype=np.float32)
    for n, vid in MEMES:
        x = fetch(n, vid)
        x = x / (np.max(np.abs(x)) + 1e-6) * 0.9
        parts += [x, gap]
        print(n, round(len(x) / SR, 2), "s")
    f, fvid = FINAL
    fx = fetch(f, fvid)
    fx = fx / (np.max(np.abs(fx)) + 1e-6) * 0.95
    parts += [fx, np.zeros(int(0.2 * SR), dtype=np.float32)]
    mix = np.concatenate(parts)
    mix = mix / (np.max(np.abs(mix)) + 1e-6) * 0.95
    out = SFX / "litvin_909.wav"
    writewav(out, mix)
    shutil.copy(out, RUNTIME / "litvin_909.wav")
    print("litvin_909.wav", round(len(mix) / SR, 2), "s")


if __name__ == "__main__":
    main()
