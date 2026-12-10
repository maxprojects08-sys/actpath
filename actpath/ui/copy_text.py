"""Reviewed English-language intake and result copy."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


WIZARD_COPY: dict[str, Any] = json.loads(
    Path(__file__).with_name("wizard_copy.json").read_text(encoding="utf-8")
)
