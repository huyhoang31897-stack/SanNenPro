"""Gửi tin nhắn và file kết quả qua Telegram bot.

    python tools/gui_telegram.py --env C:\\duong\\dan\\.env --tin "Nội dung" file1.pdf file2.xlsx

File .env cần 2 dòng TELEGRAM_BOT_TOKEN=... và TELEGRAM_HOME_CHANNEL=... (id cuộc trò chuyện nhận).
Không ghi token vào repo. Giới hạn của Telegram bot: mỗi file tối đa 50 MB.
"""
import argparse
import json
import mimetypes
import os
import re
import urllib.request
import uuid


def env_value(text, key):
    m = re.search(rf'^\s*{key}\s*=\s*["\']?([^"\'\r\n]+)', text, re.M)
    if not m:
        raise SystemExit(f"Thiếu {key} trong file .env")
    return m.group(1).strip()


def call(tok, method, fields, path=None):
    bd = uuid.uuid4().hex
    parts = [f"--{bd}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n{v}\r\n".encode("utf-8") for k, v in fields.items()]
    if path:
        name = os.path.basename(path)
        ct = mimetypes.guess_type(name)[0] or "application/octet-stream"
        parts.append(f"--{bd}\r\nContent-Disposition: form-data; name=\"document\"; filename=\"{name}\"\r\nContent-Type: {ct}\r\n\r\n".encode("utf-8")
                     + open(path, "rb").read() + b"\r\n")
    parts.append(f"--{bd}--\r\n".encode())
    req = urllib.request.Request(f"https://api.telegram.org/bot{tok}/{method}", data=b"".join(parts),
                                 headers={"Content-Type": f"multipart/form-data; boundary={bd}"})
    r = json.load(urllib.request.urlopen(req, timeout=600))
    print(method, os.path.basename(path) if path else "", "ok" if r.get("ok") else r.get("description"))


def main():
    ap = argparse.ArgumentParser(description="Gửi kết quả qua Telegram")
    ap.add_argument("--env", required=True, help="file .env chứa TELEGRAM_BOT_TOKEN và TELEGRAM_HOME_CHANNEL")
    ap.add_argument("--tin", help="tin nhắn gửi trước các file")
    ap.add_argument("files", nargs="*")
    a = ap.parse_args()
    txt = open(a.env, encoding="utf-8").read()
    tok, chat = env_value(txt, "TELEGRAM_BOT_TOKEN"), env_value(txt, "TELEGRAM_HOME_CHANNEL")
    if a.tin:
        call(tok, "sendMessage", {"chat_id": chat, "text": a.tin})
    for f in a.files:
        call(tok, "sendDocument", {"chat_id": chat}, f)


if __name__ == "__main__":
    main()
