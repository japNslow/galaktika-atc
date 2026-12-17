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


def tts(text, out_wav):
    """Озвучка встроенным в Linux espeak-ng (старый мрачный английский голос)."""
    tmp = out_wav + ".raw.wav"
    tmp_out = out_wav + ".tmp.wav"
    subprocess.run(["espeak-ng", "-v", "en-gb", "-s", "122", "-p", "20", "-a", "185",
                    "-g", "4", "-w", tmp, text], check=True)
    flt = ("highpass=f=150,lowpass=f=2700,bass=g=5:f=140,"
           "aecho=0.8:0.65:55|120:0.35|0.22,"
           "loudnorm=I=-14:TP=-1.2:LRA=9")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", tmp, "-af", flt,
                    "-ar", "8000", "-ac", "1", "-c:a", "pcm_s16le", tmp_out], check=True)
    # атомарно: файл появляется только когда полностью готов
    os.replace(tmp_out, out_wav)
    pathlib.Path(tmp).unlink(missing_ok=True)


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
