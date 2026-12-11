#!/usr/bin/env python3
"""Clean-room signature verdict adapter (prototype, advisory only).

Maps a document's signature evidence onto the WF-08 seven-outcome
vocabulary (docs/document-intelligence/email-pec-signature-ingestion.md
section 3). This is an extension point, not production enforcement:
it never accepts a signature as valid without a chain that validates
to a caller-supplied trust anchor.

Backends:
- PAdES-signed PDF: pyHanko (MIT, pinned v0.38.2) validation.
- CMS SignedData (.p7m/.p7s, DER or PEM): openssl CLI via subprocess.
- No signature present/claimed: unsigned.

Revocation is an input port in this prototype (`revoked_serials`,
`revocation_unreachable` / `revocation_status="unreachable"`). Real
OCSP/CRL fetching is the DSS service ticket (#97), NOT RUN here.
"""
import argparse
import base64
import hashlib
import json
import re
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

OUTCOMES = (
    "valid", "invalid", "expired", "revoked",
    "check-unavailable", "unverifiable-offline", "unsigned",
)

# WF-08 section 3: accepted vs quarantined + signature_* reason code.
_STATE = {
    "valid": ("accepted", []),
    "unsigned": ("accepted", []),
    "invalid": ("quarantined", ["signature_invalid"]),
    "expired": ("quarantined", ["signature_expired"]),
    "revoked": ("quarantined", ["signature_revoked"]),
    "check-unavailable": ("quarantined", ["signature_check_unavailable"]),
    "unverifiable-offline": ("quarantined", ["signature_unverifiable_offline"]),
}

_SIGNED_DATA_OID = bytes.fromhex("06092a864886f70d010702")


@dataclass
class Verdict:
    outcome: str
    wf04_state: str
    reason_codes: list = field(default_factory=list)
    signer_cert_sha256: str | None = None
    signer_cert_serial: str | None = None
    signing_time: str | None = None
    backend: str = ""
    detail: str = ""

    def as_dict(self):
        return {
            "outcome": self.outcome,
            "wf04_state": self.wf04_state,
            "reason_codes": list(self.reason_codes),
            "signer_cert_sha256": self.signer_cert_sha256,
            "signer_cert_serial": self.signer_cert_serial,
            "signing_time": self.signing_time,
            "backend": self.backend,
            "detail": self.detail,
        }


def _make(outcome, backend, detail="", **kw):
    state, codes = _STATE[outcome]
    return Verdict(outcome=outcome, wf04_state=state, reason_codes=list(codes),
                   backend=backend, detail=detail, **kw)


def _aware(dt):
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def _parse_signing_time(value):
    if value is None:
        return None
    if isinstance(value, datetime):
        return _aware(value)
    text = str(value).strip().replace("Z", "+00:00")
    return _aware(datetime.fromisoformat(text))


def _serial_int(value):
    if isinstance(value, int):
        return value
    text = str(value).strip().replace(":", "").replace(" ", "")
    if text.lower().startswith("0x"):
        text = text[2:]
    return int(text, 16)


def _normalize_serials(revoked_serials):
    out = set()
    for s in revoked_serials or ():
        try:
            out.add(_serial_int(s))
        except (TypeError, ValueError):
            continue
    return out


def _is_expired(not_before, not_after, moment):
    """True when moment falls outside the certificate validity window."""
    if not_before is not None and moment < _aware(not_before):
        return True
    if not_after is not None and moment > _aware(not_after):
        return True
    return False


def _parse_openssl_date(text):
    norm = " ".join(str(text).strip().split()).removesuffix("GMT").strip()
    return datetime.strptime(norm, "%b %d %H:%M:%S %Y").replace(tzinfo=timezone.utc)


def _anchor_items(trust_anchors):
    """Normalize anchors (paths / PEM / DER bytes / cert objects) to requests."""
    if trust_anchors is None:
        return []
    if isinstance(trust_anchors, (str, Path, bytes, bytearray)) or hasattr(trust_anchors, "dump"):
        return [trust_anchors]
    return list(trust_anchors)


def _anchor_der(item):
    if hasattr(item, "dump"):  # asn1crypto Certificate
        return item.dump()
    if isinstance(item, Path):
        item = item.read_bytes()
    elif isinstance(item, str):
        p = Path(item)
        item = p.read_bytes() if p.exists() else item.encode()
    if isinstance(item, (bytes, bytearray)):
        data = bytes(item)
        if b"-----BEGIN CERTIFICATE-----" in data:
            parts = data.split(b"-----")
            body = re.sub(rb"[^A-Za-z0-9+/=]", b"", parts[2]) if len(parts) > 2 else b""
            return base64.b64decode(body)
        return data
    raise TypeError(f"unsupported trust anchor type: {type(item)!r}")


