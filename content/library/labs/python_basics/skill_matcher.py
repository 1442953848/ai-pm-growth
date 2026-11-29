"""Small deterministic skill-coverage examples for the Python lab."""

from __future__ import annotations


class MatchResult(dict):
    """Dictionary result that also supports attribute access for beginners."""

    def __getattr__(self, name: str):
        try:
            return self[name]
        except KeyError as exc:
            raise AttributeError(name) from exc


def _normalized(values: set[str]) -> dict[str, str]:
    return {
        item.strip().casefold(): item.strip().upper()
        for item in values
        if item.strip()
    }


def match(required: set[str], evidenced: set[str]) -> MatchResult:
    required_clean = _normalized(required)
    evidenced_clean = _normalized(evidenced)
    matched = sorted(set(required_clean) & set(evidenced_clean))
    missing = sorted(set(required_clean) - set(evidenced_clean))
    coverage = len(matched) / len(required_clean) if required_clean else 0.0
    return MatchResult(
        {
            "matched": [required_clean[item] for item in matched],
            "missing": [required_clean[item] for item in missing],
            "coverage": round(coverage, 3),
        }
    )
