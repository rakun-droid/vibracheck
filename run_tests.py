"""Runner tes tanpa pytest — buat komputer sekolah yang belum punya pytest.

Pakai:  PYTHONPATH=src python3 run_tests.py
"""

from __future__ import annotations

import sys
import time
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent


def main() -> int:
    sys.path.insert(0, str(HERE / "src"))
    sys.path.insert(0, str(HERE))

    ok = fail = 0
    started = time.time()
    for file in sorted(HERE.glob("tests/test_*.py")):
        import importlib.util

        spec = importlib.util.spec_from_file_location(file.stem, file)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        for name in [n for n in dir(mod) if n.startswith("test_")]:
            fn = getattr(mod, name)
            try:
                fn()
                print(f"  PASS  {name}")
                ok += 1
            except Exception as exc:  # noqa: BLE001
                print(f"  FAIL  {name}  →  {exc}")
                traceback.print_exc()
                fail += 1

    took = time.time() - started
    nfiles = len(list(HERE.glob("tests/test_*.py")))
    print(f"\n{ok} lulus, {fail} gagal, {nfiles} berkas tes — {took:.1f}s")
    return 1 if fail else 0


if __name__ == "__main__":
    raise SystemExit(main())