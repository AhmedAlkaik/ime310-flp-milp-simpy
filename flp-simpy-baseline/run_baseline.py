"""Entry point to execute the S0 baseline SimPy simulation from repo root or module dir."""

import sys
from pathlib import Path

MODULE_ROOT = Path(__file__).resolve().parent
if str(MODULE_ROOT) not in sys.path:
    sys.path.insert(0, str(MODULE_ROOT))

from simpy_baseline.main import main

if __name__ == "__main__":
    main()
