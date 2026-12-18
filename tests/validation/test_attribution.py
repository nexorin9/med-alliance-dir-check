"""Task 17：归因折叠优先级与三类「判不了」清单。"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from alliance_dir.validation.attribution import (  # noqa: E402
    UNJUDGEABLE_KINDS, fold_attribution, unjudgeable_verdict,
)
from alliance_dir.validation.rules import Layer  # noqa: E402
from alliance_dir.validation.verdicts import (  # noqa: E402
    Verdict, CONFIDENCE_HIGH, CONFIDENCE_MEDIUM, CONFIDENCE_LOW,
)


def _v(layer, basis):
    return Verdict(layer=layer, basis=basis, raw_line=6, object_type="org", code="H1", suggested_action="改")


def test_单层命中高置信():
    folded = fold_attribution([_v(Layer.STRUCTURE, "R1")])
    assert folded.primary.layer == Layer.STRUCTURE
    assert folded.confidence == CONFIDENCE_HIGH


def test_多层命中折叠取最高优先级且保留次要():
    folded = fold_attribution([
        _v(Layer.BUSINESS, "R5"),
        _v(Layer.STRUCTURE, "R1"),
        _v(Layer.DICTIONARY, "R4"),
    ])
    assert folded.primary.layer == Layer.STRUCTURE
    assert folded.hit_layers == (Layer.STRUCTURE, Layer.DICTIONARY, Layer.BUSINESS)
    assert len(folded.secondary_basis) == 2
    assert folded.confidence == CONFIDENCE_MEDIUM


def test_含待人工判定强制低置信():
    v = _v(Layer.BUSINESS, "R5")
    v = Verdict(**{**v.__dict__, "needs_manual": True})
    folded = fold_attribution([v])
    assert folded.confidence == CONFIDENCE_LOW
    assert folded.primary.status == "待人工判定"


def test_三类判不了():
    assert len(UNJUDGEABLE_KINDS) == 3
    for kind in UNJUDGEABLE_KINDS:
        v = unjudgeable_verdict(kind, 6, "org", "H1")
        assert v.needs_manual and v.confidence == CONFIDENCE_LOW
        assert "不伪装成可判定" in v.basis


def test_顺序码判不了不编值():
    v = unjudgeable_verdict("顺序码应是多少", 6, "org", "H1")
    assert "不编造码值" in v.basis
