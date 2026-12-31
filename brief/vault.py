"""Keeps the brief private. The repository and the website are public, so every
brief is encrypted with BRIEF_PASSWORD before it is saved. web/lib/vault.ts
decrypts it in the reader's browser, after they type the same password.

A saved file is a 12-byte nonce followed by AES-256-GCM output. The key comes
from the password through PBKDF2. data/lock.json holds the salt for that, which
isn't secret, and a known word encrypted with the key, to recognise a wrong
password."""
from __future__ import annotations

import base64
import hashlib
import json
import os
import unicodedata
from functools import cache
from pathlib import Path

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from . import config

MIN_LENGTH = 16  # anyone can download the files and try passwords at their own speed
ITERATIONS = 600_000
KNOWN = b"market-brief"


class Locked(Exception):
    """There is no usable password."""


def check() -> None:
    """Raises Locked if the password is missing, too short or not the right one."""
    _cipher()


def read(name: str):
    """The contents of data/<name>.enc, or None if there is no such file."""
    path = _path(name)
    return json.loads(_open(_cipher(), path.read_bytes())) if path.exists() else None


def write(name: str, value) -> Path:
    path = _path(name)
    data = _seal(_cipher(), json.dumps(value, ensure_ascii=False).encode())
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return path


def _path(name: str) -> Path:
    return config.DATA / f"{name}.enc"


def _seal(cipher: AESGCM, data: bytes) -> bytes:
    nonce = os.urandom(12)
    return nonce + cipher.encrypt(nonce, data, None)


def _open(cipher: AESGCM, data: bytes) -> bytes:
    return cipher.decrypt(data[:12], data[12:], None)


def _cipher() -> AESGCM:
    password = unicodedata.normalize("NFC", os.environ.get("BRIEF_PASSWORD", "").strip())
    if not password:
        raise Locked("BRIEF_PASSWORD is not set. It locks the brief, so nothing is made without it.")
    if len(password) < MIN_LENGTH:
        raise Locked(f"BRIEF_PASSWORD is too short. Use at least {MIN_LENGTH} characters, such as four random words.")
    return _unlock(password, config.DATA / "lock.json")


@cache  # working out the key is slow on purpose
def _unlock(password: str, path: Path) -> AESGCM:
    if path.exists():
        lock = json.loads(path.read_text(encoding="utf-8"))
        cipher = _derive(password, base64.b64decode(lock["salt"]), lock["iterations"])
        try:
            _open(cipher, base64.b64decode(lock["check"]))
        except InvalidTag:
            raise Locked("BRIEF_PASSWORD is not the one the saved briefs were locked with. Put the old one back, "
                         "or delete the data folder to start again with the new one.") from None
        return cipher
    salt = os.urandom(16)
    cipher = _derive(password, salt, ITERATIONS)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({
        "salt": base64.b64encode(salt).decode(),
        "iterations": ITERATIONS,
        "check": base64.b64encode(_seal(cipher, KNOWN)).decode(),
    }, indent=2) + "\n", encoding="utf-8")
    return cipher


def _derive(password: str, salt: bytes, iterations: int) -> AESGCM:
    return AESGCM(hashlib.pbkdf2_hmac("sha256", password.encode(), salt, iterations))
