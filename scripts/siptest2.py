#!/usr/bin/env python3
"""Мини SIP-клиент для прогона IVR без телефонного софтфона.

Регистрируется как 1001, звонит на 79273840910, шлёт DTMF в нужные моменты
(INFO application/dtmf-relay) и печатает RTP-трафик (частота/кодек, громкость).
Запуск: python3 scripts/siptest2.py [цифры...]
"""
import socket, re, time, random, hashlib, sys, struct, threading

SIP = "127.0.0.1"; PORT = 5060; LOCAL = "127.0.0.1"
USER = "1001"; PASS = "galaktika1001"; NUMBER = "79273840910"
DIGITS = sys.argv[1:] or ["1"]
s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); s.bind((LOCAL, 0)); s.settimeout(0.5)
lp = s.getsockname()[1]; rtp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); rtp.bind((LOCAL, 0)); rtp.settimeout(0.5)
rtp_port = rtp.getsockname()[1]
print("SIP port", lp, "RTP port", rtp_port)
got_rtp = []


def md5(x): return hashlib.md5(x.encode()).hexdigest()
def branch(): return "z9hG4bK%08d" % random.randint(1, 10**9)
def digest(r, method, uri):
    t = r.decode("latin1", "replace")
    m = re.search(r'nonce="([^"]+)"', t); realm = re.search(r'realm="([^"]+)"', t); realm = realm.group(1) if realm else "asterisk"
    ha1 = md5(f"{USER}:{realm}:{PASS}"); ha2 = md5(f"{method}:{uri}"); resp = md5(f"{ha1}:{m.group(1)}:{ha2}")
    return f'Authorization: Digest username="{USER}", realm="{realm}", nonce="{m.group(1)}", uri="{uri}", response="{resp}", algorithm=MD5\r\n'


def send(m): s.sendto(m.encode(), (SIP, PORT))
def recv(t=1.0):
    end = time.time() + t
    while time.time() < end:
        try: return s.recvfrom(65536)[0]
        except socket.timeout: pass
    return b""

callid = "c%d" % random.randint(1, 10**9); ftag = "r%d" % random.randint(1, 10**9)
def register(auth=""):
    m = (f"REGISTER sip:{SIP} SIP/2.0\r\nVia: SIP/2.0/UDP {LOCAL}:{lp};branch={branch()};rport\r\nMax-Forwards: 70\r\n"
         f"From: <sip:{USER}@{SIP}>;tag={ftag}\r\nTo: <sip:{USER}@{SIP}>\r\nCall-ID: reg{callid}\r\n"
         f"CSeq: 1 REGISTER\r\nContact: <sip:{USER}@{LOCAL}:{lp}>\r\nExpires: 300\r\n{auth}Content-Length: 0\r\n\r\n")
    send(m); return recv(2)
r = register(); print("REG:", r.split(b"\r\n")[0].decode())
if b"401" in r: r = register(digest(r, "REGISTER", f"sip:{SIP}")); print("REG2:", r.split(b"\r\n")[0].decode())

cid = "inv%d" % random.randint(1, 10**9); ftag2 = "t%d" % random.randint(1, 10**9)
sdp = (f"v=0\r\no=- 1 1 IN IP4 {LOCAL}\r\ns=-\r\nc=IN IP4 {LOCAL}\r\nt=0 0\r\nm=audio {rtp_port} RTP/AVP 0 8 101\r\n"
       f"a=rtpmap:0 PCMU/8000\r\na=rtpmap:8 PCMA/8000\r\na=rtpmap:101 telephone-event/8000\r\na=fmtp:101 0-16\r\na=sendrecv\r\n")
