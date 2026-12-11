"""Tests for the clean-room signature verdict adapter (#96, P1-SIG-01).

Unittest style follows tests/benchmarks/test_harness.py (module loaded
by file path, fixtures generated in temp dirs, synthetic certs only).
PAdES tests skip unless pyhanko is importable (pinned v0.38.2 per the
licence register); the openssl CMS path runs wherever openssl exists.
"""
import base64
import hashlib
import importlib.util
import io
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ADAPTER = ROOT / "scripts" / "signature" / "verdict_adapter.py"


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


adapter = load_module("verdict_adapter", ADAPTER)


def pyhanko_available():
    try:
        import pyhanko  # noqa: F401
        return True
    except Exception:
        return False


HAVE_PYHANKO = pyhanko_available()
HAVE_OPENSSL = shutil.which("openssl") is not None


def run(cmd, cwd):
    proc = subprocess.run([str(c) for c in cmd], cwd=cwd,
                          capture_output=True, text=True, timeout=300)
    assert proc.returncode == 0, f"{cmd}: {proc.stderr}"
    return proc


def minimal_pdf():
    objects = [
        b"<< /Type/Catalog/Pages 2 0 R >>",
        b"<< /Type/Pages/Kids[3 0 R]/Count 1 >>",
        b"<< /Type/Page/Parent 2 0 R/MediaBox[0 0 612 792]/Contents 4 0 R"
        b"/Resources<< /Font<< /F1 5 0 R>> >> >>",
        b"<< /Length 44 >>\nstream\nBT /F1 12 Tf 72 720 Td (Hello) Tj ET\nendstream",
        b"<< /Type/Font/Subtype/Type1/BaseFont/Helvetica >>",
    ]
    out = io.BytesIO()
    out.write(b"%PDF-1.4\n")
    offsets = []
    for i, obj in enumerate(objects, 1):
        offsets.append(out.tell())
        out.write(b"%d 0 obj\n%s\nendobj\n" % (i, obj))
    xref = out.tell()
    out.write(b"xref\n0 %d\n" % (len(objects) + 1))
    out.write(b"0000000000 65535 f \n")
    for off in offsets:
        out.write(b"%010d 00000 n \n" % off)
    out.write(b"trailer<< /Size %d/Root 1 0 R>>\nstartxref\n%d\n%%%%EOF"
              % (len(objects) + 1, xref))
    return out.getvalue()


def cert_sha256(pem_bytes):
    body = b"".join(pem_bytes.splitlines()[1:-1])
    return hashlib.sha256(base64.b64decode(body)).hexdigest()


def cert_field(pem_path, *args, cwd):
    out = run(["openssl", "x509", "-in", pem_path, "-noout", *args], cwd)
    return out.stdout.strip()


