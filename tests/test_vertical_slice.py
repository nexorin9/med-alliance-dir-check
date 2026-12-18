"""端到端竖切测试：真实形态导出件 → 带依据的判定 → 整改单落盘。"""

from __future__ import annotations

import csv
import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC = PROJECT_ROOT / "src"
if str(SRC) not in sys.path:  # 允许在未安装包的情况下直接跑 pytest
    sys.path.insert(0, str(SRC))

from alliance_dir.catalog.codes import OrgCodeFormatError, split_org_code  # noqa: E402
from alliance_dir.catalog.entities import ObjectType  # noqa: E402
from alliance_dir.catalog.loader import load_catalog  # noqa: E402
from alliance_dir.cli import run_once  # noqa: E402
from alliance_dir.validation.verdicts import VERDICT_COLUMNS  # noqa: E402

SAMPLES_DIR = PROJECT_ROOT / "tests" / "samples"


@pytest.fixture(scope="module")
def load_result():
    return load_catalog(SAMPLES_DIR)


@pytest.fixture(scope="module")
def verdicts_csv() -> Path:
    out_dir = PROJECT_ROOT / "tests" / "_tmp_out"
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / "verdicts.csv"
    assert run_once(SAMPLES_DIR, out) == 0
    return out


def test_机构码切分出区划段与顺序码():
    parts = split_org_code("H33010600012")
    assert parts.prefix == "H"
    assert parts.area_code == "330106"
    assert parts.sequence == "00012"


def test_机构码非法时报出错在第几位():
    with pytest.raises(OrgCodeFormatError) as excinfo:
        split_org_code("H3301060001X")
    assert excinfo.value.position == 12
    assert excinfo.value.actual == "X"


def test_合并单元格被展开且机构按代码去重(load_result):
    orgs = load_result.by_object_type(ObjectType.ORG)
    codes = [entry.code for entry in orgs]
    assert codes.count("H33010600012") == 1
    total = next(entry for entry in orgs if entry.code == "H33010600012")
    assert total.area_code == "330106"
    assert total.raw_line == 3


def test_gb18030_生僻字原文保留(load_result):
    names = {entry.name for entry in load_result.entries}
    assert "內分泌科" in names  # 繁体异体字
    assert "张𠮷" in names  # 4 字节 GB18030 字符


def test_脏行被记录而不是静默丢弃(load_result):
    reasons = " ".join(issue.reason for issue in load_result.issues)
    assert "空行" in reasons
    assert "缺少" in reasons
    assert all(issue.raw_line > 0 for issue in load_result.issues)


def test_整改单六列齐全且每行有层依据与报文行号(verdicts_csv):
    with verdicts_csv.open(encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    assert rows, "整改单不应为空"
    assert list(rows[0].keys()) == list(VERDICT_COLUMNS)
    for row in rows:
        assert row["layer"]
        assert row["basis"]
        assert row["raw_line"].isdigit()
        assert int(row["raw_line"]) > 0
        assert row["suggested_action"]


def test_首条判定带官方条款依据与报文行号(verdicts_csv):
    with verdicts_csv.open(encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    first = rows[0]
    assert first["layer"] == "结构层"
    assert "医保发〔2019〕55号附件 第一条" in first["basis"]
    assert first["raw_line"] == "6"
    assert first["code"] == "H3301060001X"


def test_区划错位判到业务层(verdicts_csv):
    with verdicts_csv.open(encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    business = [row for row in rows if row["layer"] == "业务层"]
    assert len(business) == 1
    assert business[0]["code"] == "H44030000021"
    assert "行政区划" not in business[0]["basis"]  # 依据写条款，不写字段名
    assert "省级不一致" in business[0]["suggested_action"]