def invite(auth="", csq=1):
    m = (f"INVITE sip:{NUMBER}@{SIP} SIP/2.0\r\nVia: SIP/2.0/UDP {LOCAL}:{lp};branch={branch()};rport\r\nMax-Forwards: 70\r\n"
         f"From: <sip:{USER}@{SIP}>;tag={ftag2}\r\nTo: <sip:{NUMBER}@{SIP}>\r\nCall-ID: {cid}\r\nCSeq: {csq} INVITE\r\n"
         f"Contact: <sip:{USER}@{LOCAL}:{lp}>\r\nAllow: INVITE, ACK, BYE, CANCEL, OPTIONS, MESSAGE, INFO, UPDATE\r\nSupported: replaces\r\n"
         f"Content-Type: application/sdp\r\n{auth}Content-Length: {len(sdp)}\r\n\r\n{sdp}")
    send(m); return recv(2)
r = invite(); print("INV1:", r.split(b"\r\n")[0].decode())
if b"401" in r: r = invite(digest(r, "INVITE", f"sip:{NUMBER}@{SIP}"), 2); print("INV2:", r.split(b"\r\n")[0].decode())
to_line = ""; remote_rtp = None
t0 = time.time(); ack = False; next_d = 34.0; di = 0; try_r = r
while time.time() - t0 < 40:
    d = recv(0.2)
    if d:
        t = d.decode("latin1", "replace")
        first = t.split("\r\n")[0]
        if first.startswith("SIP/"):
            print("%5.1fs <- %s" % (time.time() - t0, first))
            if " 200 " in first and "INVITE" in t and not ack:
                to_line = re.search(r"^To:.*$", t, re.M).group(0).strip()
                m = re.search(r"c=IN IP4 (\S+)", t); 
                if m: remote_rtp = (m.group(1), int(re.search(r"m=audio (\d+)", t).group(1)))
                ack = (f"ACK sip:{NUMBER}@{SIP} SIP/2.0\r\nVia: SIP/2.0/UDP {LOCAL}:{lp};branch={branch()};rport\r\nMax-Forwards: 70\r\n"
                       f"From: <sip:{USER}@{SIP}>;tag={ftag2}\r\n{to_line}\r\nCall-ID: {cid}\r\nCSeq: 2 ACK\r\nContent-Length: 0\r\n\r\n")
                send(ack); ack = True; print("ACK sent, remote RTP", remote_rtp)
            if any(x in first for x in ("100", "180", "183", "200")) and "INVITE" not in first: pass
        else:
            print("%5.1fs <- %s" % (time.time() - t0, first))
    # RTP
    try:
        rd = rtp.recvfrom(4096)[0]
        if len(rd) >= 12:
            pt = rd[1] & 0x7F; seq, ts = struct.unpack(">HH", rd[2:6])
            got_rtp.append((pt, seq, len(rd)))
            if len(got_rtp) <= 3: print("   RTP pt=%d seq=%d len=%d" % (pt, seq, len(rd)))
    except socket.timeout: pass
    if ack and di < len(DIGITS) and time.time() - t0 >= next_d:
        dig = DIGITS[di]; cseq = 3 + di
        info_body = f"Signal={dig}\r\nDuration=160\r\n"
        info = (f"INFO sip:{NUMBER}@{SIP} SIP/2.0\r\nVia: SIP/2.0/UDP {LOCAL}:{lp};branch={branch()};rport\r\nMax-Forwards: 70\r\n"
                f"From: <sip:{USER}@{SIP}>;tag={ftag2}\r\n{to_line}\r\nCall-ID: {cid}\r\nCSeq: {cseq} INFO\r\n"
                f"Content-Type: application/dtmf-relay\r\nContent-Length: {len(info_body)}\r\n\r\n{info_body}")
        s.sendto(info.encode(), (SIP, PORT)); print("%5.1fs -> INFO DTMF %s" % (time.time() - t0, dig))
        if remote_rtp:
            for k in range(12):
                ev = bytes([int(dig), 0x0A if k < 10 else 0x8A, 10]) + struct.pack(">H", 160 + k*160)
                rtp.sendto(bytes([0x80, 101, 0x00, 0x01, 0, 0, 0, 0, 0, 0, 0, 0]) + ev, remote_rtp)
            print("        + RFC2833 event", dig)
        di += 1; next_d = time.time() - t0 + 8
print("RTP packets:", len(got_rtp), "first pts", sorted(set(p for p, _, _ in got_rtp)))
