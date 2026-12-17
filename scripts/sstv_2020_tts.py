#!/usr/bin/env python3
"""Динамическое английское сообщение для +7 495 120-20-20 (SSTV).

Использование: sstv_2020_tts.py <uniqueid> <callerid> <gal_dir>
Генерирует <gal_dir>/sstv_msg_<uniqueid>.wav с датой, временем и номером звонящего.
"""
import datetime, json, os, pathlib, subprocess, sys, time, urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
VOICE_ROBOT = "561fa6fcb74b499091cfbeeb49e2f397"  # Робот (английский)
DIGITS = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine"]
TEENS = ["ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen",
         "seventeen", "eighteen", "nineteen"]
TENS = ["", "", "twenty", "thirty", "forty", "fifty"]
ORDINAL_1 = ["", "first", "second", "third", "fourth", "fifth", "sixth", "seventh", "eighth",
             "ninth", "tenth", "eleventh", "twelfth", "thirteenth", "fourteenth", "fifteenth",
             "sixteenth", "seventeenth", "eighteenth", "nineteenth", "twentieth",
             "twenty-first", "twenty-second", "twenty-third", "twenty-fourth", "twenty-fifth",
             "twenty-sixth", "twenty-seventh", "twenty-eighth", "twenty-ninth", "thirtieth",
             "thirty-first"]
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August",
          "September", "October", "November", "December"]


def key():
    k = os.environ.get("FISH_API_KEY")
    if k:
        return k
    for p in (ROOT / ".env", ROOT.parent / "videos" / "smeshnoe-video" / ".env"):
        if p.exists():
            for l in p.read_text().splitlines():
                if l.startswith("FISH_API_KEY="):
                    return l.split("=", 1)[1].strip()
    raise SystemExit("no FISH_API_KEY")


def tts(text, out_wav):
    body = json.dumps({"text": text, "reference_id": VOICE_ROBOT, "format": "wav",
                       "sample_rate": 44100, "latency": "normal", "temperature": 0.6,
                       "normalize": True}).encode()
    h = {"Authorization": "Bearer " + key(), "Content-Type": "application/json",
         "model": "s3-pro-free"}
    for attempt in range(6):
        try:
            req = urllib.request.Request("https://api.fish.audio/v1/tts", data=body, headers=h, method="POST")
            raw = urllib.request.urlopen(req, timeout=120).read()
            tmp = out_wav + ".raw.wav"
            tmp_out = out_wav + ".tmp.wav"
            pathlib.Path(tmp).write_bytes(raw)
            flt = ("silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.05,"
                   "silenceremove=stop_periods=-1:stop_duration=0.25:stop_threshold=-45dB:stop_silence=0.15,"
                   "asetrate=44100*0.64,aresample=44100,atempo=1.5625,"
                   "highpass=f=150,lowpass=f=2600,bass=g=6:f=140,"
                   "acrusher=bits=6:mix=0.12,"
                   "aecho=0.8:0.7:70|160:0.4|0.25,"
                   "tremolo=f=2.5:d=0.12,"
                   "loudnorm=I=-14:TP=-1.2:LRA=9")
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", tmp, "-af", flt,
                            "-ar", "8000", "-ac", "1", "-c:a", "pcm_s16le", tmp_out], check=True)
            # атомарно: файл появляется только когда полностью готов
            os.replace(tmp_out, out_wav)
            pathlib.Path(tmp).unlink(missing_ok=True)
            return
        except Exception as e:
            print("[sstv_2020] tts retry", attempt, repr(e)[:120], flush=True)
            time.sleep(3 + attempt * 2)
    raise SystemExit("tts failed")


def n2w(n):
    n = int(n)
    if n < 10:
        return DIGITS[n]
    if n < 20:
        return TEENS[n - 10]
    if n < 60:
        t, u = divmod(n, 10)
        return TENS[t] + ("-" + DIGITS[u] if u else "")
    h, rem = divmod(n, 100)
    return DIGITS[h] + " hundred" + (" " + n2w(rem) if rem else "")


def spell_caller(cid):
    cid = (cid or "").strip()
    words = []
    for ch in cid:
        if ch.isdigit():
            words.append(DIGITS[int(ch)])
        elif ch == "+":
            words.append("plus")
    return " ".join(words) if words else "unknown"


def spell_date(now):
    day = ORDINAL_1[now.day] if now.day < len(ORDINAL_1) else str(now.day)
    year = now.year
    if 2000 <= year <= 2099:
        y = year - 2000
        yw = "twenty " + n2w(y) if y else "two thousand"
    else:
        yw = n2w(year)
    return f"{MONTHS[now.month - 1]} {day}, {yw}"


def main():
    if len(sys.argv) < 4:
        raise SystemExit("usage: sstv_2020_tts.py <uniqueid> <callerid> <gal_dir>")
    uid, callerid, gal = sys.argv[1], sys.argv[2], sys.argv[3]
    now = datetime.datetime.now()
    h12 = now.hour
    text = (f"Automated data transmission system. "
            f"Current date: {spell_date(now)}. "
            f"Current time: {n2w(h12)} hours, {n2w(now.minute)} minutes. "
            f"Calling number: {spell_caller(callerid)}. "
            f"Preparing audio file. Audio file prepared. "
            f"Encoding image in Martin M1 format. "
            f"SSTV transmission begins now. Please do not hang up.")
    print("[sstv_2020] text:", text, flush=True)
    out = pathlib.Path(gal) / f"sstv_msg_{uid}.wav"
    tts(text, str(out))
    print("[sstv_2020] ready:", out, flush=True)


if __name__ == "__main__":
    main()
