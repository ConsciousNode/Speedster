#!/usr/bin/env python3
"""19-r31-positive-controls.py — Real mutation-based positive controls (PC-R3-1..9).

Each control mutates the REAL speedster.html in an isolated temp file, invokes
the REAL test suite meant to notice that defect (Suite 16 or Suite 17), and
asserts that the real test exits non-zero (fails) with an assertion/error.
Records which exact test caught each control in results/19-r31-positive-controls.json
and results.jsonl.
"""

import hashlib
import json
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

TESTS_DIR = Path(__file__).resolve().parent
DIST_DIR = TESTS_DIR.parent
RESULTS_DIR = TESTS_DIR / "results"
RESULTS_DIR.mkdir(parents=True, exist_ok=True)
JSONL_PATH = DIST_DIR / "results.jsonl"


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def replace_exact(src: str, old: str, new: str, expected_count: int, label: str) -> str:
    cnt = src.count(old)
    if cnt != expected_count:
        raise RuntimeError(f"{label}: expected {expected_count} match(es), found {cnt}")
    return src.replace(old, new)


def mutate_pc1(src: str) -> str:
    # PC-R3-1: A renderer block altered by one character in the exported player
    return replace_exact(
        src,
        "const body = extractLabeledBlock(b.scriptId, b.name);",
        "const body = extractLabeledBlock(b.scriptId, b.name) + (b.name === '05-renderer.js' ? ' ' : '');",
        1,
        "PC-R3-1",
    )


def mutate_pc2(src: str) -> str:
    # PC-R3-2: A sound scheduled two frames late
    return replace_exact(
        src,
        "let when = originCtxTime + evStart;",
        "let when = originCtxTime + evStart + (2 / 24);",
        1,
        "PC-R3-2",
    )


def mutate_pc3(src: str) -> str:
    # PC-R3-3: Round 2.2 frame-match sound code put back (no pre-scheduling of future sounds)
    return replace_exact(
        src,
        "const cached = getDecodedBuffer(snd.id);",
        "if (Math.abs(ev.startTimeSec - fromSec) > 0.005) continue;\n        const cached = getDecodedBuffer(snd.id);",
        1,
        "PC-R3-3",
    )


def mutate_pc4(src: str) -> str:
    # PC-R3-4: Volume envelope held constant (remove linearRampToValueAtTime calls)
    return replace_exact(
        src,
        "gainParam.linearRampToValueAtTime(sorted[k].left, scheduleStartTime + (sorted[k].t - off));",
        "/* mutant PC-R3-4: envelope held constant */",
        2,
        "PC-R3-4",
    )


def mutate_pc5(src: str) -> str:
    # PC-R3-5: Unescaped '<' in the embedded JSON
    return replace_exact(
        src,
        ".replace(/</g, '\\\\u003c')",
        ".replace(/</g, '<')",
        1,
        "PC-R3-5",
    )


def mutate_pc6(src: str) -> str:
    # PC-R3-6: CSP policy tag removed from exported HTML
    return replace_exact(
        src,
        "'<meta http-equiv=\"Content-Security-Policy\" content=\"' + csp + '\">',",
        "'',",
        1,
        "PC-R3-6",
    )


def mutate_pc7(src: str) -> str:
    # PC-R3-7: A timestamp in the export (breaks byte-identical round trip)
    return replace_exact(
        src,
        "'<!DOCTYPE html>',",
        "'<!DOCTYPE html><!-- exported ' + performance.now() + '-' + Date.now() + ' -->',",
        1,
        "PC-R3-7",
    )


def mutate_pc8(src: str) -> str:
    # PC-R3-8: Open executing the file's scripts
    return replace_exact(
        src,
        "function loadFromTextFile(text, fileName) {\n      const extracted = C.extractDocumentFromText(text);",
        "function loadFromTextFile(text, fileName) {\n      const _m = String(text).match(/<script>([\\s\\S]*?)<\\/script>/i); if (_m) { const _s = document.createElement('script'); _s.textContent = _m[1]; document.head.appendChild(_s); _s.remove(); }\n      const extracted = C.extractDocumentFromText(text);",
        1,
        "PC-R3-8",
    )


def mutate_pc9(src: str) -> str:
    # PC-R3-9: A symbol only used inside another symbol dropped as unused
    return replace_exact(
        src,
        "queue.push(sid);",
        "/* mutant PC-R3-9: drop nested-only symbol */",
        1,
        "PC-R3-9",
    )


