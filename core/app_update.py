import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import quote
from urllib.request import Request, urlopen

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey


VERSION = "1.2"
REPO = "Donut4055/wwm_code"
EXE = "WWM_Code_Redeemer.exe"
LATEST = f"https://api.github.com/repos/{REPO}/releases/latest"
LIMIT = 256 * 1024 * 1024
PUBLIC_KEY = Path(__file__).resolve().parents[1] / "assets" / "release-key.bin"


def version_number(value):
    match = re.fullmatch(r"v?(\d{1,5}\.\d{1,5}(?:\.\d{1,5})?)", value.strip())
    if not match:
        raise ValueError("Tên release không phải phiên bản số.")
    parts = tuple(map(int, match[1].split(".")))
    return parts + (0,) * (3 - len(parts))


def signed_message(version, digest):
    return f"{REPO}\n{EXE}\n{version}\n{digest}\n".encode("ascii")


@dataclass(frozen=True)
class Release:
    version: str
    url: str
    size: int
    digest: str


def parse_release(data):
    if data["draft"] or data["prerelease"]:
        return None
    version = data["name"].strip()
    if version_number(version) <= version_number(VERSION):
        return None
    assets = {a["name"]: a for a in data["assets"]}
    asset = assets.get(EXE, {})
    digest = re.fullmatch(r"sha256:([a-f0-9]{64})", asset.get("digest") or "")
    if not digest or not 0 < asset["size"] <= LIMIT or EXE + ".sig" not in assets:
        raise ValueError("Release thiếu EXE, checksum hoặc chữ ký hợp lệ.")
    tag = quote(data["tag_name"], safe="")
    return Release(version, f"https://github.com/{REPO}/releases/download/{tag}/{EXE}",
                   asset["size"], digest[1])


def request(url):
    return urlopen(Request(url, headers={"User-Agent": f"WWM-Code-Redeemer/{VERSION}"}), timeout=20)


def latest_release():
    with request(LATEST) as response:
        return parse_release(json.loads(response.read(1024 * 1024)))


def stage_release(release, directory):
    with request(release.url + ".sig") as response:
        signature = response.read(65)
    key = Ed25519PublicKey.from_public_bytes(PUBLIC_KEY.read_bytes())
    key.verify(signature, signed_message(release.version, release.digest))
    digest = hashlib.sha256()
    size = 0
    with tempfile.NamedTemporaryFile(dir=directory, prefix=".wwm-", suffix=".tmp", delete=False) as output:
        path = Path(output.name)
    try:
        with request(release.url) as response, path.open("wb") as output:
            while chunk := response.read(1024 * 1024):
                size += len(chunk)
                if size > release.size:
                    raise ValueError("Tệp tải về vượt kích thước phát hành.")
                digest.update(chunk)
                output.write(chunk)
        if size != release.size or digest.hexdigest() != release.digest:
            raise ValueError("Tệp tải về không khớp bản đã ký.")
        return path
    except BaseException:
        path.unlink(missing_ok=True)
        raise


def launch_installer(path, release):
    target = Path(sys.executable).resolve()
    if not getattr(sys, "frozen", False) or path.parent != target.parent:
        raise RuntimeError("Chỉ cài đặt trên bản EXE đã đóng gói.")
    environment = dict(os.environ, WWM_TARGET=str(target), WWM_STAGE=str(path),
                       WWM_HASH=release.digest, PYINSTALLER_RESET_ENVIRONMENT="1")
    script = (Path(__file__).resolve().parents[1] / "assets" / "install-update.ps1").read_text(encoding="utf-8")
    powershell = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    subprocess.Popen([str(powershell), "-NoProfile", "-NonInteractive", "-Command", script],
                     env=environment, cwd=target.parent, creationflags=subprocess.CREATE_NO_WINDOW)
