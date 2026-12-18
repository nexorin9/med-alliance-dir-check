#!/usr/bin/env python3
"""生成院内目录导出件样例（可重跑，产物字节稳定）。

样例刻意保留院内导出件的真实毛病，让核查链路在真实形态上跑：

* xlsx：两行表头 + 合并单元格（机构代码与机构属性跨科室行合并）、缺码行、
  缺名行、缺登记地区划行、停用行；
* csv：GB18030 编码，含繁体异体字科室名与 4 字节生僻字人员姓名、脏行、空行。

用法::

    python scripts/make_sample_export.py
"""

from __future__ import annotations

from pathlib import Path

SAMPLES_DIR = Path(__file__).resolve().parents[1] / "tests" / "samples"

XLSX_NAME = "医联体目录导出_20261122.xlsx"
CSV_NAME = "科室与人员目录导出_20261122.csv"

HEADER_ROW = [
    "医疗机构代码",
    "医疗机构名称",
    "科室代码",
    "科室名称",
    "行政区划代码",
    "机构层级",
    "状态",
    "目录版本",
    "生效日期",
]

#: (机构码, 机构名, 科室码, 科室名, 区划码, 层级, 状态)
ROWS = [
    ("H33010600012", "本院总院", "KS330106001", "心血管内科", "330106", "4", "有效"),
    (None, None, "KS330106002", "肿瘤放疗科", None, None, None),
    ("H33010200003", "成员单位甲医院", "KS330102001", "内分泌科", "330102", "4", "有效"),
    ("H3301060001X", "成员单位乙医院", "KS330106003", "呼吸与危重症医学科", "330106", "4", "有效"),
    ("H44030000021", "成员单位丙医院", "KS440300001", "康复医学科", "330106", "4", "有效"),
    (None, "缺码成员单位", None, None, "330106", "4", "有效"),
    ("H33010600014", None, None, None, "330106", "4", "有效"),
    ("H33010600015", "成员单位丁医院", None, None, None, "4", "有效"),
    ("H33010600016", "成员单位戊医院", None, None, "330106", "4", "停用"),
]

VERSION = "v2026.11.22"
EFFECTIVE_DATE = "2026-11-22"

#: 科室与人员导出件（GB18030）：繁体异体字科室名 + 4 字节生僻字人员姓名
CSV_ROWS = [
    ["科室代码", "科室名称", "人员代码", "人员姓名", "所属机构代码", "状态", "目录版本", "生效日期"],
    ["KS330102002", "內分泌科", "", "", "H33010200003", "有效", VERSION, EFFECTIVE_DATE],
    ["KS330102003", "中医科", "", "", "H33010200003", "有效", VERSION, EFFECTIVE_DATE],
    ["", "", "D330106000123", "王秀兰", "H33010600012", "有效", VERSION, EFFECTIVE_DATE],
    ["", "", "D330106000124", "张𠮷", "H33010600012", "有效", VERSION, EFFECTIVE_DATE],
    ["", "", "D330102000125", "李慕华", "H33010200003", "有效", VERSION, EFFECTIVE_DATE],
    ["", "", "", "陈建国", "H33010200003", "有效", VERSION, EFFECTIVE_DATE],
    ["", "", "", "", "", "", "", ""],
]


def build_xlsx(path: Path) -> None:
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font

    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "医联体目录"

    # 第一行：分组标题（横向合并）
    sheet.cell(row=1, column=1, value="机构标识信息")
    sheet.merge_cells(start_row=1, start_column=1, end_row=1, end_column=4)
    sheet.cell(row=1, column=5, value="登记与目录信息")
    sheet.merge_cells(start_row=1, start_column=5, end_row=1, end_column=9)
    for column in range(1, 10):
        cell = sheet.cell(row=1, column=column)
        cell.font = Font(bold=True)
        cell.alignment = Alignment(horizontal="center")

    # 第二行：字段名
    for column, title in enumerate(HEADER_ROW, start=1):
        sheet.cell(row=2, column=column, value=title)

    for offset, row in enumerate(ROWS):
        excel_row = 3 + offset
        org_code, org_name, dept_code, dept_name, area, level, status = row
        values = [org_code, org_name, dept_code, dept_name, area, level, status, VERSION, EFFECTIVE_DATE]
        for column, value in enumerate(values, start=1):
            if value is not None:
                sheet.cell(row=excel_row, column=column, value=value)

    # 第 3、4 行同属「本院总院」：机构代码与机构属性跨行合并
    for column in (1, 2, 5, 6, 7, 8, 9):
        sheet.merge_cells(start_row=3, start_column=column, end_row=4, end_column=column)

    # 第二张表：填报说明（没有可识别表头，读取时整表跳过）
    notes = workbook.create_sheet("填报说明")
    notes["A1"] = "说明：本表为区域平台导出的院内目录样例，字段含义见表头行。"
    notes["A2"] = "填报：本院信息科；生效日期以目录版本对应日期为准。"
    notes["A3"] = "注：机构代码跨科室行合并展示，导出时需展开后再入库。"

    path.parent.mkdir(parents=True, exist_ok=True)
    workbook.save(path)


def build_csv(path: Path) -> None:
    import csv

    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="gb18030", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerows(CSV_ROWS)


def main() -> int:
    xlsx_path = SAMPLES_DIR / XLSX_NAME
    csv_path = SAMPLES_DIR / CSV_NAME
    build_xlsx(xlsx_path)
    build_csv(csv_path)
    print(f"已生成 {xlsx_path}")
    print(f"已生成 {csv_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
