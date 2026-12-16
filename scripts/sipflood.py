#!/usr/bin/env python3
"""Мини-имитатор SIP-звонка для проверки IVR ТЦ «Галактика».

Зачем: мягкофон на телефоне (Linphone) не всегда шлёт DTMF как надо,
поэтому этот скрипт сам делает REGISTER (digest), INVITE (с retry на 401),
ACK и шлёт INFO с application/dtmf-relay (Signal=1..), а также поинтересоваться
ответами сервера. Запуск:
    python3 scripts/sipflood.py 1001 galaktika1001 79273840910 1 3 2 0
Аргументы: user password number digit ...  (цифры шлются после ~5с и потом каждые ~9с)
"""
import socket, re, time, random, hashlib, sys, threading

SIP = "127.0.0.1"
PORT = 5060
LOCAL = "127.0.0.1"
USER = sys.argv[1] if len(sys.argv) > 1 else "1001"
PASS = sys.argv[2] if len(sys.argv) > 2 else "galaktika1001"
NUMBER = sys.argv[3] if len(sys.argv) > 3 else "79273840910"
DIGITS = sys.argv[4:] or ["1"]


def md5(x):
    return hashlib.md5(x.encode()).hexdigest()


def branch():
    return "z9hG4bK%08d" % random.randint(1, 10**9)


def digest(r, method, uri):
    r = r.decode("latin1", "replace")
    m = re.search(r'nonce="([^"]+)"', r)
    realm = re.search(r'realm="([^"]+)"', r)
    realm = realm.group(1) if realm else "asterisk"
    ha1 = md5(f"{USER}:{realm}:{PASS}")
    ha2 = md5(f"{method}:{uri}")
    resp = md5(f"{ha1}:{m.group(1)}:{ha2}")
    return (f'Authorization: Digest username="{USER}", realm="{realm}", nonce="{m.group(1)}", '
            f'uri="{uri}", response="{resp}", algorithm=MD5\r\n')


class Sip:
    def __init__(self, port=0):
        self.s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        if port:
            self.s.bind((LOCAL, port))
        else:
            self.s.bind((LOCAL, 0))
        self.s.settimeout(1)
        self.lp = self.s.getsockname()[1]
        self.buf = []
        self.running = True

    def send(self, m):
        self.s.sendto(m.encode(), (SIP, PORT))

    def recv(self, t=1.0):
        end = time.time() + t
        while time.time() < end:
            try:
                d = self.s.recvfrom(65536)[0]
                return d
            except socket.timeout:
                pass
        return b""


