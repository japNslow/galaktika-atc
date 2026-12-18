#!/usr/bin/env python3
"""+7 484 234-99-81 — компания «Два Нуля».

1. Женский автоответчик: «Вы позвонили в компанию „Два Нуля“…»
2. 60 секунд ожидания оператора под старую музыку ожидания МТС
3. Сломанный факс БЕЗ dial-up (без гудка и хэндшейка — сразу передача/скрип)

Плюс звуки для «ожидания сотрудника» на любой трёхзначный номер:
  employee_hold_music.wav — The Girl from Ipanema (классическая музыка ожидания)
  employee_hold_prompt.wav — «Ожидайте ответа сотрудника.»
Для номера +7 484 234-99-81 все файлы дополнительно деградированы (*_bad.wav):
узкая полоса, GSM-кодек, плавающая громкость, гул 50 Гц, шум, треск, всплески помех и провалы.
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

sys.path.insert(0, str(ROOT / "scripts"))
from make_dying_noise import band_noise, light_crackle, bitcrush  # noqa: E402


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


def to8k(src, dst):
    if not pathlib.Path(dst).exists():
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(src), "-ar", str(SR), "-ac", "1",
                        "-c:a", "pcm_s16le", str(dst)], check=True)
    return readwav(dst)


def hold_from(music, dur=60.0, start_s=8.0):
    n = int(dur * SR)
    seg = music[int(start_s * SR):]
    while len(seg) < n:
        seg = np.concatenate([seg, music])
    seg = seg[:n].copy()
    # никаких плавных фейдов — обрыв как на реальной АТС
    return seg / (np.max(np.abs(seg)) + 1e-6) * 0.8


def gsm_roundtrip(x, tag):
    """Прогон через настоящий GSM 06.10 (как в старой сотовой/АТС линии)."""
    tmp = TMP / f"_gsm_{tag}_in.wav"
    writewav(tmp, x)
    gsm = TMP / f"_gsm_{tag}.gsm"
    out = TMP / f"_gsm_{tag}_out.wav"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(tmp), "-c:a", "gsm",
                    "-ar", str(SR), "-ac", "1", "-f", "gsm", str(gsm)], check=True)
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(gsm), "-ar", str(SR), "-ac", "1",
                    "-c:a", "pcm_s16le", str(out)], check=True)
    y = readwav(out)
    for p in (tmp, gsm, out):
        pathlib.Path(p).unlink(missing_ok=True)
    if len(y) < len(x):
        y = np.concatenate([y, np.zeros(len(x) - len(y), dtype=np.float32)])
    return y[:len(x)].astype(np.float32)


def degrade(x, seed=484):
    """Реалистично убитая линия: узкая полоса, GSM-компрессия, гул, плавание
    громкости, редкие всплески помех, треск, короткие провалы, лёгкий перегруз."""
    x = x - np.mean(x)
    x = x / (np.max(np.abs(x)) + 1e-9) * 0.85
    n = len(x)
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(n, 1.0 / SR)
    mask = np.ones_like(f, dtype=np.float32)
    mask[(f < 300) | (f > 3000)] = 0.10
    x = np.fft.irfft(X * mask, n=n).astype(np.float32)
    x = gsm_roundtrip(x, f"{seed}_{n}")
    x = x / (np.max(np.abs(x)) + 1e-9) * 0.88
    t = np.arange(n) / SR
    # «дыхание» линии: медленно плавает громкость
    x *= (0.92 + 0.08 * np.sin(2 * np.pi * 0.6 * t + seed)).astype(np.float32)
    # фон 50 Гц с гармониками
    x += 0.016 * np.sin(2 * np.pi * 50 * t) + 0.007 * np.sin(2 * np.pi * 100 * t)
    # ровный шум + редкие всплески помех
    x += band_noise(n, seed) * 0.032
    rng = np.random.default_rng(seed)
    for _ in range(max(2, int(n / SR * 0.06))):
        pos = int(rng.uniform(0.1, max(0.2, n / SR - 0.4)) * SR)
        ln = int(rng.uniform(0.08, 0.3) * SR)
        burst = band_noise(ln, int(rng.integers(0, 100000))) * float(rng.uniform(0.06, 0.13))
        x[pos:pos + ln] += burst[: min(ln, n - pos)]
    x = light_crackle(x, 35, 0.18, seed + 3)
    # короткие провалы (обрывки связи)
    for _ in range(max(1, int(n / SR * 0.3))):
        pos = int(rng.uniform(0.2, max(0.3, n / SR - 0.2)) * SR)
        ln = int(rng.uniform(0.02, 0.06) * SR)
        x[pos:pos + ln] *= 0.08 if rng.random() < 0.6 else 0.3
    # лёгкий перегруз лампы/тракта
    x = np.tanh(x * 1.3) / np.tanh(1.3)
    # короткое эхо линии
    d = int(0.018 * SR)
    y = x.copy(); y[d:] += 0.10 * x[:-d]
    y = y / (np.max(np.abs(y)) + 1e-9) * 0.95
    return y.astype(np.float32)


def save_bad(x, name, seed=484):
    out = SFX / f"{name}_bad.wav"
    writewav(out, degrade(x, seed))
    shutil.copy(out, RUNTIME / f"{name}_bad.wav")
    print(f"{name}_bad.wav", round(len(x) / SR, 2), "s")


def main():
    # 1) приветствие автоответчика
    text = ("Здравствуйте! Вы позвонили в компанию «Два Нуля». "
            "Чтобы связаться с сотрудником, наберите его номер в тональном режиме. "
            "Или оставайтесь на линии и ожидайте оператора.")
    greet = PROMPTS / "dvanulya_greet.wav"
    tts(text, greet)
    shutil.copy(greet, RUNTIME / "dvanulya_greet.wav")
    print("dvanulya_greet.wav", round(len(readwav(greet)) / SR, 2), "s")

    # 2) 60 секунд ожидания оператора под старую музыку ожидания МТС
    src = TMP / "mts_hold.wav"
    if not src.exists():
        subprocess.run(["yt-dlp", "--no-warnings", "-f", "bestaudio", "-x", "--audio-format", "wav",
                        "-o", str(TMP / "mts_hold.%(ext)s"),
                        "https://www.youtube.com/watch?v=1TsmSIohyjk"], check=True)
    music = to8k(src, TMP / "mts_hold_8k.wav")
    hold = SFX / "dvanulya_hold.wav"
    writewav(hold, hold_from(music, 60.0, 0.0))
    shutil.copy(hold, RUNTIME / "dvanulya_hold.wav")
    print("dvanulya_hold.wav 60.0 s (MTS hold)")

    # 3) сломанный факс без dial-up: берём fax_40910.wav начиная с 19.5 с
    #    (после гудка 425 Гц, хэндшейка и трёх бипов ошибки — сразу скрип передачи)
    fax = readwav(SFX / "fax_40910.wav")
    fax_nd = fax[int(19.5 * SR):].copy()
    out = SFX / "fax_nodialup.wav"
    writewav(out, fax_nd)
    shutil.copy(out, RUNTIME / "fax_nodialup.wav")
    print("fax_nodialup.wav", round(len(fax_nd) / SR, 2), "s")

    # 4) ожидание сотрудника для любого трёхзначного номера:
    #    другая музыка — Tim Carleton «Opus No. 1» (Cisco hold music)
    opus = TMP / "hold_opus.wav"
    if not opus.exists():
        subprocess.run(["yt-dlp", "--no-warnings", "-f", "bestaudio", "-x", "--audio-format", "wav",
                        "-o", str(TMP / "hold_opus.%(ext)s"),
                        "https://soundcloud.com/iseethroughwalls-com/tim-carleton-opus-no-1"], check=True)
    ipan = TMP / "ipanema.wav"
    if not ipan.exists():
        subprocess.run(["yt-dlp", "--no-warnings", "-f", "bestaudio", "-x", "--audio-format", "wav",
                        "-o", str(TMP / "ipanema.%(ext)s"),
                        "https://soundcloud.com/mwrankin/astrud-gilberto-and-stan-getz"], check=True)
    hm = to8k(ipan, TMP / "ipanema_8k.wav")
    emp_music = hold_from(hm, 60.0, 5.0)
    writewav(SFX / "employee_hold_music.wav", emp_music)
    shutil.copy(SFX / "employee_hold_music.wav", RUNTIME / "employee_hold_music.wav")
    print("employee_hold_music.wav 60.0 s (The Girl from Ipanema)")

    emp = PROMPTS / "employee_hold_prompt.wav"
    tts("Ожидайте ответа сотрудника.", emp)
    shutil.copy(emp, RUNTIME / "employee_hold_prompt.wav")
    print("employee_hold_prompt.wav", round(len(readwav(emp)) / SR, 2), "s")

    # 5) УБИТАЯ ЛИНИЯ для +7 484 234-99-81: деградированные версии всех файлов
    save_bad(readwav(PROMPTS / "dvanulya_greet.wav"), "dvanulya_greet", 484)
    save_bad(readwav(SFX / "dvanulya_hold.wav"), "dvanulya_hold", 485)
    save_bad(readwav(SFX / "fax_nodialup.wav"), "fax_nodialup", 486)
    save_bad(readwav(PROMPTS / "employee_hold_prompt.wav"), "employee_hold_prompt", 487)
    save_bad(emp_music, "employee_hold_music", 488)


if __name__ == "__main__":
    main()