class Fixture:
    """Synthetic CA + signer (+ expired signer when openssl supports it)."""

    def __init__(self, td):
        self.dir = Path(td)
        run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-keyout", "ca.key",
             "-out", "ca.crt", "-days", "3650", "-nodes",
             "-subj", "/CN=Test CA/O=example.test",
             "-addext", "basicConstraints=critical,CA:TRUE",
             "-addext", "keyUsage=critical,keyCertSign,cRLSign"], self.dir)
        self.make_signer("signer", extra=[])
        (self.dir / "doc.txt").write_text("hello signed world\n")
        run(["openssl", "cms", "-sign", "-binary", "-in", "doc.txt",
             "-signer", "signer.crt", "-inkey", "signer.key",
             "-certfile", "ca.crt", "-outform", "DER", "-out", "attached.p7m",
             "-md", "sha256", "-nodetach"], self.dir)
        run(["openssl", "cms", "-sign", "-binary", "-in", "doc.txt",
             "-signer", "signer.crt", "-inkey", "signer.key",
             "-certfile", "ca.crt", "-outform", "DER", "-out", "detached.p7s",
             "-md", "sha256"], self.dir)
        self.signer_serial = cert_field("signer.crt", "-serial", cwd=self.dir).split("=", 1)[1]
        self.expired_p7m = None
        self.expired_reason = "not attempted"
        try:
            self.make_signer("expired", extra=[
                "-not_before", "20200101000000Z", "-not_after", "20210101000000Z"])
            end = cert_field("expired.crt", "-enddate", cwd=self.dir).split("=", 1)[1]
            end_dt = datetime.strptime(
                " ".join(end.split()).removesuffix("GMT").strip(),
                "%b %d %H:%M:%S %Y").replace(tzinfo=timezone.utc)
            if end_dt >= datetime.now(timezone.utc):
                self.expired_reason = f"expired fixture enddate {end} not in the past"
            else:
                run(["openssl", "cms", "-sign", "-binary", "-in", "doc.txt",
                     "-signer", "expired.crt", "-inkey", "expired.key",
                     "-certfile", "ca.crt", "-outform", "DER",
                     "-out", "expired.p7m", "-md", "sha256", "-nodetach"], self.dir)
                self.expired_p7m = self.dir / "expired.p7m"
        except Exception as exc:  # openssl without -not_before/-not_after
            self.expired_reason = f"expired fixture generation failed: {exc}"

    def make_signer(self, name, extra):
        run(["openssl", "req", "-newkey", "rsa:2048", "-keyout", f"{name}.key",
             "-out", f"{name}.csr", "-nodes",
             "-subj", f"/CN=Test {name.title()}/O=example.test"], self.dir)
        (self.dir / f"{name}.ext").write_text(
            "basicConstraints=critical,CA:FALSE\n"
            "keyUsage=critical,digitalSignature,nonRepudiation\n"
            "extendedKeyUsage=emailProtection\n")
        cmd = ["openssl", "x509", "-req", "-in", f"{name}.csr", "-CA", "ca.crt",
               "-CAkey", "ca.key", "-CAcreateserial", "-out", f"{name}.crt",
               "-extfile", f"{name}.ext"]
        if extra:
            cmd += extra
        else:
            cmd += ["-days", "365"]
        run(cmd, self.dir)


def sign_pdf(fix: Fixture):
    """Return (signed_bytes, tampered_bytes) using pyHanko, or raise."""
    import logging
    logging.disable(logging.CRITICAL)
    from pyhanko.keys import load_certs_from_pemder_data, load_private_key_from_pemder_data
    from pyhanko.pdf_utils.incremental_writer import IncrementalPdfFileWriter
    from pyhanko.sign.signers import PdfSignatureMetadata, SimpleSigner
    from pyhanko.sign.signers.functions import sign_pdf as pyhanko_sign_pdf
    from pyhanko_certvalidator.registry import SimpleCertificateStore

    signer_cert = next(load_certs_from_pemder_data((fix.dir / "signer.crt").read_bytes()))
    ca_cert = next(load_certs_from_pemder_data((fix.dir / "ca.crt").read_bytes()))
    key = load_private_key_from_pemder_data((fix.dir / "signer.key").read_bytes(), None)
    registry = SimpleCertificateStore()
    registry.register_multiple([signer_cert, ca_cert])
    signer = SimpleSigner(signing_cert=signer_cert, signing_key=key,
                          cert_registry=registry)
    writer = IncrementalPdfFileWriter(io.BytesIO(minimal_pdf()))
    out = io.BytesIO()
    pyhanko_sign_pdf(writer, PdfSignatureMetadata(field_name="Sig1"), signer, output=out)
    data = bytearray(out.getvalue())
    tampered = bytearray(data)
    tampered[200] ^= 0x01
    return bytes(data), bytes(tampered)


