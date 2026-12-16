"""Генерирует промпты автоответчика ТЦ «Галактика» на +7 927 384-09-10.

TTS: Fish Audio s3-pro-free (ключ из .env или env FISH_API_KEY).
Голос — женский оттенок из библиотеки (по умолчанию «Лена» 6507aa94b79147e1947f5cf3a23399e3).
Если env VOICE_REF задан — используется он.

Выход: audio/prompts/<name>.wav (44.1k mono 16-bit) + audio/prompts/manifest.json
"""
import json, os, pathlib, subprocess, sys, time, urllib.request, urllib.error

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "audio" / "prompts"
OUT.mkdir(parents=True, exist_ok=True)

MODEL = "s3-pro-free"
VOICE = os.environ.get("VOICE_REF", "a028a5fcea6342d299303bda3b1ffe51")  # «Русский Автоответчик» (женский, нейтральный)

PROMPTS = {
    "welcome": (
        "Здравствуйте! Вы позвонили в торговый центр Галактика. "
        "Наш номер телефона: плюс семь, девятьсот двадцать семь, триста восемьдесят четыре, "
        "ноль девять, десять. "
        "Дождитесь, пожалуйста, ответа оператора. "
        "Для получения справочной информации нажмите один. "
        "Для связи с администратором нажмите два. "
        "Для оформления заказа нажмите три. "
        "Для повтора меню нажмите ноль. "
        "Пожалуйста, оставайтесь на линии."
    ),
    "menu_1": (
        "Справочная служба торгового центра Галактика. "
        "Режим работы: с десяти утра до десяти вечера, без выходных. "
        "Адрес: улица Галактическая, дом один. "
        "Для возврата в главное меню нажмите ноль."
    ),
    "menu_2": (
        "Соединяю с администратором. Пожалуйста, оставайтесь на линии. "
        "Ожидание ответа может занять несколько минут."
    ),
    "menu_3": (
        "Оформление заказа. Пожалуйста, назовите номер товара и количество после звукового сигнала. "
        "Для возврата в главное меню нажмите ноль."
    ),
    "repeat": "Выберите пункт меню.",
    "no_input": "Вы ничего не нажали. До свидания!",
    "invalid": "Неверный пункт меню. Попробуйте ещё раз.",
    "operator_busy": "Оператор временно занят. Перевожу на автоответчик. До свидания.",
    "hangup": "Спасибо за звонок в торговый центр Галактика. До свидания!",
}


def key():
    k = os.environ.get("FISH_API_KEY")
    if k:
        return k
    for p in (ROOT / ".env", ROOT / ".env"):
        if p.exists():
            for l in p.read_text().splitlines():
                if l.startswith("FISH_API_KEY="):
                    return l.split("=", 1)[1].strip()
    sys.exit("FISH_API_KEY not found")


def syn(text, out):
    k = key()
    body = json.dumps({"text": text, "reference_id": VOICE, "format": "wav", "sample_rate": 44100,
                       "latency": "normal", "temperature": 0.7}).encode()
    h = {"Authorization": "Bearer " + k, "Content-Type": "application/json", "model": MODEL}
    for attempt in range(4):
        req = urllib.request.Request("https://api.fish.audio/v1/tts", data=body, headers=h, method="POST")
        try:
            r = urllib.request.urlopen(req, timeout=180)
            raw = out.with_suffix(".raw.wav")
            raw.write_bytes(r.read())
            # нормализуем в GSM-ready wav 8k mono + чистим тишину
            flt = ("silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.05,"
                   "silenceremove=stop_periods=-1:stop_duration=0.25:stop_threshold=-45dB:stop_silence=0.15,"
                   "loudnorm=I=-18:TP=-1.5:LRA=11")
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(raw), "-af", flt, "-ar", "8000", "-ac", "1",
                            "-c:a", "pcm_s16le", str(out)], check=True)
            raw.unlink()
            dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(out)],
                                       capture_output=True, text=True).stdout.strip())
            return round(dur, 3)
        except urllib.error.HTTPError as e:
            msg = e.read().decode("utf-8", "replace")[:200]
            print(f"  {out.name}: HTTP {e.code} {msg}", flush=True)
            if e.code in (429, 500, 502, 503, 504):
                time.sleep(2 ** attempt)
                continue
            raise
        except (urllib.error.URLError, TimeoutError, ConnectionError, OSError) as e:
            print(f"  {out.name}: network {e!r} (attempt {attempt + 1})", flush=True)
            time.sleep(2 + attempt * 2)
            continue
    raise SystemExit(f"failed: {out.name}")


if __name__ == "__main__":
    only = set(sys.argv[1:])
    manifest_path = OUT / "manifest.json"
    man = json.loads(manifest_path.read_text()) if manifest_path.exists() else {}
    for name, text in PROMPTS.items():
        out = OUT / f"{name}.wav"
        if only and name not in only:
            continue
        dur = syn(text, out)
        man[name] = {"file": out.name, "text": text, "duration": dur}
        print(f"{name}: {dur}s", flush=True)
    manifest_path.write_text(json.dumps(man, ensure_ascii=False, indent=1))
    print("total", round(sum(v["duration"] for v in man.values()), 1), "s")
