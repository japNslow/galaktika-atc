#!/usr/bin/env python3
"""+7 484 234-99-81 — компания «Два Нуля».

1. Женский автоответчик: «Вы позвонили в компанию „Два Нуля“…»
2. 60 секунд ожидания оператора под старую музыку ожидания МТС
3. Сломанный факс БЕЗ dial-up (без гудка и хэндшейка — сразу передача/скрип)

Плюс звуки для «ожидания сотрудника» на любой трёхзначный номер:
  employee_hold_music.wav — Tim Carleton «Opus No. 1» (Cisco hold music), 120 секунд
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
TMP = ROOT / "audio" / "sources"
TMP.mkdir(parents=True, exist_ok=True)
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


def degrade(x, seed=484, level="hard"):
    """Реалистично убитая линия: узкая полоса, GSM-компрессия (2 прохода),
    гул, плавание громкости, сильные всплески помех, треск, провалы, перегруз."""
    x = x - np.mean(x)
    x = x / (np.max(np.abs(x)) + 1e-9) * 0.85
    n = len(x)
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(n, 1.0 / SR)
    mask = np.ones_like(f, dtype=np.float32)
    mask[(f < 400) | (f > 2400)] = 0.03
    x = np.fft.irfft(X * mask, n=n).astype(np.float32)
    x = gsm_roundtrip(x, f"{seed}_{n}_a")
    x = gsm_roundtrip(x, f"{seed}_{n}_b")
    x = gsm_roundtrip(x, f"{seed}_{n}_c")
    x = gsm_roundtrip(x, f"{seed}_{n}_d")
    x = x / (np.max(np.abs(x)) + 1e-9) * 0.88
    t = np.arange(n) / SR
    # сильнее «дышит» громкость
    x *= (0.60 + 0.40 * np.sin(2 * np.pi * 0.55 * t + seed)).astype(np.float32)
    x += 0.052 * np.sin(2 * np.pi * 50 * t) + 0.024 * np.sin(2 * np.pi * 100 * t)
    x += band_noise(n, seed) * 0.14
    rng = np.random.default_rng(seed)
    for _ in range(max(5, int(n / SR * 0.40))):
        pos = int(rng.uniform(0.05, max(0.1, n / SR - 0.5)) * SR)
        ln = int(rng.uniform(0.08, 0.35) * SR)
        burst = band_noise(ln, int(rng.integers(0, 100000))) * float(rng.uniform(0.22, 0.44))
        x[pos:pos + ln] += burst[: min(ln, n - pos)]
    x = light_crackle(x, 115, 0.45, seed + 3)
    for _ in range(max(4, int(n / SR * 2.0))):
        pos = int(rng.uniform(0.15, max(0.2, n / SR - 0.15)) * SR)
        ln = int(rng.uniform(0.04, 0.18) * SR)
        x[pos:pos + ln] *= 0.01 if rng.random() < 0.7 else 0.2
    x = np.tanh(x * 3.2) / np.tanh(3.2)
    d = int(0.024 * SR)
    y = x.copy(); y[d:] += 0.32 * x[:-d]
    y = y / (np.max(np.abs(y)) + 1e-9) * 0.95
    return y.astype(np.float32)


def degrade_fax(x, seed=486):
    """Факс почти не работает: клочки сигнала, провалы, помехи, обрывы."""
    x = x - np.mean(x)
    x = x / (np.max(np.abs(x)) + 1e-9) * 0.85
    n = len(x)
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(n, 1.0 / SR)
    mask = np.ones_like(f, dtype=np.float32)
    mask[(f < 420) | (f > 2200)] = 0.03
    x = np.fft.irfft(X * mask, n=n).astype(np.float32)
    x = gsm_roundtrip(x, f"{seed}_{n}_a")
    x = gsm_roundtrip(x, f"{seed}_{n}_b")
    x = gsm_roundtrip(x, f"{seed}_{n}_c")
    x = x / (np.max(np.abs(x)) + 1e-9) * 0.9
    rng = np.random.default_rng(seed)
    # рваная связь: куски по 40-200 мс, больше половины выпадает
    out = np.zeros(n, dtype=np.float32)
    pos = 0
    while pos < n:
        ln = int(rng.uniform(0.04, 0.20) * SR)
        seg = x[pos:pos + ln]
        r = rng.random()
        if r < 0.30:
            out[pos:pos + len(seg)] = seg              # что-то слышится
        elif r < 0.38:
            out[pos:pos + len(seg)] = seg * 0.18       # еле слышно
        elif r < 0.55:
            # обрывок повторяется/дёргается
            if len(seg) > 160:
                out[pos:pos + len(seg)] = np.tile(seg[:160], len(seg) // 160 + 1)[:len(seg)] * 0.8
            else:
                out[pos:pos + len(seg)] = seg * 0.5
        else:
            out[pos:pos + len(seg)] = 0.0              # тишина/обрыв
        pos += ln
    x = out
    t = np.arange(n) / SR
    x += 0.025 * np.sin(2 * np.pi * 50 * t) + 0.01 * np.sin(2 * np.pi * 100 * t)
    noise = band_noise(n, seed + 1) * 0.12
    # шум чуть слышен в паузах и поверх клочков
    x += noise
    for _ in range(max(4, int(n / SR * 0.25))):
        p0 = int(rng.uniform(0.05, max(0.1, n / SR - 0.5)) * SR)
        ln = int(rng.uniform(0.1, 0.45) * SR)
        burst = band_noise(ln, int(rng.integers(0, 100000))) * float(rng.uniform(0.16, 0.32))
        x[p0:p0 + ln] += burst[: min(ln, n - p0)]
    x = light_crackle(x, 75, 0.35, seed + 2)
    x = np.tanh(x * 2.0) / np.tanh(2.0)
    x = x / (np.max(np.abs(x)) + 1e-9) * 0.95
    return x.astype(np.float32)


def degrade_music(x, seed=484):
    """Музыка на убитой линии: медленнее и ниже, «плавает» как плёнка,
    детюн-хорус, двойной GSM, сильный перегруз, гулкое эхо, помехи и обрывы."""
    src = x - np.mean(x)
    src = src / (np.max(np.abs(src)) + 1e-9) * 0.85
    n = len(src)
    t = np.arange(n) / SR
    # замедление/понижение тона + жуткое «плавание» скорости
    rate = 0.84 + 0.050 * np.sin(2 * np.pi * 0.31 * t) + 0.018 * np.sin(2 * np.pi * 1.7 * t + 0.7)
    phase = np.cumsum(rate)
    phase = np.clip(phase, 0, n - 2)
    x = np.interp(phase, np.arange(n), src).astype(np.float32)
    # детюн-хорус: второй голос с другой фазой плавания
    rate2 = 0.78 + 0.060 * np.sin(2 * np.pi * 0.43 * t + 1.3)
    phase2 = np.clip(np.cumsum(rate2), 0, n - 2)
    x2 = np.interp(phase2, np.arange(n), src).astype(np.float32)
    x = 0.62 * x + 0.42 * x2
    # узкая полоса
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(n, 1.0 / SR)
    mask = np.ones_like(f, dtype=np.float32)
    mask[(f < 240) | (f > 2200)] = 0.03
    x = np.fft.irfft(X * mask, n=n).astype(np.float32)
    x = gsm_roundtrip(x, f"{seed}_m_a")
    x = gsm_roundtrip(x, f"{seed}_m_b")
    x = gsm_roundtrip(x, f"{seed}_m_c")
    x = x / (np.max(np.abs(x)) + 1e-9) * 0.9
    # тяжёлая тремоло-модуляция и низкий гул
    x *= (0.45 + 0.55 * np.sin(2 * np.pi * 0.8 * t + seed)).astype(np.float32)
    x += 0.045 * np.sin(2 * np.pi * 50 * t) + 0.03 * np.sin(2 * np.pi * 37 * t)
    # жёсткий перегруз
    x = np.tanh(x * 3.6) / np.tanh(3.6)
    # многократное гулкое эхо
    y = x.copy()
    for ms, g in ((70, 0.38), (145, 0.28), (260, 0.20), (410, 0.14), (620, 0.09)):
        d = int(ms * SR / 1000)
        y[d:] += g * x[:-d]
    x = y / (np.max(np.abs(y)) + 1e-9) * 0.9
    # шум, всплески, треск, провалы
    rng = np.random.default_rng(seed)
    x += band_noise(n, seed) * 0.145
    for _ in range(max(6, int(n / SR * 0.35))):
        pos = int(rng.uniform(0.05, max(0.1, n / SR - 0.5)) * SR)
        ln = int(rng.uniform(0.1, 0.5) * SR)
        b = band_noise(ln, int(rng.integers(0, 100000))) * float(rng.uniform(0.16, 0.32))
        x[pos:pos + ln] += b[: min(ln, n - pos)]
    x = light_crackle(x, 110, 0.45, seed + 7)
    for _ in range(max(4, int(n / SR * 1.8))):
        pos = int(rng.uniform(0.1, max(0.15, n / SR - 0.15)) * SR)
        ln = int(rng.uniform(0.03, 0.13) * SR)
        x[pos:pos + ln] *= 0.02 if rng.random() < 0.7 else 0.2
    x = np.tanh(x * 1.5) / np.tanh(1.5)
    x = x / (np.max(np.abs(x)) + 1e-9) * 0.95
    return x.astype(np.float32)


def save_bad(x, name, seed=484):
    out = SFX / f"{name}_bad.wav"
    if name == "fax_nodialup":
        y = degrade_fax(x, seed)
    elif name in ("dvanulya_hold", "employee_hold_music"):
        y = degrade_music(x, seed)
    else:
        y = degrade(x, seed)
    writewav(out, y)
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
    opus = TMP / "hold_opus.wav"
    if not opus.exists():
        subprocess.run(["yt-dlp", "--no-warnings", "-f", "bestaudio", "-x", "--audio-format", "wav",
                        "-o", str(TMP / "hold_opus.%(ext)s"),
                        "https://soundcloud.com/iseethroughwalls-com/tim-carleton-opus-no-1"], check=True)
    hm = to8k(opus, TMP / "hold_opus_8k.wav")
    emp_music = hold_from(hm, 120.0, 0.0)
    writewav(SFX / "employee_hold_music.wav", emp_music)
    shutil.copy(SFX / "employee_hold_music.wav", RUNTIME / "employee_hold_music.wav")
    print("employee_hold_music.wav 120.0 s (Opus No. 1)")

    emp = PROMPTS / "employee_hold_prompt.wav"
    tts("Ожидайте ответа сотрудника.", emp)
    shutil.copy(emp, RUNTIME / "employee_hold_prompt.wav")
    print("employee_hold_prompt.wav", round(len(readwav(emp)) / SR, 2), "s")

    # новые объявления: «направление перегружено» и резервная линия 09-10
    cong = PROMPTS / "dvanulya_congested.wav"
    tts("Направление перегружено. Пожалуйста, оставайтесь на линии. Выполняется переадресация.", cong)
    shutil.copy(cong, RUNTIME / "dvanulya_congested.wav")
    print("dvanulya_congested.wav", round(len(readwav(cong)) / SR, 2), "s")
    res = PROMPTS / "dvanulya_reserve_greet.wav"
    tts("Резервная линия компании «Два Нуля», номер ноль девять — один ноль. Вы дозвонились. "
        "Направление всё ещё перегружено. Спасибо за звонок.", res)
    shutil.copy(res, RUNTIME / "dvanulya_reserve_greet.wav")
    print("dvanulya_reserve_greet.wav", round(len(readwav(res)) / SR, 2), "s")

    # 5) УБИТАЯ ЛИНИЯ для +7 484 234-99-81: деградированные версии всех файлов
    save_bad(readwav(PROMPTS / "dvanulya_greet.wav"), "dvanulya_greet", 484)
    save_bad(readwav(SFX / "dvanulya_hold.wav"), "dvanulya_hold", 485)
    save_bad(readwav(SFX / "fax_nodialup.wav"), "fax_nodialup", 486)
    save_bad(readwav(PROMPTS / "employee_hold_prompt.wav"), "employee_hold_prompt", 487)
    save_bad(emp_music, "employee_hold_music", 488)


if __name__ == "__main__":
    main()