@unittest.skipUnless(HAVE_OPENSSL, "openssl not on PATH")
class CmsVerdictTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._td = tempfile.TemporaryDirectory()
        cls.fix = Fixture(cls._td.name)
        cls.ca = cls.fix.dir / "ca.crt"
        cls.attached = cls.fix.dir / "attached.p7m"
        cls.detached = cls.fix.dir / "detached.p7s"
        cls.doc = (cls.fix.dir / "doc.txt").read_bytes()

    @classmethod
    def tearDownClass(cls):
        cls._td.cleanup()

    def test_valid_with_trust_anchor(self):
        v = adapter.verdict(self.attached, trust_anchors=[self.ca])
        self.assertEqual(v.outcome, "valid", v.as_dict())
        self.assertEqual(v.wf04_state, "accepted")
        self.assertEqual(v.backend, "openssl-cms")
        expected = cert_sha256((self.fix.dir / "signer.crt").read_bytes())
        self.assertEqual(v.signer_cert_sha256, expected)
        self.assertEqual(v.signer_cert_serial.upper().lstrip("0"),
                         self.fix.signer_serial.upper().lstrip("0"))
        self.assertIsNotNone(v.signing_time)

    def test_valid_detached_with_supplied_content(self):
        v = adapter.verdict(self.detached, trust_anchors=[self.ca],
                            detached_content=self.doc)
        self.assertEqual(v.outcome, "valid", v.as_dict())

    def test_detached_mismatch_is_invalid(self):
        v = adapter.verdict(self.detached, trust_anchors=[self.ca],
                            detached_content=b"evil content\n")
        self.assertEqual(v.outcome, "invalid", v.as_dict())
        self.assertEqual(v.wf04_state, "quarantined")
        self.assertEqual(v.reason_codes, ["signature_invalid"])

    def test_detached_without_content_is_unverifiable_offline(self):
        v = adapter.verdict(self.detached, trust_anchors=[self.ca])
        self.assertEqual(v.outcome, "unverifiable-offline", v.as_dict())

    def test_no_trust_anchor_is_unverifiable_offline_never_valid(self):
        v = adapter.verdict(self.attached)
        self.assertEqual(v.outcome, "unverifiable-offline", v.as_dict())
        self.assertEqual(v.wf04_state, "quarantined")
        self.assertEqual(v.reason_codes, ["signature_unverifiable_offline"])

    def test_revoked_serial_input(self):
        v = adapter.verdict(self.attached, trust_anchors=[self.ca],
                            revoked_serials=[self.fix.signer_serial])
        self.assertEqual(v.outcome, "revoked", v.as_dict())
        self.assertEqual(v.reason_codes, ["signature_revoked"])

    def test_revocation_unreachable_is_check_unavailable(self):
        v = adapter.verdict(self.attached, trust_anchors=[self.ca],
                            revocation_unreachable=True)
        self.assertEqual(v.outcome, "check-unavailable", v.as_dict())
        self.assertEqual(v.reason_codes, ["signature_check_unavailable"])
        v2 = adapter.verdict(self.attached, trust_anchors=[self.ca],
                             revocation_status="unreachable")
        self.assertEqual(v2.outcome, "check-unavailable", v2.as_dict())

    def test_revoked_takes_precedence_over_unreachable(self):
        v = adapter.verdict(self.attached, trust_anchors=[self.ca],
                            revoked_serials=[self.fix.signer_serial],
                            revocation_unreachable=True)
        self.assertEqual(v.outcome, "revoked", v.as_dict())

    def test_expired_cert_fixture(self):
        if self.fix.expired_p7m is None:
            self.skipTest(f"expired fixture NOT RUN: {self.fix.expired_reason}")
        v = adapter.verdict(self.fix.expired_p7m, trust_anchors=[self.ca])
        self.assertEqual(v.outcome, "expired", v.as_dict())
        self.assertEqual(v.reason_codes, ["signature_expired"])

    def test_expired_via_signing_time_input(self):
        # Direct verdict-input coverage of the expired mapping: the valid
        # fixture's cert evaluated long after its notAfter.
        end = cert_field("signer.crt", "-enddate", cwd=self.fix.dir).split("=", 1)[1]
        end_dt = datetime.strptime(
            " ".join(end.split()).removesuffix("GMT").strip(),
            "%b %d %H:%M:%S %Y").replace(tzinfo=timezone.utc)
        v = adapter.verdict(self.attached, trust_anchors=[self.ca],
                            signing_time=end_dt + timedelta(days=365))
        self.assertEqual(v.outcome, "expired", v.as_dict())

    def test_tampered_attached_is_invalid(self):
        data = bytearray(self.attached.read_bytes())
        data[len(data) // 2] ^= 0xFF
        v = adapter.verdict(bytes(data), trust_anchors=[self.ca])
        self.assertEqual(v.outcome, "invalid", v.as_dict())

    def test_bytes_input_matches_path_input(self):
        by_path = adapter.verdict(self.attached, trust_anchors=[self.ca])
        by_bytes = adapter.verdict(self.attached.read_bytes(),
                                   trust_anchors=self.ca.read_bytes())
        self.assertEqual(by_path.outcome, by_bytes.outcome)
        self.assertEqual(by_bytes.outcome, "valid", by_bytes.as_dict())


class UnsignedTests(unittest.TestCase):
    def test_plain_text_is_unsigned(self):
        v = adapter.verdict(b"plain text, no signature\n")
        self.assertEqual(v.outcome, "unsigned", v.as_dict())
        self.assertEqual(v.wf04_state, "accepted")
        self.assertEqual(v.backend, "sniff")

    def test_unsigned_pdf_is_unsigned(self):
        v = adapter.verdict(minimal_pdf())
        self.assertEqual(v.outcome, "unsigned", v.as_dict())


@unittest.skipUnless(HAVE_OPENSSL, "openssl not on PATH")
@unittest.skipUnless(HAVE_PYHANKO, "pyhanko not installed (PAdES NOT RUN)")
class PadesVerdictTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._td = tempfile.TemporaryDirectory()
        cls.fix = Fixture(cls._td.name)
        cls.ca = cls.fix.dir / "ca.crt"
        try:
            cls.signed, cls.tampered = sign_pdf(cls.fix)
        except Exception as exc:
            raise unittest.SkipTest(f"PAdES fixture NOT RUN: pyHanko signing failed: {exc!r}")
        cls.serial = cls.fix.signer_serial

    @classmethod
    def tearDownClass(cls):
        cls._td.cleanup()

    def test_valid_with_trust_anchor(self):
        v = adapter.verdict(self.signed, trust_anchors=[self.ca])
        self.assertEqual(v.outcome, "valid", v.as_dict())
        self.assertEqual(v.backend, "pyhanko-pades")
        expected = cert_sha256((self.fix.dir / "signer.crt").read_bytes())
        self.assertEqual(v.signer_cert_sha256, expected)

    def test_no_trust_anchor_is_unverifiable_offline_never_valid(self):
        v = adapter.verdict(self.signed)
        self.assertEqual(v.outcome, "unverifiable-offline", v.as_dict())

    def test_tampered_pades_is_invalid(self):
        v = adapter.verdict(self.tampered, trust_anchors=[self.ca])
        self.assertEqual(v.outcome, "invalid", v.as_dict())
        self.assertEqual(v.reason_codes, ["signature_invalid"])

    def test_revoked_serial_input(self):
        v = adapter.verdict(self.signed, trust_anchors=[self.ca],
                            revoked_serials=[self.serial])
        self.assertEqual(v.outcome, "revoked", v.as_dict())

    def test_revocation_unreachable_is_check_unavailable(self):
        v = adapter.verdict(self.signed, trust_anchors=[self.ca],
                            revocation_unreachable=True)
        self.assertEqual(v.outcome, "check-unavailable", v.as_dict())


@unittest.skipUnless(HAVE_OPENSSL, "openssl not on PATH")
class CliTests(unittest.TestCase):
    def test_cli_demo_on_cms_fixture(self):
        with tempfile.TemporaryDirectory() as td:
            fix = Fixture(td)
            proc = subprocess.run(
                [sys.executable, str(ADAPTER), str(fix.dir / "attached.p7m"),
                 "--trust-anchor", str(fix.dir / "ca.crt")],
                capture_output=True, text=True, timeout=300)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertEqual(json.loads(proc.stdout)["outcome"], "valid")


if __name__ == "__main__":
    unittest.main()
