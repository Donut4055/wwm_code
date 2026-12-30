import argparse
import hashlib
import os
from pathlib import Path

import win32crypt
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from core.app_update import EXE, PUBLIC_KEY, VERSION, signed_message


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("init", "sign"))
    parser.add_argument("--exe", type=Path, default=Path("dist") / EXE)
    args = parser.parse_args()
    secret = Path(os.environ["LOCALAPPDATA"]) / "WWM-Release-Signing" / "key.dpapi"
    if args.action == "init":
        if PUBLIC_KEY.exists():
            raise SystemExit("Public key already exists; refusing to rotate it.")
        secret.parent.mkdir(exist_ok=True)
        if not secret.exists():
            key = Ed25519PrivateKey.generate()
            protected = win32crypt.CryptProtectData(key.private_bytes_raw(), "WWM release key", None, None, None, 1)
            with secret.open("xb") as stream:
                stream.write(protected)
    raw = win32crypt.CryptUnprotectData(secret.read_bytes(), None, None, None, 1)[1]
    key = Ed25519PrivateKey.from_private_bytes(raw)
    if args.action == "init":
        with PUBLIC_KEY.open("xb") as stream:
            stream.write(key.public_key().public_bytes_raw())
        return
    if key.public_key().public_bytes_raw() != PUBLIC_KEY.read_bytes():
        raise SystemExit("Signing key does not match embedded public key.")
    digest = hashlib.sha256()
    with args.exe.open("rb") as stream:
        while block := stream.read(1024 * 1024):
            digest.update(block)
    args.exe.with_suffix(".exe.sig").write_bytes(key.sign(signed_message(VERSION, digest.hexdigest())))


if __name__ == "__main__":
    main()