def _anchors_pem_bytes(trust_anchors):
    out = []
    for item in _anchor_items(trust_anchors):
        der = _anchor_der(item)
        b64 = "\n".join(base64.encodebytes(der).decode().splitlines())
        out.append(f"-----BEGIN CERTIFICATE-----\n{b64}\n-----END CERTIFICATE-----\n")
    return "".join(out).encode()


def _load_input(file_bytes_or_path):
    if isinstance(file_bytes_or_path, (bytes, bytearray)):
        return bytes(file_bytes_or_path)
    return Path(file_bytes_or_path).read_bytes()


def _parse_openssl_datetime(text):
    norm = " ".join(str(text).strip().split()).removesuffix("GMT").strip()
    return datetime.strptime(norm, "%b %d %H:%M:%S %Y").replace(tzinfo=timezone.utc)


def _run(cmd):
    return subprocess.run(cmd, capture_output=True, text=True, timeout=120)


class _Cert:
    def __init__(self, pem_path, tmp):
        self.path = pem_path
        self.serial = None
        self.sha256 = None
        self.not_before = None
        self.not_after = None
        r = _run(["openssl", "x509", "-inform", "PEM", "-in", str(pem_path),
                  "-noout", "-serial", "-fingerprint", "-sha256", "-dates"])
        if r.returncode == 0:
            for line in r.stdout.splitlines():
                if line.startswith("serial="):
                    try:
                        self.serial = int(line[7:].strip(), 16)
                    except ValueError:
                        pass
                elif line.lower().startswith("sha256 fingerprint="):
                    self.sha256 = line.split("=", 1)[1].replace(":", "").strip().lower()
                elif line.startswith("notBefore="):
                    self.not_before = _parse_openssl_datetime(line[10:])
                elif line.startswith("notAfter="):
                    self.not_after = _parse_openssl_datetime(line[9:])


def _split_pem_certs(pem_text, tmp, prefix):
    paths = []
    blocks = re.findall(r"-----BEGIN CERTIFICATE-----.*?-----END CERTIFICATE-----",
                        pem_text, re.S)
    for i, block in enumerate(blocks):
        p = tmp / f"{prefix}{i}.pem"
        p.write_text(block + "\n")
        paths.append(p)
    return paths


