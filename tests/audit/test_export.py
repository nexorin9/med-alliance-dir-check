"""Task 38：整改单导出（CSV 九列 / Markdown 分节 / 只读性）。"""
from __future__ import annotations
import sys, csv
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "src") not in sys.path: sys.path.insert(0, str(ROOT / "src"))
from alliance_dir.validation.verdicts import Verdict, EXPORT_COLUMNS
from alliance_dir.validation.confusion import matrix_from_gold
from alliance_dir.audit.export import export_csv, export_markdown
from alliance_dir.workflow.ledger import Ledger, EventRow

V=Verdict(layer="结构层",basis="医保发〔2019〕55号附件 第一条",raw_line=6,object_type="org",
          code="H3301060001X",name="错码机构",suggested_action="核对机构码",needs_manual=False)

def test_csv九列齐全():
    p=ROOT/"tests"/"_tmp_export.csv"
    export_csv(p,[V])
    with p.open(encoding="utf-8-sig",newline="") as f: rows=list(csv.reader(f))
    assert rows[0]==list(EXPORT_COLUMNS) and len(rows[1])==9
    p.unlink(missing_ok=True)

def test_markdown分节齐全():
    p=ROOT/"tests"/"_tmp_export.md"
    v2=Verdict(layer="业务层",basis="R5",raw_line=7,object_type="org",code="H1",
               name="x",suggested_action="核对",needs_manual=True)
    export_markdown(p,[V,v2],ambiguities=[{"kind":"同名多码","key":"同名","raw_lines":[3,7]}])
    txt=p.read_text(encoding="utf-8")
    assert "汇总数字" in txt and "歧义清单" in txt and "待人工判定" in txt and "依据条款索引" in txt
    p.unlink(missing_ok=True)

def test_只读性():
    d=ROOT/"tests"/"_tmp_export_ledger.db"; d.unlink(missing_ok=True)
    led=Ledger(d); led.add_item("i1","org","H1",3,"结构层","条款","建议","待确认")
    before=led.content_hash()
    export_csv(ROOT/"tests"/"_tmp_ro.csv",[V])
    export_markdown(ROOT/"tests"/"_tmp_ro.md",[V])
    assert led.content_hash()==before
    led.close(); d.unlink(missing_ok=True)
    (ROOT/"tests"/"_tmp_ro.csv").unlink(missing_ok=True)
    (ROOT/"tests"/"_tmp_ro.md").unlink(missing_ok=True)