CONTROLS = [
    (
        "PC-R3-1",
        "Renderer block altered by 1 character in export",
        mutate_pc1,
        "17-r3-browser-share-and-player.py (Check #2: block hash check)",
        lambda mut_path: [sys.executable, str(TESTS_DIR / "17-r3-browser-share-and-player.py"), "--studio", str(mut_path), "--only", "block_hashes"],
    ),
    (
        "PC-R3-2",
        "Sound scheduled 2 frames late",
        mutate_pc2,
        "17-r3-browser-share-and-player.py (Check #4: sound scheduling oracle)",
        lambda mut_path: [sys.executable, str(TESTS_DIR / "17-r3-browser-share-and-player.py"), "--studio", str(mut_path), "--only", "sound_envelope"],
    ),
    (
        "PC-R3-3",
        "Round 2.2 frame-match sound code put back (misses sound across 600 ms stall)",
        mutate_pc3,
        "17-r3-browser-share-and-player.py (Check #5: 600 ms stall audio test)",
        lambda mut_path: [sys.executable, str(TESTS_DIR / "17-r3-browser-share-and-player.py"), "--studio", str(mut_path), "--only", "stall"],
    ),
    (
        "PC-R3-4",
        "Volume envelope held constant (no linearRampToValueAtTime)",
        mutate_pc4,
        "17-r3-browser-share-and-player.py (Check #4: volume envelope ramp check)",
        lambda mut_path: [sys.executable, str(TESTS_DIR / "17-r3-browser-share-and-player.py"), "--studio", str(mut_path), "--only", "sound_envelope"],
    ),
    (
        "PC-R3-5",
        "Unescaped '<' in embedded JSON",
        mutate_pc5,
        "17-r3-browser-share-and-player.py (Check #7: hostile names XSS check)",
        lambda mut_path: [sys.executable, str(TESTS_DIR / "17-r3-browser-share-and-player.py"), "--studio", str(mut_path), "--only", "hostile_names"],
    ),
    (
        "PC-R3-6",
        "CSP policy meta tag removed from export",
        mutate_pc6,
        "17-r3-browser-share-and-player.py (Check #6: offline & CSP check)",
        lambda mut_path: [sys.executable, str(TESTS_DIR / "17-r3-browser-share-and-player.py"), "--studio", str(mut_path), "--only", "offline_csp"],
    ),
    (
        "PC-R3-7",
        "Timestamp injected into export HTML",
        mutate_pc7,
        "17-r3-browser-share-and-player.py (Check #8: round-trip byte-identical export)",
        lambda mut_path: [sys.executable, str(TESTS_DIR / "17-r3-browser-share-and-player.py"), "--studio", str(mut_path), "--only", "roundtrip_hostile_open"],
    ),
    (
        "PC-R3-8",
        "Open executing the file's scripts",
        mutate_pc8,
        "17-r3-browser-share-and-player.py (Check #9: hostile file Open check)",
        lambda mut_path: [sys.executable, str(TESTS_DIR / "17-r3-browser-share-and-player.py"), "--studio", str(mut_path), "--only", "roundtrip_hostile_open"],
    ),
    (
        "PC-R3-9",
        "Symbol only used inside another symbol dropped as unused",
        mutate_pc9,
        "16-r3-export-core-and-controls.js (Test #2: reachability pruning check)",
        lambda mut_path: ["node", str(TESTS_DIR / "16-r3-export-core-and-controls.js"), "--studio", str(mut_path)],
    ),
]


def extract_failure_line(stderr: str, stdout: str) -> str:
    combined = (stderr or "") + "\n" + (stdout or "")
    lines = [ln.strip() for ln in combined.splitlines() if ln.strip()]
    for ln in reversed(lines):
        if "AssertionError" in ln or "Error:" in ln or "FAIL" in ln or "ERR_ASSERTION" in ln:
            return ln[:240]
    return (lines[-1][:240] if lines else "non-zero exit")


def main():
    studio_path = DIST_DIR / "speedster.html"
    orig_bytes = studio_path.read_bytes()
    orig_text = orig_bytes.decode("utf-8")
    code_sha = sha256_bytes(orig_bytes)

    results = []
    jsonl_records = []

    with tempfile.TemporaryDirectory(prefix="speedster-r31-mutants-") as tmp:
        tmp_dir = Path(tmp)
        for pc_id, desc, mut_fn, caught_by, cmd_fn in CONTROLS:
            mut_text = mut_fn(orig_text)
            assert mut_text != orig_text, f"{pc_id}: mutation produced identical file!"
            mut_path = tmp_dir / f"{pc_id.lower()}-speedster.html"
            mut_path.write_text(mut_text, encoding="utf-8")

            t0 = time.time()
            proc = subprocess.run(
                cmd_fn(mut_path),
                cwd=str(TESTS_DIR),
                capture_output=True,
                text=True,
                timeout=90,
            )
            elapsed_ms = int((time.time() - t0) * 1000)
            caught = proc.returncode != 0
            fail_line = extract_failure_line(proc.stderr, proc.stdout)

            print(f"  [{pc_id}] {'CAUGHT' if caught else 'MISSED'} (exit={proc.returncode}, {elapsed_ms}ms) by {caught_by}: {fail_line}")
            assert caught, f"Positive control {pc_id} ({desc}) was NOT caught by {caught_by}!"

            results.append({
                "id": pc_id,
                "desc": desc,
                "caught": True,
                "caughtBy": caught_by,
                "exitCode": proc.returncode,
                "elapsedMs": elapsed_ms,
                "failureSummary": fail_line,
                "mutantSha256": sha256_bytes(mut_text.encode("utf-8")),
            })
            jsonl_records.append({
                "suite": "19-r31-positive-controls",
                "metric": "positive_control",
                "controlId": pc_id,
                "caught": True,
                "caughtBy": caught_by,
                "exitCode": proc.returncode,
                "elapsedMs": elapsed_ms,
                "codeSha256": code_sha,
                "inputSha256": sha256_bytes(mut_text.encode("utf-8")),
                "timestamp": datetime.now(timezone.utc).isoformat(),
            })

    with open(JSONL_PATH, "a", encoding="utf-8") as f:
        for rec in jsonl_records:
            f.write(json.dumps(rec, sort_keys=True) + "\n")

    (RESULTS_DIR / "19-r31-positive-controls.json").write_text(
        json.dumps({
            "suite": "19-r31-positive-controls",
            "passed": True,
            "codeSha256": code_sha,
            "totalControls": len(results),
            "caughtControls": sum(1 for r in results if r["caught"]),
            "controls": results,
        }, indent=2),
        encoding="utf-8",
    )
    print(f"PASS 19-r31-positive-controls ({len(results)}/{len(results)} real mutations on speedster.html caught by real tests)")


if __name__ == "__main__":
    main()