def main():
    c = Sip()
    print("local port", c.lp)
    callid = "c%d" % random.randint(1, 10**9)

    def register(auth=""):
        m = (f"REGISTER sip:{SIP} SIP/2.0\r\nVia: SIP/2.0/UDP {LOCAL}:{c.lp};branch={branch()};rport\r\n"
             f"Max-Forwards: 70\r\nFrom: <sip:{USER}@{SIP}>;tag=reg{callid}\r\nTo: <sip:{USER}@{SIP}>\r\n"
             f"Call-ID: reg{callid}\r\nCSeq: {random.randint(1, 9999)} REGISTER\r\n"
             f"Contact: <sip:{USER}@{LOCAL}:{c.lp}>\r\nExpires: 300\r\n{auth}Content-Length: 0\r\n\r\n")
        c.send(m)
        return c.recv(2)

    r = register()
    print("REG:", (r.split(b"\r\n")[0].decode() if r else "no response"))
    if b"401" in r:
        r = register(digest(r, "REGISTER", f"sip:{SIP}"))
        print("REG2:", (r.split(b"\r\n")[0].decode() if r else "no response"))

    sdp = (f"v=0\r\no=- 1 1 IN IP4 {LOCAL}\r\ns=-\r\nc=IN IP4 {LOCAL}\r\nt=0 0\r\n"
           f"m=audio 20000 RTP/AVP 0 8 18\r\na=rtpmap:0 PCMU/8000\r\na=rtpmap:8 PCMA/8000\r\n"
           f"a=rtpmap:18 G729/8000\r\na=sendrecv\r\n")
    callid2 = "inv%d" % random.randint(1, 10**9)
    ftag = "ft%d" % random.randint(1, 10**9)

    def invite(auth="", csq=1):
        m = (f"INVITE sip:{NUMBER}@{SIP} SIP/2.0\r\nVia: SIP/2.0/UDP {LOCAL}:{c.lp};branch={branch()};rport\r\n"
             f"Max-Forwards: 70\r\nFrom: <sip:{USER}@{SIP}>;tag={ftag}\r\nTo: <sip:{NUMBER}@{SIP}>\r\n"
             f"Call-ID: {callid2}\r\nCSeq: {csq} INVITE\r\nContact: <sip:{USER}@{LOCAL}:{c.lp}>\r\n"
             f"Allow: INVITE, ACK, BYE, CANCEL, OPTIONS, MESSAGE, INFO, UPDATE\r\nSupported: replaces\r\n"
             f"Content-Type: application/sdp\r\n{auth}Content-Length: {len(sdp)}\r\n\r\n{sdp}")
        c.send(m)
        return c.recv(2)

    r = invite()
    print("INV1:", (r.split(b"\r\n")[0].decode() if r else "no response"))
    if b"401" in r:
        r = invite(digest(r, "INVITE", f"sip:{NUMBER}@{SIP}"), 2)
        print("INV2:", (r.split(b"\r\n")[0].decode() if r else "no response"))

    # ACK + ждём ответов
    ack_sent = False
    to_hdr = None
    t0 = time.time()
    next_digit_at = 4.0
    di = 0
    while time.time() - t0 < 60:
        d = c.recv(0.25)
        if d:
            txt = d.decode("latin1", "replace")
            line = txt.split("\r\n")[0]
            if line.startswith("SIP/"):
                print("%5.1fs <- %s" % (time.time() - t0, line))
                if " 200 " in line and not ack_sent:
                    to_hdr = re.search(r"^To:.*$", txt, re.M).group(0)
                    m = re.search(r"<sip:[^>]+>", to_hdr)
                    ack = (f"ACK sip:{NUMBER}@{SIP} SIP/2.0\r\nVia: SIP/2.0/UDP {LOCAL}:{c.lp};branch={branch()};rport\r\n"
                           f"Max-Forwards: 70\r\nFrom: <sip:{USER}@{SIP}>;tag={ftag}\r\n{to_hdr}\r\n"
                           f"Call-ID: {callid2}\r\nCSeq: 2 ACK\r\nContent-Length: 0\r\n\r\n")
                    c.send(ack)
                    ack_sent = True
                    print("        ACK sent")
            elif line.startswith(("INVITE", "INFO", "BYE", "MESSAGE", "OPTIONS")):
                print("%5.1fs <- %s" % (time.time() - t0, line))
        if ack_sent and di < len(DIGITS) and time.time() - t0 >= next_digit_at:
            dig = DIGITS[di]
            info = (f"INFO sip:{NUMBER}@{SIP} SIP/2.0\r\nVia: SIP/2.0/UDP {LOCAL}:{c.lp};branch={branch()};rport\r\n"
                    f"Max-Forwards: 70\r\nFrom: <sip:{USER}@{SIP}>;tag={ftag}\r\n{to_hdr}\r\nCall-ID: {callid2}\r\n"
                    f"CSeq: {3 + di} INFO\r\nContent-Type: application/dtmf-relay\r\n"
                    f"Content-Length: 26\r\n\r\nSignal={dig}\r\nDuration=160\r\n")
            c.send(info)
            print("%5.1fs -> INFO DTMF %s" % (time.time() - t0, dig))
            di += 1
            next_digit_at += 8


if __name__ == "__main__":
    main()
