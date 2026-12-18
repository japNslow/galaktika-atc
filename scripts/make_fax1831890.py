#!/usr/bin/env python3
"""+7 495 183-18-90 — «прибор».

- Обычно: 6 секунд циклично повторяется странный сигнал прибора (цикл 0.75 с × 8)
  и связь молча сбрасывается.
- Иногда: голос говорит «Прибор занят.» + короткие гудки и молча сбрасывается.
"""
import json, pathlib, shutil, subprocess, sys, time, urllib.request, wave
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parent.parent
SR = 8000
SFX = ROOT / "audio" / "sfx"
PROMPTS = ROOT / "audio" / "prompts"
RUNTIME = ROOT / "runtime" / "var" / "lib" / "asterisk" / "sounds" / "galaktika"
VOICE_FEMALE = "a028a5fcea6342d299303bda3b1ffe51"  # Русский Автоответчик

sys.path.insert(0, str(ROOT / "scripts"))
from make_dying_noise import write_wav, band_noise, light_crackle, bitcrush  # noqa: E402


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


def readwav(p):
    with wave.open(str(p), "rb") as w:
        return np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").astype(np.float32) / 32768.0


def tone(freq, dur, amp=0.5):
    t = np.arange(int(dur * SR)) / SR
    return (amp * np.sin(2 * np.pi * freq * t)).astype(np.float32)


def main():
    # 1) странный зацикленный сигнал «прибора»: цикл 0.75 с × 8 = 6 секунд
    cyc = np.concatenate([
        tone(660, 0.11, 0.45), np.zeros(int(0.02 * SR), dtype=np.float32),
        tone(880, 0.11, 0.45), np.zeros(int(0.02 * SR), dtype=np.float32),
        tone(1100, 0.11, 0.45), np.zeros(int(0.06 * SR), dtype=np.float32),
    ])
    cyc = np.concatenate([cyc, np.zeros(int(0.75 * SR) - len(cyc), dtype=np.float32)])
    loop = np.tile(cyc, 8)  # 6.0 s
    loop += band_noise(len(loop), 183) * 0.025
    loop = bitcrush(loop, 6, 2)
    loop = loop / (np.max(np.abs(loop)) + 1e-9) * 0.92
    out = SFX / "fax_1831890.wav"
    write_wav(out, loop.astype(np.float32))
    shutil.copy(out, RUNTIME / "fax_1831890.wav")
    print("fax_1831890.wav (loop signal)", round(len(loop) / SR, 2), "s")

    # 2) «Прибор занят.» + короткие гудки
    v = PROMPTS / "pribor_zanyat_voice.wav"
    tts("Прибор занят.", v)
    beep = np.concatenate([tone(480, 0.35, 0.35) + tone(620, 0.35, 0.35),
                           np.zeros(int(0.35 * SR), dtype=np.float32)])
    busy = np.concatenate([readwav(v), np.zeros(int(0.15 * SR), dtype=np.float32),
                           beep, beep, beep, beep])
    busy = busy / (np.max(np.abs(busy)) + 1e-9) * 0.92
    out2 = PROMPTS / "pribor_zanyat.wav"
    write_wav(out2, busy.astype(np.float32))
    shutil.copy(out2, RUNTIME / "pribor_zanyat.wav")
    print("pribor_zanyat.wav", round(len(busy) / SR, 2), "s")


if __name__ == "__main__":
    main()
