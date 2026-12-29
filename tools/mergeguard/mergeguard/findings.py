"""The Finding record produced by every rule."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field

SEVERITIES = ["critical", "high", "medium", "low", "info"]
CONFIDENCES = ["high", "medium", "low"]


@dataclass
class Location:
    file: str
    line: int
    side: str = "target"   # "base" when the line only exists before the change


@dataclass
class Finding:
    rule_id: str
    severity: str
    title: str
    explanation: str
    changed: Location
    affected: Location
    suggested_fix: str
    confidence: str
    kind: str = "potential_risk"          # or "confirmed_error"
    evidence: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return asdict(self)


def sort_key(f: Finding):
    return (SEVERITIES.index(f.severity), f.kind != "confirmed_error",
            CONFIDENCES.index(f.confidence), f.rule_id, f.affected.file, f.affected.line)
