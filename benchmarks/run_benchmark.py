#!/usr/bin/env python3
"""Direct-CLI OCR benchmark harness for the scanned fixtures (#88).

Runs tesseract directly on the PNG fixtures and on PDF fixtures
rasterized with pdftoppm (when present). This measures the *direct CLI*
path only: figure class ``measured-direct-cli``. It is NOT a Paperless
stack measurement (no Paperless, OCRmyPDF, workers or whole-stack RSS);
the Paperless-stack OCR run remains issue #91.

Scoring: expected and OCR text are whitespace-normalized (all runs of
whitespace collapsed to single spaces, ends stripped) before computing
CER (character Levenshtein / expected length) and WER (word Levenshtein /
expected word count). Empty expected text scores 0.0 when the OCR output
is also empty after normalization, else 1.0.

Usage:
  python3 benchmarks/run_benchmark.py [--manifest PATH] [--corpus-root DIR]
      [--limit N] [--class CLASS] [--split dev|heldout|all]
      [--ocr-lang ita+eng] [--out report.json]
Split discipline (#95 V0-8b): manifests carrying a per-document `split`
field refuse to run by default; an explicit `--split dev|heldout|all` is
required. `--split dev` is the development-iteration path and never
touches held-out documents. Manifests without a `split` field (scanned
smoke) are unaffected by default and reject an explicit `--split`.
Confidence (#95 residual): each measured row also carries tesseract
word-confidence from a second TSV run (level-5 words, conf >= 0):
document mean/min plus per-page means. The Paperless API exposes no
per-page confidence, so this is measured-direct-cli only, never
stack-measured. PDF rasterization uses pdftoppm, falling back to
ghostscript (`gs`) at 72 dpi when pdftoppm is absent.

Exit codes: 0 = run completed (NOT RUN rows allowed), 2 = tesseract missing.
"""
import argparse
import csv
import io
import json
import resource
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HARNESS_VERSION = "1.2.0"
FIGURE_CLASS = "measured-direct-cli"
OCR_TIMEOUT_S = 60


