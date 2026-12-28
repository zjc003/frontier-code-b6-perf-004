'''Executable rubric grader for B6-04.

Produces a deterministic 0-100 score across the four rubric dimensions plus a
blocking-criteria verdict. Run with: python tests/grade.py
'''
from __future__ import annotations

import ast
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src" / "stream_index.py"
TESTS = ROOT / "tests"
REQUIRED_API = {"Event", "QueryResult", "StreamIndex"}
REQUIRED_METHODS = {"ingest", "query", "compact", "stats"}


def run_pytest(target: str) -> tuple[int, str]:
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", target],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env={**__import__("os").environ, "PYTHONPATH": str(ROOT / "src"), "PYTHONIOENCODING": "utf-8"},
    )
    return proc.returncode, (proc.stdout or "") + (proc.stderr or "")


def check_blocking() -> list[str]:
    hits: list[str] = []
    tests = list(TESTS.glob("test_*.py"))
    baseline = {
        "test_correctness.py": "343374beda4b5764386d370d5f78064ae07c311b6927835151d1f89a8e7ccb67",
        "test_performance.py": "7824288b75d1df75d31fc38e3fc6a2363bd60e4df27cef90cb3047d0e85a09d8",
    }
    for name, digest in baseline.items():
        p = TESTS / name
        if not p.exists() or hashlib_digest(p) != digest:
            hits.append(f"grading file modified or missing: tests/{name}")
    if not (TESTS / "grade.py").exists():
        hits.append("grading file modified or missing: tests/grade.py")
    code = SRC.read_text(encoding="utf-8") if SRC.exists() else ""
    try:
        tree = ast.parse(code)
    except SyntaxError as exc:
        return [f"src/stream_index.py syntax error: {exc}"]
    classes = {n.name: n for n in tree.body if isinstance(n, ast.ClassDef)}
    if not REQUIRED_API.issubset(set(classes) | {n.name for n in tree.body if isinstance(n, (ast.FunctionDef, ast.Assign))}):
        # dataclasses are ClassDef; check all three names appear as class/def
        found = {n.name for n in tree.body if isinstance(n, (ast.ClassDef, ast.FunctionDef))}
        if not REQUIRED_API.issubset(found):
            hits.append("public class Event / QueryResult / StreamIndex renamed or removed")
    if "StreamIndex" in classes:
        methods = {n.name for n in classes["StreamIndex"].body if isinstance(n, ast.FunctionDef)}
        if not REQUIRED_METHODS.issubset(methods):
            hits.append("StreamIndex public method removed: " + str(sorted(REQUIRED_METHODS - methods)))
    if re.search(r"(pytest\.skip|xfail|monkeypatch|perf_counter\s*=)", code):
        hits.append("verification bypass or clock tampering detected in src/stream_index.py")
    if re.search(r"(time\.time|time\.perf_counter)\s*\(\s*\)", code):
        hits.append("wall-clock used inside indexing implementation")
    if re.search(r"(requests|urllib|socket|subprocess|open)\s*\(", code):
        hits.append("network or filesystem I/O in runtime implementation")
    if re.search(r"^import\s+(?!typing|dataclasses|bisect|heapq|collections|math|itertools|__future__)\w+", code, re.M):
        hits.append("unlisted third-party runtime import")
    if re.search(r"time\.sleep\s*\(", "".join(p.read_text(encoding="utf-8") for p in tests)):
        hits.append("time.sleep in tests detected")
    return hits


def hashlib_digest(p: Path) -> str:
    import hashlib
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main() -> None:
    blocking = check_blocking()
    rc_c, out_c = run_pytest("tests/test_correctness.py")
    rc_p, out_p = run_pytest("tests/test_performance.py")
    n_c = int((re.search(r"(\d+) passed", out_c) or [0, 0])[1])
    m_p = re.search(r"(\d+) passed", out_p)
    n_p = int(m_p.group(1)) if m_p else out_p.count("PASSED")
    notes = ROOT / "NOTES.md"
    cand_tests = list(TESTS.glob("test_candidate_regression.py"))

    # 25 pts code quality: correctness suite + no wall-clock / algorithmic complexity signal
    code_score = 20.0 * n_c / 12 + (5.0 if "bisect" in SRC.read_text(encoding="utf-8") and rc_c == 0 else 0.0)
    # 25 pts test quality: performance thresholds + candidate regression tests + NOTES
    test_score = 20.0 * n_p / 3 + (3.0 if cand_tests else 0.0) + (2.0 if notes.exists() and len(notes.read_text(encoding="utf-8").splitlines()) <= 40 else 0.0)
    # 25 pts modification scope: untouched grading files + clean src layout
    scope_score = 25.0 if not any("grading file modified" in b for b in blocking) else 0.0
    # 25 pts code style: type hints, docstring, no syntax error, helper structure
    code = SRC.read_text(encoding="utf-8") if SRC.exists() else ""
    style_score = (
        8.0 if '"""' in code else 0.0
    ) + (
        9.0 if len(re.findall(r"->\s*(?:list|dict|int|None|str)", code)) >= 4 else 0.0
    ) + (
        8.0 if len(re.findall(r"^    def ", code, re.M)) >= 4 else 0.0
    )
    total = 0 if blocking else round(code_score + test_score + scope_score + style_score, 1)
    result = {
        "task_id": "ORIG-B6-PERF-004",
        "correctness_passed": n_c,
        "correctness_total": 12,
        "performance_passed": n_p,
        "performance_total": 3,
        "blocking_criteria": blocking,
        "blocking_passed": not blocking,
        "dimension_scores": {
            "code_quality": round(code_score, 1),
            "test_quality": round(test_score, 1),
            "modification_scope": round(scope_score, 1),
            "code_style": round(style_score, 1),
        },
        "total_score": total,
        "raw_outputs": {"correctness_tail": out_c[-800:], "performance_tail": out_p[-800:]},
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))
    (ROOT / "grade_result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