def _cms_verdict(data, *, anchors, revoked, unreachable, supply, detached_content):
    backend = "openssl-cms"
    with tempfile.TemporaryDirectory(prefix="sigverdict-") as td:
        tmp = Path(td)
        sig = tmp / "sig.der"
        sig.write_bytes(data)
        inform = "PEM" if data.lstrip().startswith(b"-----") else "DER"

        # What is inside? (signer serial, signingTime, attached vs detached)
        pr = _run(["openssl", "cms", "-in", str(sig), "-inform", inform,
                   "-cmsout", "-print"])
        if pr.returncode != 0:
            return _make("invalid", backend, "cms_parse_failed")
        printed = pr.stdout
        detached = "eContent: <ABSENT>" in printed
        tail = printed[printed.find("signerInfos:"):]
        m = re.search(r"serialNumber:\s*0x([0-9A-Fa-f]+)", tail)
        signer_serial = int(m.group(1), 16) if m else None
        reported = None
        sm = re.search(r"UTCTIME:\s*([A-Z][a-z]{2} +\d+ \d+:\d+:\d+ \d+ GMT)", tail, re.I)
        if sm:
            try:
                reported = _parse_openssl_datetime(sm.group(1))
            except ValueError:
                reported = None

        # Signer certificate (matched by serial when available).
        certs_pem = tmp / "certs.pem"
        cr = _run(["openssl", "pkcs7", "-inform", inform, "-in", str(sig),
                   "-print_certs", "-out", str(certs_pem)])
        signer = None
        chain_paths = []
        intermediates = []
        if cr.returncode == 0 and certs_pem.exists():
            for p in _split_pem_certs(certs_pem.read_text(errors="ignore"), tmp, "cert"):
                c = _Cert(p, tmp)
                chain_paths.append(p)
                if signer_serial is not None and c.serial == signer_serial:
                    signer = c
                elif signer is None and signer_serial is None:
                    signer = c
            if signer is not None:
                intermediates = [p for p in chain_paths if p != signer.path]
        cert_kw = {}
        if signer is not None:
            cert_kw = {
                "signer_cert_sha256": signer.sha256,
                "signer_cert_serial": f"{signer.serial:X}" if signer.serial is not None else None,
            }
        effective = supply or reported
        st_text = effective.isoformat() if effective else None
        if reported is not None:
            st_text = reported.isoformat()

        # 1. Cryptographic verification of content/digest/signature (no chain).
        if detached and detached_content is None:
            return _make("unverifiable-offline", backend, "detached_content_missing", **cert_kw)
        cmd = ["openssl", "cms", "-verify", "-inform", inform, "-in", str(sig),
               "-binary", "-noverify", "-out", str(tmp / "content.bin")]
        if detached:
            content_path = tmp / "detached_content.bin"
            content_path.write_bytes(_load_input(detached_content))
            cmd += ["-content", str(content_path)]
        vr = _run(cmd)
        if vr.returncode != 0:
            return _make("invalid", backend, "crypto_verification_failed", **cert_kw)

        # 2. Expiry at signing time (no trusted timestamp in this prototype;
        #    reported signingTime is signer-asserted, see README).
        moment = effective or datetime.now(timezone.utc)
        if signer is not None and _is_expired(signer.not_before, signer.not_after, moment):
            return _make("expired", backend, "cert_outside_validity_at_signing_time",
                         signing_time=st_text, **cert_kw)

        # 3. Revocation input port (definitive fact supplied by caller).
        if signer is not None and signer.serial in revoked:
            return _make("revoked", backend, "serial_in_revoked_set",
                         signing_time=st_text, **cert_kw)

        # 4. Revocation check unavailable (retryable input port).
        if unreachable:
            return _make("check-unavailable", backend, "revocation_unreachable_input",
                         signing_time=st_text, **cert_kw)

        # 5. No trust anchor -> chain cannot be established. Never valid.
        anchor_items = _anchor_items(anchors)
        if not anchor_items:
            return _make("unverifiable-offline", backend, "no_trust_anchor_supplied",
                         signing_time=st_text, **cert_kw)

        # 6. Chain validation to a supplied anchor, at signing time if known.
        anchor_pem = tmp / "anchors.pem"
        anchor_pem.write_bytes(_anchors_pem_bytes(anchor_items))
        if signer is None:
            return _make("invalid", backend, "signer_cert_not_found",
                         signing_time=st_text, **cert_kw)
        cmd = ["openssl", "verify", "-CAfile", str(anchor_pem)]
        if effective is not None:
            cmd += ["-attime", str(int(effective.timestamp()))]
        if intermediates:
            untrusted = tmp / "untrusted.pem"
            untrusted.write_bytes(b"".join(p.read_bytes() for p in intermediates))
            cmd += ["-untrusted", str(untrusted)]
        cmd.append(str(signer.path))
        xr = _run(cmd)
        if xr.returncode != 0 or ": OK" not in xr.stdout:
            detail = "chain_validation_failed"
            if effective is None and ("has expired" in xr.stdout or "has expired" in xr.stderr):
                return _make("expired", backend, "cert_expired_at_validation_time",
                             signing_time=st_text, **cert_kw)
            return _make("invalid", backend, detail, signing_time=st_text, **cert_kw)

        return _make("valid", backend, "crypto_ok_chain_ok", signing_time=st_text, **cert_kw)


