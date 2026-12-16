#!/usr/bin/env python3
"""Сервис 100 — «точное время» умирающей АТС.

Генерирует голосовой файл с текущим временем с точностью до зептосекунд
(и иоктосекунд), «долго обрабатывает заявку» (генерация файла АТС),
затем диалплан проигрывает файл, ждёт 5 секунд и удаляет его.

Использование: time_100.py <output.wav>
"""
import datetime, json, os, pathlib, random, subprocess, sys, time, urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
SR = 8000
VOICE = "ef9ffe4583b14cada98a27f098fdf934"  # «Прокуренный» (хриплый прокуренный мужик)


def key():
    k = os.environ.get("FISH_API_KEY")
    if k:
        return k
    for p in (ROOT / ".env", ROOT / ".env"):
        if p.exists():
            for l in p.read_text().splitlines():
                if l.startswith("FISH_API_KEY="):
                    return l.split("=", 1)[1].strip()
    sys.exit("no FISH_API_KEY")


def tts(text, out_wav):
    body = json.dumps({"text": text, "reference_id": VOICE, "format": "wav",
                       "sample_rate": 44100, "latency": "normal",
                       "temperature": 0.6, "normalize": True}).encode()
    h = {"Authorization": "Bearer " + key(), "Content-Type": "application/json",
         "model": "s3-pro-free"}
    for attempt in range(6):
        try:
            req = urllib.request.Request("https://api.fish.audio/v1/tts", data=body, headers=h, method="POST")
            raw = urllib.request.urlopen(req, timeout=120).read()
            tmp = out_wav + ".raw.wav"
            pathlib.Path(tmp).write_bytes(raw)
            flt = ("silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.05,"
                   "silenceremove=stop_periods=-1:stop_duration=0.25:stop_threshold=-45dB:stop_silence=0.15,"
                   "loudnorm=I=-16:TP=-1.5:LRA=11")
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", tmp, "-af", flt,
                            "-ar", str(SR), "-ac", "1", "-c:a", "pcm_s16le", out_wav], check=True)
            pathlib.Path(tmp).unlink(missing_ok=True)
            return
        except Exception as e:
            print("[time_100] tts retry", attempt, repr(e)[:120], flush=True)
            time.sleep(3 + attempt * 2)
    raise SystemExit("tts failed")


def ru_digits_group(n):
    """Число 000..999 словами (для точности)."""
    units_m = ["", "один", "два", "три", "четыре", "пять", "шесть", "семь", "восемь", "девять"]
    units_f = ["", "одна", "две", "три", "четыре", "пять", "шесть", "семь", "восемь", "девять"]
    teens = ["десять", "одиннадцать", "двенадцать", "тринадцать", "четырнадцать",
             "пятнадцать", "шестнадцать", "семнадцать", "восемнадцать", "девятнадцать"]
    tens = ["", "", "двадцать", "тридцать", "сорок", "пятьдесят", "шестьдесят",
            "семьдесят", "восемьдесят", "девяносто"]
    hundreds = ["", "сто", "двести", "триста", "четыреста", "пятьсот", "шестьсот",
                "семьсот", "восемьсот", "девятьсот"]
    n = int(n) % 1000
    h, rem = divmod(n, 100)
    t, u = divmod(rem, 10)
    parts = []
    if h:
        parts.append(hundreds[h])
    if t == 1:
        parts.append(teens[u])
    else:
        if t:
            parts.append(tens[t])
        if u:
            parts.append(units_f[u] if parts and False else units_m[u])
    return " ".join(parts) if parts else "ноль"


def spell_time(now):
    h = now.hour
    m = now.minute
    s = now.second
    ns = time.time_ns()
    # дробная часть: наносекунды + случайные «точные» разряды до иоктосекунд (24 знака)
    frac = f"{ns % 1_000_000_000:09d}" + "".join(str(random.randint(0, 9)) for _ in range(15))
    groups = [frac[i:i + 3] for i in range(0, 24, 3)]
    units = [
        ("миллисекунд", "миллисекунды", "миллисекунда"),
        ("микросекунд", "микросекунды", "микросекунда"),
        ("наносекунд", "наносекунды", "наносекунда"),
        ("пикосекунд", "пикосекунды", "пикосекунда"),
        ("фемтосекунд", "фемтосекунды", "фемтосекунда"),
        ("аттосекунд", "аттосекунды", "аттосекунда"),
        ("зептосекунд", "зептосекунды", "зептосекунда"),
        ("иоктосекунд", "иоктосекунды", "иоктосекунда"),
    ]

    def plural(n, forms):
        n = n % 100
        if 11 <= n <= 19:
            return forms[0]
        n = n % 10
        if n == 1:
            return forms[2]
        if 2 <= n <= 4:
            return forms[1]
        return forms[0]

    hh = (ru_digits_group(h) if h else "ноль") + " " + plural(h, ("часов", "часа", "час"))
    mm = (ru_digits_group(m) if m else "ноль") + " " + plural(m, ("минут", "минуты", "минута"))
    ss = (ru_digits_group(s) if s else "ноль") + " " + plural(s, ("секунд", "секунды", "секунда"))
    parts = [f"Залуп-Таймс, блядь. Точное время, нахуй. {hh} {mm} {ss}"]
    for g, (u0, u1, u2) in zip(groups, units):
        val = int(g)
        parts.append(f"{ru_digits_group(val)} {plural(val, (u0, u1, u2))}")
    parts.append("Точность: до иоктосекунд, сука. Файл будет удалён через пять секунд, нахуй. До связи, блядь.")
    return " ".join(parts)


def main():
    if len(sys.argv) < 2:
        sys.exit("usage: time_100.py <output.wav>")
    out = sys.argv[1]
    # «долгая обработка заявки» — АТС генерирует файл (из-за генерации файла АТС норм)
    print("[time_100] заявка принята, генерирую файл...", flush=True)
    time.sleep(8.0)
    now = datetime.datetime.now()
    text = spell_time(now)
    print("[time_100] text:", text, flush=True)
    tts(text, out)
    print("[time_100] готово:", out, flush=True)


if __name__ == "__main__":
    main()
