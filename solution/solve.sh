#!/usr/bin/env sh
set -eu
cp "$(dirname "$0")/stream_index.py" src/stream_index.py
cp "$(dirname "$0")/NOTES.md" NOTES.md
cp "$(dirname "$0")/test_candidate_regression.py" tests/test_candidate_regression.py