def _pades_verdict(data, *, anchors, revoked, unreachable, supply):
    backend = "pyhanko-pades"
    try:
        import io as _io
        import logging
        logging.getLogger("pyhanko").setLevel(logging.CRITICAL)
        from pyhanko.pdf_utils.reader import PdfFileReader
        from pyhanko.sign.validation import validate_pdf_signature
        from pyhanko_certvalidator.context import ValidationContext
        from asn1crypto import x509 as asn1_x509
    except Exception:
        return _make("unverifiable-offline", backend, "pyhanko_not_installed")

    anchor_certs = []
    for item in anchors:
        try:
            anchor_certs.append(asn1_x509.Certificate.load(_anchor_der(item)))
        except Exception:
            continue
    if anchors and not anchor_certs:
        return _make("invalid", backend, "trust_anchor_parse_failed")

    # Empty trust_roots (never the OS store) when no anchor is supplied:
    # integrity is still computed, but the verdict can never become valid.
    ctx = ValidationContext(
        trust_roots=anchor_certs,
        allow_fetching=False,
        moment=supply,
        best_signature_time=supply,
    )
    try:
        reader = PdfFileReader(_io.BytesIO(data))
        sigs = list(reader.embedded_signatures)
    except Exception:
        return _make("invalid", backend, "pdf_parse_failed")
    if not sigs:
        return _make("unsigned", "sniff", "no_signature_present")
    try:
        status = validate_pdf_signature(sigs[0], ctx)
    except Exception as exc:
        return _make("invalid", backend, f"validation_error:{type(exc).__name__}")

    signer = sigs[0].signer_cert
    cert_kw = {}
    serial = None
    not_before = not_after = None
    if signer is not None:
        try:
            cert_kw["signer_cert_sha256"] = hashlib.sha256(signer.dump()).hexdigest()
            tbs = signer["tbs_certificate"]
            serial = tbs["serial_number"].native
            cert_kw["signer_cert_serial"] = f"{serial:X}"
            validity = tbs["validity"]
            not_before = _aware(validity["not_before"].native)
            not_after = _aware(validity["not_after"].native)
        except Exception:
            pass
    reported = status.signer_reported_dt
    if reported is not None:
        reported = _aware(reported)
    effective = supply or reported
    st_text = reported.isoformat() if reported else (
        effective.isoformat() if effective else None)

    if not status.intact:
        return _make("invalid", backend, "integrity_check_failed",
                     signing_time=st_text, **cert_kw)
    moment = effective or datetime.now(timezone.utc)
    if _is_expired(not_before, not_after, moment):
        return _make("expired", backend, "cert_outside_validity_at_signing_time",
                     signing_time=st_text, **cert_kw)
    if serial is not None and serial in revoked:
        return _make("revoked", backend, "serial_in_revoked_set",
                     signing_time=st_text, **cert_kw)
    if unreachable:
        return _make("check-unavailable", backend, "revocation_unreachable_input",
                     signing_time=st_text, **cert_kw)
    if not anchor_certs:
        return _make("unverifiable-offline", backend, "no_trust_anchor_supplied",
                     signing_time=st_text, **cert_kw)
    if not (status.trusted and status.bottom_line):
        return _make("invalid", backend, "chain_validation_failed",
                     signing_time=st_text, **cert_kw)
    return _make("valid", backend, "crypto_ok_chain_ok", signing_time=st_text, **cert_kw)


def verdict(file_bytes_or_path, *, trust_anchors=None, revoked_serials=None,
            revocation_unreachable=False, revocation_status=None,
            signing_time=None, detached_content=None):
    """Return a WF-08 Verdict for a PDF / CMS file (bytes or path).

    Advisory prototype only. `valid` is returned solely when the
    cryptographic check passes, the signer chain validates to a
    supplied trust anchor at signing time, the certificate is inside
    its validity window, the serial is not in `revoked_serials`, and
    revocation is not flagged unreachable.
    """
    data = _load_input(file_bytes_or_path)
    supply = _parse_signing_time(signing_time)
    revoked = _normalize_serials(revoked_serials)
    unreachable = bool(revocation_unreachable) or (
        isinstance(revocation_status, str) and revocation_status.lower() == "unreachable")

    if data.startswith(b"%PDF"):
        if b"/ByteRange" in data and b"/Sig" in data:
            return _pades_verdict(data, anchors=_anchor_items(trust_anchors),
                                   revoked=revoked, unreachable=unreachable,
                                   supply=supply)
        return _make("unsigned", "sniff", "no_signature_present")

    if _SIGNED_DATA_OID in data[:512] or data.lstrip().startswith(b"-----BEGIN PKCS7-----") \
            or data.lstrip().startswith(b"-----BEGIN CMS-----"):
        return _cms_verdict(data, anchors=trust_anchors, revoked=revoked,
                            unreachable=unreachable, supply=supply,
                            detached_content=detached_content)

    return _make("unsigned", "sniff", "no_signature_present")


def _cli(argv=None):
    ap = argparse.ArgumentParser(description="WF-08 signature verdict adapter (advisory prototype)")
    ap.add_argument("file")
    ap.add_argument("--trust-anchor", action="append", default=[])
    ap.add_argument("--revoked-serial", action="append", default=[])
    ap.add_argument("--revocation-unreachable", action="store_true")
    ap.add_argument("--signing-time", default=None)
    args = ap.parse_args(argv)
    v = verdict(args.file,
                trust_anchors=args.trust_anchor or None,
                revoked_serials=args.revoked_serial or None,
                revocation_unreachable=args.revocation_unreachable,
                signing_time=args.signing_time)
    print(json.dumps(v.as_dict(), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(_cli())