def levenshtein(a, b) -> int:
    """Classic two-row dynamic-programming Levenshtein distance."""
    if a == b:
        return 0
    if not a:
        return len(b)
    if not b:
        return len(a)
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, start=1):
        cur = [i]
        for j, cb in enumerate(b, start=1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def normalize(text: str) -> str:
    return " ".join(text.split())


def cer(expected: str, actual: str):
    exp, act = normalize(expected), normalize(actual)
    if not exp:
        return 0.0 if not act else 1.0
    return levenshtein(exp, act) / len(exp)


def wer(expected: str, actual: str):
    exp, act = normalize(expected).split(), normalize(actual).split()
    if not exp:
        return 0.0 if not act else 1.0
    return levenshtein(exp, act) / len(exp)


def child_peak_rss_kb():
    """Best-effort peak RSS (KiB) of terminated children, cumulative max."""
    try:
        rss = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
    except (ValueError, OSError, AttributeError):
        return None
    if sys.platform == "darwin":  # ru_maxrss is in bytes on macOS
        rss //= 1024
    return int(rss) if rss else None


def tool_info(name: str, version_args) -> dict:
    path = shutil.which(name)
    version = None
    if path:
        try:
            proc = subprocess.run([path, *version_args], capture_output=True,
                                  text=True, timeout=10)
            out = (proc.stdout or proc.stderr or "").strip().splitlines()
            version = out[0].strip() if out else None
        except Exception:
            version = None
    return {"name": name, "present": bool(path), "path": path, "version": version}


def resolve_input(manifest_path: Path, corpus_root, rel: str) -> Path:
    candidates = []
    if corpus_root:
        candidates.append(Path(corpus_root) / rel)
    candidates += [manifest_path.parent / "scanned" / rel,
                   manifest_path.parent / rel]
    for cand in candidates:
        if cand.is_file():
            return cand
    return candidates[0]


def run_ocr(tesseract: str, image: Path, lang: str, timeout: int = OCR_TIMEOUT_S):
    """Return (ok, text_or_error, error_class, seconds)."""
    start = time.perf_counter()
    try:
        proc = subprocess.run([tesseract, str(image), "stdout", "-l", lang],
                              capture_output=True, text=True, errors="replace",
                              timeout=timeout)
    except subprocess.TimeoutExpired:
        return False, None, "timeout", time.perf_counter() - start
    except OSError as exc:
        return False, str(exc), "spawn_error", time.perf_counter() - start
    seconds = time.perf_counter() - start
    if proc.returncode != 0:
        detail = (proc.stderr or "").strip().splitlines()
        return False, detail[0] if detail else f"exit {proc.returncode}", "ocr_error", seconds
    return True, proc.stdout or "", None, seconds


def parse_tsv_confidence(tsv_text: str):
    """Summarize tesseract TSV word confidences (level 5, conf >= 0).

    Returns {words, mean_confidence, min_confidence, pages:[{page,
    words, mean_confidence}]} or None when no word rows are usable.
    shortcut: page grouping only; word texts are not retained.
    """
    pages = {}
    try:
        rows = csv.DictReader(io.StringIO(tsv_text), delimiter="\t")
        for row in rows:
            try:
                if row.get("level") != "5" or not (row.get("text") or "").strip():
                    continue
                conf = float(row["conf"])
                page = int(row.get("page_num") or 1)
            except (TypeError, ValueError, KeyError):
                continue
            if conf < 0:
                continue
            pages.setdefault(page, []).append(conf)
    except csv.Error:
        return None
    all_conf = [c for vals in pages.values() for c in vals]
    if not all_conf:
        return None
    return {
        "words": len(all_conf),
        "mean_confidence": round(sum(all_conf) / len(all_conf), 4),
        "min_confidence": round(min(all_conf), 4),
        "pages": [
            {"page": p, "words": len(vals),
             "mean_confidence": round(sum(vals) / len(vals), 4)}
            for p, vals in sorted(pages.items())
        ],
    }


def rasterize_pdf_gs(gs: str, pdf: Path, tmpdir: Path):
    """Rasterize page 1 at 72 dpi with ghostscript (pdftoppm fallback).

    shortcut: page 1 only, same limit as the pdftoppm path; the corpus
    fixtures are single-page.
    """
    out = tmpdir / "page-%d.png"
    try:
        proc = subprocess.run(
            [gs, "-dNOPAUSE", "-dBATCH", "-q", "-sDEVICE=pnggray", "-r72",
             f"-sOutputFile={out}", str(pdf)],
            capture_output=True, text=True, timeout=OCR_TIMEOUT_S)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return None, f"rasterize_error: {exc}"
    if proc.returncode != 0:
        return None, "rasterize_error"
    pages = sorted(tmpdir.glob("page-*.png"))
    return (pages[0], None) if pages else (None, "rasterize_error: no page produced")


def rasterize_pdf(pdftoppm: str, pdf: Path, tmpdir: Path):
    """Rasterize page 1 at 72 dpi (PDF page size equals raster pixels)."""
    prefix = tmpdir / "page"
    try:
        proc = subprocess.run([pdftoppm, "-png", "-r", "72", str(pdf), str(prefix)],
                              capture_output=True, text=True, timeout=OCR_TIMEOUT_S)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return None, f"rasterize_error: {exc}"
    if proc.returncode != 0:
        return None, "rasterize_error"
    pages = sorted(tmpdir.glob("page*.png"))
    return (pages[0], None) if pages else (None, "rasterize_error: no page produced")


def select_split(entries, split):
    """Filter entries by `split`; raise ValueError on ambiguous requests.

    Default (split=None) is refused when entries carry a split field, so
    a bare run on a split manifest can never silently touch held-out.
    """
    has_split = any("split" in e for e in entries)
    if split is None:
        if has_split:
            raise ValueError(
                "manifest carries per-document split; pass explicit "
                "--split dev|heldout|all (dev never touches held-out)")
        return list(entries)
    if split == "all":
        return list(entries)
    if not has_split:
        raise ValueError(
            f"--split {split} requested but manifest has no split field")
    return [e for e in entries if e.get("split") == split]


def percentile(values, pct: float):
    """Nearest-rank percentile of a non-empty sequence; None when empty."""
    if not values:
        return None
    ordered = sorted(values)
    rank = max(1, -(-int(pct * len(ordered)) // 100))  # ceil(pct/100 * n)
    return ordered[min(rank, len(ordered)) - 1]


def latency_summary(rows) -> dict:
    """Per-document latency percentiles over measured rows (seconds)."""
    durations = [r["duration_s"] for r in rows
                 if r.get("status") == "measured" and r.get("duration_s") is not None]
    return {"n": len(durations),
            "p50_s": percentile(durations, 50),
            "p95_s": percentile(durations, 95),
            "max_s": max(durations) if durations else None}


def base_row(entry: dict) -> dict:
    return {"id": entry.get("id"), "path": entry.get("path"),
            "class": entry.get("class"), "variant": entry.get("variant"),
            "split": entry.get("split"),
            "language": entry.get("language"), "format": entry.get("format"),
            "status": None, "error_class": None, "error": None,
            "duration_s": None, "cer": None, "wer": None,
            "confidence": None,
            "child_peak_rss_kb": None}


def measure(entry, image, tesseract, lang):
    row = base_row(entry)
    ok, text, err_class, seconds = run_ocr(tesseract, image, lang)
    row["duration_s"] = round(seconds, 4)
    row["child_peak_rss_kb"] = child_peak_rss_kb()
    if not ok:
        row["status"], row["error_class"], row["error"] = "failure", err_class, text
        return row
    expected = entry.get("expected_text", "")
    row["status"] = "measured"
    row["cer"] = cer(expected, text)
    row["wer"] = wer(expected, text)
    row["ocr_text"] = text
    # shortcut: second tesseract run for TSV confidence; keeps the text
    # path (and therefore CER/WER) byte-identical to previous runs.
    try:
        proc = subprocess.run(
            [tesseract, str(image), "stdout", "-l", lang, "tsv"],
            capture_output=True, text=True, errors="replace",
            timeout=OCR_TIMEOUT_S)
        if proc.returncode == 0:
            row["confidence"] = parse_tsv_confidence(proc.stdout or "")
    except (OSError, subprocess.TimeoutExpired):
        row["confidence"] = None
    return row


def aggregate(rows) -> dict:
    groups = {}
    for row in rows:
        key = f"{row.get('variant')}|{row.get('language')}"
        g = groups.setdefault(key, {"n": 0, "measured_n": 0, "cer_sum": 0.0,
                                    "wer_sum": 0.0, "time_sum": 0.0, "peak_rss_kb": 0,
                                    "conf_sum": 0.0, "conf_n": 0})
        g["n"] += 1
        if row["status"] == "measured":
            g["measured_n"] += 1
            g["cer_sum"] += row["cer"] or 0.0
            g["wer_sum"] += row["wer"] or 0.0
            g["time_sum"] += row["duration_s"] or 0.0
            g["peak_rss_kb"] = max(g["peak_rss_kb"], row["child_peak_rss_kb"] or 0)
            conf = (row.get("confidence") or {}).get("mean_confidence")
            if conf is not None:
                g["conf_sum"] += conf
                g["conf_n"] += 1
    out = {}
    for key, g in groups.items():
        m = g["measured_n"]
        out[key] = {
            "n": g["n"], "measured_n": m,
            "mean_cer": round(g["cer_sum"] / m, 6) if m else None,
            "mean_wer": round(g["wer_sum"] / m, 6) if m else None,
            "mean_time_s": round(g["time_sum"] / m, 4) if m else None,
            "peak_rss_kb": g["peak_rss_kb"] if m else None,
            "mean_confidence": (round(g["conf_sum"] / g["conf_n"], 4)
                                if g["conf_n"] else None),
            "confidence_n": g["conf_n"],
        }
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", default="benchmarks/corpus/scanned.manifest.json")
    ap.add_argument("--corpus-root", default=None)
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--class", dest="filter_class", default=None)
    ap.add_argument("--split", choices=["dev", "heldout", "all"], default=None,
                    help="required for split-bearing manifests; dev never touches held-out")
    ap.add_argument("--ocr-lang", default="ita+eng")
    ap.add_argument("--out", default="report.json")
    args = ap.parse_args()

    manifest_path = Path(args.manifest)
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    entries = manifest["documents"]
    try:
        entries = select_split(entries, args.split)
    except ValueError as exc:
        ap.error(str(exc))
    if args.filter_class:
        entries = [e for e in entries if e.get("class") == args.filter_class]
    if args.limit is not None:
        entries = entries[:args.limit]

    tesseract = tool_info("tesseract", ["--version"])
    pdftoppm = tool_info("pdftoppm", ["-v"])
    gs = tool_info("gs", ["--version"])
    tools = {t["name"]: t for t in (tesseract, pdftoppm, gs)}

    rows = []
    if not tesseract["present"]:
        for entry in entries:
            row = base_row(entry)
            row.update(status="NOT RUN", error_class="missing_tool",
                       error="tesseract not found on PATH")
            rows.append(row)
        exit_code = 2
    else:
        exit_code = 0
        with tempfile.TemporaryDirectory() as tmp:
            tmpdir = Path(tmp)
            for entry in entries:
                fmt = (entry.get("format") or "").lower()
                src = resolve_input(manifest_path, args.corpus_root, entry.get("path", ""))
                if not src.is_file():
                    row = base_row(entry)
                    row.update(status="failure", error_class="missing_input",
                               error=f"input not found: {src}")
                    rows.append(row)
                    continue
                if fmt == "pdf":
                    if not pdftoppm["present"] and not gs["present"]:
                        row = base_row(entry)
                        row.update(status="NOT RUN", error_class="missing_rasterizer",
                                   error="neither pdftoppm nor gs on PATH; PDF not rasterized")
                        rows.append(row)
                        continue
                    if pdftoppm["present"]:
                        image, err = rasterize_pdf(pdftoppm["path"], src, tmpdir)
                    else:
                        image, err = rasterize_pdf_gs(gs["path"], src, tmpdir)
                    for stale in tmpdir.glob("page*.png"):
                        if image and stale != image:
                            stale.unlink()
                    if err:
                        row = base_row(entry)
                        row.update(status="failure", error_class="rasterize_error", error=err)
                        rows.append(row)
                        continue
                elif fmt == "png":
                    image = src
                else:
                    row = base_row(entry)
                    row.update(status="NOT RUN", error_class="unsupported_format",
                               error=f"unsupported format {fmt!r}")
                    rows.append(row)
                    continue
                rows.append(measure(entry, image, tesseract["path"], args.ocr_lang))

    report = {
        "harness_version": HARNESS_VERSION,
        "figure_class": FIGURE_CLASS,
        "figure_class_note": (
            "Direct tesseract CLI on generated fixtures only; NOT the "
            "Paperless stack (no Paperless/OCRmyPDF/workers counted). "
            "Paperless-stack OCR remains issue #91."),
        "ocr_lang": args.ocr_lang,
        "manifest": str(manifest_path),
        "corpus_root": str(args.corpus_root) if args.corpus_root else None,
        "tools": tools,
        "normalization": "whitespace runs collapsed to single spaces, ends stripped",
        "rss_note": ("child_peak_rss_kb is RUSAGE_CHILDREN ru_maxrss after the "
                     "document (cumulative child peak, best-effort; KiB on Linux)"),
        "split": args.split or "unsplit-manifest",
        "latency": latency_summary(rows),
        "documents": rows,
        "aggregates": aggregate(rows),
    }
    Path(args.out).write_text(json.dumps(report, indent=2, sort_keys=True) + "\n",
                              encoding="utf-8")
    measured = sum(1 for r in rows if r["status"] == "measured")
    not_run = sum(1 for r in rows if r["status"] == "NOT RUN")
    failed = sum(1 for r in rows if r["status"] == "failure")
    print(f"rows {len(rows)} measured={measured} NOT_RUN={not_run} failures={failed} "
          f"-> {args.out}")
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
