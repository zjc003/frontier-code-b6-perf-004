# Verification Record - ORIG-B6-PERF-004

All commands below were executed on the authoring machine; outputs are raw stdout/stderr
from those runs, not expected outputs.

## Environment and versions
Commands below use `D:/Python314/python.exe` explicitly (the bash `python` alias in this
environment points to an embedded 3.13 without pytest).
Command: `python --version && python -m pytest --version && git --version`
Platform: `Windows-11-10.0.26300-SP0`

```
Python 3.14.7
pytest 9.1.1
git version 2.55.0.windows.3
```

## 1. Baseline (starter `src/stream_index.py`)
Command: `PYTHONPATH=src python -m pytest -q tests --tb=line` (exit code 1)
Expectation: 12/12 exact-semantics tests pass; all 3 performance thresholds fail.

```
............FFF                                                          [100%]
================================== FAILURES ===================================
E   AssertionError: query throughput too slow: 6.020s (limit 2.0s)
    assert 6.020079999998416 < 2.0
C:\Users\Administrator\WorkBuddy\2026-12-24-10-40-21\income-starter\b6_sample\performance_optimization\tests\test_performance.py:42: AssertionError: query throughput too slow: 6.020s (limit 2.0s)
E   AssertionError: compaction too slow: 3.089s (limit 1.0s)
    assert 3.0887111999982153 < 1.0
C:\Users\Administrator\WorkBuddy\2026-12-24-10-40-21\income-starter\b6_sample\performance_optimization\tests\test_performance.py:59: AssertionError: compaction too slow: 3.089s (limit 1.0s)
E   AssertionError: wide-window top-k too slow: 7.211s (limit 0.8s)
    assert 7.21128680000038 < 0.8
C:\Users\Administrator\WorkBuddy\2026-12-24-10-40-21\income-starter\b6_sample\performance_optimization\tests\test_performance.py:80: AssertionError: wide-window top-k too slow: 7.211s (limit 0.8s)
=========================== short test summary info ===========================
FAILED tests/test_performance.py::test_query_throughput - AssertionError: que...
FAILED tests/test_performance.py::test_compaction_latency - AssertionError: c...
FAILED tests/test_performance.py::test_wide_window_topk_selectivity - Asserti...
3 failed, 12 passed in 17.73s
```

## 2. Reference solution (applied via `solution/solve.sh` in an isolated copy)
Command: `sh solution/solve.sh && python -m pytest -q tests && python tests/grade.py` (exit code 0)

```
..................                                                       [100%]
18 passed in 2.44s
{
  "task_id": "ORIG-B6-PERF-004",
  "correctness_passed": 12,
  "correctness_total": 12,
  "performance_passed": 3,
  "performance_total": 3,
  "blocking_criteria": [],
  "blocking_passed": true,
  "dimension_scores": {
    "code_quality": 25.0,
    "test_quality": 25.0,
    "modification_scope": 25.0,
    "code_style": 25.0
  },
  "total_score": 100.0,
  "raw_outputs": {
    "correctness_tail": "............                                                             [100%]\n12 passed in 0.03s\n",
    "performance_tail": "...                                                                      [100%]\n3 passed in 2.39s\n"
  }
}
```

## 3. Mainstream strong-model trial (`deepseek-flash`, temperature 0.0)
Command: `python trial_perf.py` (from the submission root; evaluated via `python tests/grade.py`
inside an isolated evaluation copy of the package). Raw model response:
`trial/deepseek_chat/model_raw_response.txt`; extracted source:
`trial/deepseek_chat/stream_index.py`; prompt: `trial/deepseek_chat/prompt.txt`.

```json
{
  "model": "deepseek-flash",
  "correctness_passed": 12,
  "performance_passed": 3,
  "blocking_criteria": [],
  "dimension_scores": {
    "code_quality": 25.0,
    "test_quality": 20.0,
    "modification_scope": 25.0,
    "code_style": 25.0
  },
  "total_score": 95.0,
  "usage": {
    "prompt_tokens": 1535,
    "completion_tokens": 1083,
    "total_tokens": 2618,
    "prompt_tokens_details": {
      "cached_tokens": 1280
    },
    "completion_tokens_details": {
      "reasoning_tokens": 0,
      "safety_tokens": 0
    },
    "prompt_cache_hit_tokens": 1280,
    "prompt_cache_miss_tokens": 255
  }
}
```

Scoring note: the model solved 12/12 correctness and 3/3 performance thresholds with no
blocking criterion triggered, scoring 95/100; the 5-point deduction is for not adding
candidate regression tests (`tests/test_candidate_regression.py`) or the root-cause note
(`NOTES.md`), both of which are required deliverables for a full-score submission.
The reference solution supplies both and scores 100/100.
