"""Wilson score intervals for the k/n results ActPath publishes.

The 95% Wilson score interval is the range of true success rates that are consistent with seeing
k successes in n cases. It stays inside 0-100% and is informative even at 0/n or n/n, where the
plain "k/n +- 1.96 standard errors" interval collapses to a single point.

Usage: ``python -m actpath.stats 30/30 808/808 0/17`` prints each result with its interval.
"""

from __future__ import annotations

import math
import re
import sys

Z_95 = 1.959963984540054  # two-sided 95% standard normal quantile

INTERVAL_NOTE = (
    "95% CI: Wilson score interval, the range of true rates consistent with the observed k/n. "
    "The case sets are small and were chosen by us (most were written by us), so an interval describes "
    "uncertainty on cases like these only, not accuracy on real-world systems."
)


def wilson_interval(successes: int, total: int, z: float = Z_95) -> tuple[float, float]:
    """Return the (low, high) Wilson score interval as proportions in [0, 1]."""
    if total <= 0:
        raise ValueError("total must be positive")
    if not 0 <= successes <= total:
        raise ValueError("successes must be between 0 and total")
    p = successes / total
    z2 = z * z
    denominator = 1 + z2 / total
    centre = (p + z2 / (2 * total)) / denominator
    half = z * math.sqrt(p * (1 - p) / total + z2 / (4 * total * total)) / denominator
    low = 0.0 if successes == 0 else max(0.0, centre - half)
    high = 1.0 if successes == total else min(1.0, centre + half)
    return low, high


def _percent(value: float) -> str:
    text = f"{100 * value:.1f}"
    return text[:-2] if text in {"0.0", "100.0"} else text


def format_ci(successes: int, total: int) -> str:
    """``95% CI 88.6–100%`` for 30/30."""
    low, high = wilson_interval(successes, total)
    return f"95% CI {_percent(low)}–{_percent(high)}%"


def with_ci(successes: int, total: int) -> str:
    """``30/30 (95% CI 88.6–100%)``."""
    return f"{successes}/{total} ({format_ci(successes, total)})"


def prudence(correct: int, wrong: int, asked: int) -> dict[str, int | float]:
    """Answers given without asking, split into correct and wrong, plus how often a question came instead.

    ``precision`` is correct / (correct + wrong): of the answers given without asking a question, the
    share that is right. ``asked`` cases are not counted as wrong: the tool says it cannot decide yet.
    """
    answered = correct + wrong
    if answered <= 0:
        raise ValueError("no answers given without asking")
    low, high = wilson_interval(correct, answered)
    return {"answered_without_asking": answered, "correct": correct, "wrong": wrong, "asked": asked,
            "precision": correct / answered, "ci_low": low, "ci_high": high}


def format_prudence(correct: int, wrong: int, asked: int, answered_label: str = "without asking",
                    asked_label: str = "asked") -> str:
    """``answered 8 without asking, 7/8 correct, precision 87.5% (95% CI 52.9–97.8%); asked 22 times; wrong 1``."""
    answered = correct + wrong
    precision = _percent(correct / answered) if answered else "n/a"
    return (f"answered {answered} {answered_label}, {correct}/{answered} correct, precision {precision}% "
            f"({format_ci(correct, answered)}); {asked_label} {asked} times; wrong {wrong}")


def main(argv: list[str]) -> int:
    if not argv:
        print(__doc__)
        return 2
    for item in argv:
        match = re.fullmatch(r"(\d+)/(\d+)", item.strip())
        if not match:
            print(f"not a k/n value: {item!r}", file=sys.stderr)
            return 2
        print(with_ci(int(match.group(1)), int(match.group(2))))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
