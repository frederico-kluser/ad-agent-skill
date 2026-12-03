#!/usr/bin/env python3
"""ad.py — CLI da ad-agent-skill (somente biblioteca padrão). Veja `python scripts/ad.py --help`."""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from adlib.cli import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
