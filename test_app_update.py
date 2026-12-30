import hashlib
import io
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from core import app_update as update


class ReleaseTests(unittest.TestCase):
    def setUp(self):
        self.blob = b"fixture"
        self.hash = hashlib.sha256(self.blob).hexdigest()
        self.data = dict(name="1.10", tag_name="c", draft=False, prerelease=False, assets=[
            dict(name=update.EXE, digest="sha256:" + self.hash, size=len(self.blob)),
            dict(name=update.EXE + ".sig")])

    def test_numeric_title_not_tag(self):
        self.assertIn("/c/", update.parse_release(self.data).url)
        for value in ["1.1", "v1.2.0"]:
            self.assertIsNone(update.parse_release(dict(self.data, name=value, tag_name="b", assets=[])))
        self.assertIsNone(update.parse_release(dict(self.data, prerelease=True)))
        self.assertIsNone(update.parse_release(dict(self.data, draft=True)))

    def test_unsigned_release(self):
        self.data["assets"].pop()
        with self.assertRaises(ValueError):
            update.parse_release(self.data)

    def test_staging_and_refusals(self):
        release = update.parse_release(self.data)
        key = Ed25519PrivateKey.generate()
        sig = key.sign(update.signed_message(release.version, self.hash))
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            public = folder / "public"
            public.write_bytes(key.public_key().public_bytes_raw())
            for signature, blob, error in [(sig, self.blob, None), (bytes(64), self.blob, InvalidSignature),
                                           (sig, b"corrupt", ValueError), (sig, b"x", ValueError),
                                           (sig, self.blob * 2, ValueError)]:
                with self.subTest(error=error), patch.object(update, "PUBLIC_KEY", public), patch.object(
                    update, "request", side_effect=lambda url: io.BytesIO(signature if url.endswith(".sig") else blob)
                ):
                    if error:
                        with self.assertRaises(error):
                            update.stage_release(release, folder)
                    else:
                        path = update.stage_release(release, folder)
                        self.assertEqual(path.read_bytes(), blob)
                        path.unlink()
                    self.assertEqual(list(folder.iterdir()), [public])

    @unittest.skipUnless(os.name == "nt", "Windows")
    def test_windows_replace_and_restore(self):
        script = (update.PUBLIC_KEY.parent / "install-update.ps1").read_text()
        for fail in (False, True):
            with self.subTest(fail=fail), tempfile.TemporaryDirectory() as tmp:
                target, staged = Path(tmp) / "original.exe", Path(tmp) / "stage.tmp"
                target.write_bytes(b"old")
                staged.write_bytes(self.blob)
                body = "throw 'launch failed'" if fail else "return"
                harness = f"function Start-Process {{ {body} }}\n" + script.replace(
                    "[void][Windows.Forms.MessageBox]::Show($message, 'WWM update failed')", "Write-Output $message")
                subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", harness], check=True,
                               timeout=60, env=dict(os.environ, WWM_TARGET=str(target), WWM_STAGE=str(staged),
                                                    WWM_HASH=self.hash))
                self.assertEqual(target.read_bytes(), b"old" if fail else self.blob)
                self.assertEqual(list(Path(tmp).iterdir()), [target])
