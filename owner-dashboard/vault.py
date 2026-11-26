"""Encrypts the keys the dashboard stores (provider keys, the keys organizations connect). Python standard library only.
Each value is encrypted with a keystream from HMAC-SHA256 in counter mode, a fresh random nonce, and an HMAC-SHA256 tag over nonce and ciphertext. A changed or foreign value is refused, never decrypted wrongly.
The master key lives in HERMIT_VAULT_KEY or in vault.key beside the database (mode 600). Keep the database and that file apart in your backups: one without the other reveals nothing."""
import base64, hashlib, hmac, os
import config

PREFIX = "enc1:"
_master = config.VAULT.encode()
_ke = hmac.new(_master, b"hermit-vault-encrypt", hashlib.sha256).digest()
_km = hmac.new(_master, b"hermit-vault-mac", hashlib.sha256).digest()

def _stream(nonce, n):
    out, i = b"", 0
    while len(out) < n:
        out += hmac.new(_ke, nonce + i.to_bytes(4, "big"), hashlib.sha256).digest(); i += 1
    return out[:n]

def is_encrypted(v): return isinstance(v, str) and v.startswith(PREFIX)

def seal(plain):
    if is_encrypted(plain): return plain
    data = plain.encode(); nonce = os.urandom(16)
    ct = bytes(a ^ b for a, b in zip(data, _stream(nonce, len(data))))
    return PREFIX + base64.urlsafe_b64encode(nonce + ct + hmac.new(_km, nonce + ct, hashlib.sha256).digest()).decode()

def unseal(value):
    """A value saved before encryption existed (no prefix) comes back as it is; migrate() rewrites it."""
    if not is_encrypted(value): return value
    raw = base64.urlsafe_b64decode(value[len(PREFIX):]); nonce, ct, tag = raw[:16], raw[16:-32], raw[-32:]
    if not hmac.compare_digest(tag, hmac.new(_km, nonce + ct, hashlib.sha256).digest()): raise ValueError("A stored key could not be read: wrong vault key or changed data")
    return bytes(a ^ b for a, b in zip(ct, _stream(nonce, len(ct)))).decode()
