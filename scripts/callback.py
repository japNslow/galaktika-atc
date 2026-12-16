#!/usr/bin/env python3
"""Через delay секунд инициирует обратный звонок с номера +79231509081 на PJSIP/1001.

Использует AMI (manager.conf: galaktika / galaktika_ami_secret, 127.0.0.1:5038).
Запуск: python3 callback.py [delay_seconds]
"""
import socket, sys, time

DELAY = float(sys.argv[1]) if len(sys.argv) > 1 else 15.0
AMI_HOST, AMI_PORT = "127.0.0.1", 5038
AMI_USER, AMI_SECRET = "galaktika", "galaktika_ami_secret"


def ami_cmd(sock, cmd):
    sock.sendall(cmd.encode())


def main():
    print(f"[callback] wait {DELAY}s...", flush=True)
    time.sleep(DELAY)
    s = socket.create_connection((AMI_HOST, AMI_PORT), timeout=10)
    s.settimeout(5)
    # читаем приветствие
    try:
        s.recv(4096)
    except socket.timeout:
        pass
    ami_cmd(s, f"Action: Login\r\nUsername: {AMI_USER}\r\nSecret: {AMI_SECRET}\r\nEvents: off\r\n\r\n")
    time.sleep(0.5)
    try:
        s.recv(8192)
    except socket.timeout:
        pass
    cmd = (
        "Action: Originate\r\n"
        "Channel: PJSIP/1001\r\n"
        "Context: myasokombinat\r\n"
        "Exten: callback\r\n"
        "Priority: 1\r\n"
        "Timeout: 30000\r\n"
        'CallerID: "+79231509081" <+79231509081>\r\n'
        "Async: true\r\n"
        "\r\n"
    )
    ami_cmd(s, cmd)
    time.sleep(1)
    try:
        print("[callback] resp:", s.recv(8192).decode("utf-8", "replace")[:400], flush=True)
    except socket.timeout:
        print("[callback] no resp", flush=True)
    s.close()


if __name__ == "__main__":
    main()
