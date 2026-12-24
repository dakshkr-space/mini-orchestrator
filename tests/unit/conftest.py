# `pytest tests/unit` (as CI runs it) does not put the repo root on the import path; this does,
# so tests can `import gateway`, `import controller`, etc.
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
