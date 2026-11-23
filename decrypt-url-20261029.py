# -*- coding: utf-8 -*-
"""
解密 Grafana secureSettings 中的钉钉 webhook URL（默认 secret_key 模式）。
Grafana legacy 加密格式（aes-cfb）：
  存储值 = base64url( payload )
  payload = "#" + base64url(dataKeyId) + "#*" + base64("aes-cfb") + "*" + <iv(16)+ct 的 base64url>
  （外层先 base64url 一次后整体再 base64 一次——按实际字节探测）
data_keys.encrypted_data = b"*" + b64("aes-cfb") + b"*" + <用 secret_key 加密的 iv+ct>（16字节IV + 密文）
secret_key = 默认 'CHANGE_ME_TO_A_RANDOM_SECRET'，AES-256 key = secret 补齐 32 字节。
若格式对不上，脚本会打印中间字节供分析。
"""
import base64
import sqlite3
import re
import json

from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

SECRET = b"CHANGE_ME_TO_A_RANDOM_SECRET"
KEY = (SECRET + b"x" * 32)[:32]

DB = r"D:\AutoTestTools\Projects\监控\grafana-copy.db"


def unpad(b):
    return b  # CFB 无 padding


def try_decrypt(key, blob):
    """blob = iv(16) + ciphertext, AES-256-CFB"""
    if len(blob) < 32:
        return None
    iv, ct = blob[:16], blob[16:]
    c = Cipher(algorithms.AES(key), modes.CFB(iv))
    d = c.decryptor()
    return d.update(ct) + d.finalize()


def b64pad(s):
    if isinstance(s, str):
        s = s.encode()
    return s + b"=" * (-len(s) % 4)


def b64d(s):
    return base64.b64decode(b64pad(s))


def b64url_d(s):
    if isinstance(s, str):
        s = s.encode()
    return base64.urlsafe_b64decode(b64pad(s))


con = sqlite3.connect(DB)
cur = con.cursor()

# 1) 解 data_keys
deks = {}
for name, provider, blob in cur.execute("SELECT name, provider, encrypted_data FROM data_keys"):
    m = re.match(rb"\*(?P<alg>[A-Za-z0-9+/=]+)\*(?P<ct>.+)", blob, re.S)
    if not m:
        continue
    alg = b64d(m.group("alg")).decode("utf-8", "replace")
    dec = try_decrypt(KEY, m.group("ct"))
    if dec is not None and len(dec) >= 16:
        # data_key 解密后：前 16 字节 = iv，其后 = data key 明文（可能是 base64 字符串）
        deks[name] = dec
        print("data_key %s: alg=%s decrypted_len=%d raw_head=%r" % (name, alg, len(dec), dec[:8]))
    else:
        print("data_key %s: alg=%s FAIL (len=%s)" % (name, alg, len(dec) if dec else None))

# 2) 解 contact point 的 url
rows = list(cur.execute("SELECT alertmanager_configuration FROM alert_configuration LIMIT 1"))
cfg = json.loads(rows[0][0])["alertmanager_config"]
for rcv in cfg.get("receivers", []):
    for integ in rcv.get("grafana_managed_receiver_configs", []):
        ss = integ.get("secureSettings", {})
        url_enc = ss.get("url")
        if not url_enc:
            continue
        raw = base64.b64decode(url_enc)  # 外层 base64
        print("\nreceiver=%s url 外层解码 %d 字节: %r..." % (rcv.get("name"), len(raw), raw[:40]))
        m = re.match(rb"#(?P<dek>[A-Za-z0-9_-]+)#\*(?P<alg>[A-Za-z0-9+/=]+)\*(?P<ct>.+)", raw, re.S)
        if not m:
            print("  格式不匹配，打印完整 hex 头：", raw[:60].hex())
            continue
        dek_id = b64url_d(m.group("dek"))
        alg = b64d(m.group("alg"))
        print("  dek_id=%s alg=%s ct_len=%d" % (dek_id, alg, len(m.group("ct"))))
        dek_blob = deks.get(dek_id.decode("latin1"))
        if not dek_blob:
            print("  未解出对应 data key")
            continue
        # envelope 格式：iv(16) + ct；ct 解出后 = data key 明文
        # Grafana secretKey.v1 的 data key = 32 字节；若解出 24 字节则可能为 base64 编码的 key
        inner = try_decrypt(dek_blob[:32], m.group("ct"))
        if inner:
            try:
                k = b64d(inner)
                print("  inner = base64 ->", len(k), "bytes key")
            except Exception:
                k = inner[:32]
            dec2 = try_decrypt((k + b"x" * 32)[:32], m.group("ct"))
            print("  URL(dec2) =", (dec2 or b"")[:150])
            dec = try_decrypt((inner[:32] + b"x" * 32)[:32], m.group("ct"))
            print("  URL(inner[:32]) =", (dec or b"")[:150])
        else:
            print("  inner decrypt fail")

con.close()
