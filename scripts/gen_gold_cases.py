"""金标准夹具生成器（一次性落盘 60 例人工标注）。

重要：本脚本只负责把**人工逐条设计的标注**序列化为 JSON 文件，
``expected_verdict`` / ``expected_basis`` 全部人工判定，不由任何校验器产出。
脚本生成后 tests/gold/ 的 JSON 即为 truth，判定内核只能读取、不得回写。

30 正例（结构合法且应通过）+ 30 负样本（应判不出 / 应拒绝 / 应判错 /
字段缺失 / 口径冲突），负样本五类齐全。expected_verdict 取值域：
    通过 | 结构层 | 字典层 | 业务层 | 待人工判定
歧义 / 版本不可比 / 缺关键字段一律归「待人工判定」（拒判语义）。
标注人角色写在 ``source`` 字段。
"""

from __future__ import annotations

import json
from pathlib import Path

GOLD_DIR = Path(__file__).resolve().parents[1] / "tests" / "gold"

SOURCE = "信息科区域平台对接岗人工标注（双人复核，分歧第三方仲裁）"

BASIS_R1 = "医保发〔2019〕55号附件 第一条"
BASIS_R2 = "医保发〔2019〕55号附件 第二条"
BASIS_R4 = "domain/dictionaries/医保编码规则_ICD与药品.md §5（医保发〔2019〕55号）"
BASIS_R5 = "医保发〔2019〕55号附件 第一条第 2 部分"
BASIS_R6 = "医保发〔2019〕55号附件 第一条第 3 部分"
BASIS_R7 = "医保发〔2019〕55号附件 第七条"
BASIS_F1 = "spec.md §2 最小数据格式与字段要求（产品自有约束）"
BASIS_MANUAL = "spec.md §5 权威数据源与实体绑定（拒判语义）"

# 字典表：所有结构合法的机构码都放进字典，唯独「字典缺失」负样本不放。
DICT_CODES = {
    "H33010600012", "H33010200003", "H44030000021", "H11010100001", "H31010100009",
    "H51010000011", "H33010600018", "H33010600019", "H33010600020", "H33010600021",
    "H33010600022", "H33010600023", "H33010600024", "H33010600025", "H33010600026",
    "H33010600027", "H33010600028", "H33010600029", "H33010600030", "H33010600031",
    "H33010600032", "H00000000000",
}
KNOWN_PARENTS = {
    "H33010600012", "H33010200003", "H44030000021", "H33010600022", "H33010600023",
    "H33010600024", "H33010600025", "H33010600028", "H33010600029", "H33010600030",
    "H00000000000",
}

# (id, type, code, name, area_code, parent, status, expected, basis, note)
POSITIVES = [
    ("G001", "org", "H33010600012", "本院总院", "330106", None, "active", "通过", ""),
    ("G002", "org", "H33010200003", "成员单位甲医院", "330102", None, "active", "通过", ""),
    ("G003", "org", "H44030000021", "深圳成员医院", "440300", None, "active", "通过", ""),
    ("G004", "org", "H11010100001", "北京成员医院", "110101", None, "active", "通过", ""),
    ("G005", "org", "H31010100009", "上海成员医院", "310101", None, "active", "通过", ""),
    ("G006", "org", "H51010000011", "成都成员医院", "510100", None, "active", "通过", ""),
    ("G007", "org", "H33010600018", "本院分院区", "330106", None, "active", "通过", ""),
    ("G008", "org", "H33010600019", "本院康复院区", "330106", None, "active", "通过", ""),
    ("G009", "org", "H33010600020", "本院儿科院区", "330106", None, "active", "通过", ""),
    ("G010", "org", "H33010600021", "本院互联网医院", "330106", None, "active", "通过", ""),
    ("G011", "practitioner", "D330106000123", "王秀兰", None, "H33010600012", "active", "通过", ""),
    ("G012", "practitioner", "D330106000124", "李慕华", None, "H33010600012", "active", "通过", ""),
    ("G013", "practitioner", "N330106000125", "张护士", None, "H33010600012", "active", "通过", ""),
    ("G014", "practitioner", "Y330106000126", "陈药师", None, "H33010600012", "active", "通过", ""),
    ("G015", "practitioner", "D330102000127", "赵医师", None, "H33010200003", "active", "通过", ""),
    ("G016", "practitioner", "D440300000128", "周医师", None, "H44030000021", "active", "通过", ""),
    ("G017", "practitioner", "N330102000129", "吴护士", None, "H33010200003", "active", "通过", ""),
    ("G018", "practitioner", "Y440300000130", "郑药师", None, "H44030000021", "active", "通过", ""),
    ("G019", "dept", "KS330106001", "心血管内科", None, "H33010600012", "active", "通过", ""),
    ("G020", "dept", "KS330106002", "肿瘤放疗科", None, "H33010600012", "active", "通过", ""),
    ("G021", "dept", "KS330106003", "呼吸与危重症医学科", None, "H33010600012", "active", "通过", ""),
    ("G022", "dept", "KS330102001", "内分泌科", None, "H33010200003", "active", "通过", ""),
    ("G023", "dept", "KS330102002", "中医科", None, "H33010200003", "active", "通过", ""),
    ("G024", "dept", "KS440300001", "康复医学科", None, "H44030000021", "active", "通过", ""),
    ("G025", "org", "H33010600022", "停用院区（历史留存）", "330106", None, "inactive", "通过", ""),
    ("G026", "org", "H33010600023", "撤销诊所（历史留存）", "330106", None, "revoked", "通过", ""),
    ("G027", "practitioner", "D330106000131", "退休返聘医师", None, "H33010600012", "inactive", "通过", ""),
    ("G028", "org", "H33010600024", "院区二", "330106", None, "active", "通过", ""),
    ("G029", "dept", "KS330106004", "骨科", None, "H33010600012", "active", "通过", ""),
    ("G030", "org", "H33010600026", "院区三", "330106", None, "active", "通过", ""),
]

# 结构非法（6）：位段/字符集错误，结构层优先命中
NEG_STRUCTURE = [
    ("G031", "org", "H3301060001X", "成员单位乙医院", "330106", None, "active", "结构层", BASIS_R1, "第 12 位应为数字，实际 X"),
    ("G032", "org", "H3301060001", "短码机构", "330106", None, "active", "结构层", BASIS_R1, "长度 11 位"),
    ("G033", "org", "H330106000123", "长码机构", "330106", None, "active", "结构层", BASIS_R1, "长度 13 位"),
    ("G034", "org", "X33010600012", "错前缀机构", "330106", None, "active", "结构层", BASIS_R1, "首位不是 H"),
    ("G035", "practitioner", "D33010600012", "短码医师", None, "H33010600012", "active", "结构层", BASIS_R2, "医师码 12 位"),
    ("G036", "practitioner", "Z330106000123", "错前缀人员", None, "H33010600012", "active", "结构层", BASIS_R2, "未知人别前缀"),
]
# 字典缺失（6）：结构合法但码不在字典，字典层命中（先验结构通过）
NEG_DICT = [
    ("G037", "org", "H99999999999", "字典外机构甲", "999999", None, "active", "字典层", BASIS_R4, "码不在官方字典"),
    ("G038", "org", "H88888888888", "字典外机构乙", "888888", None, "active", "字典层", BASIS_R4, "码不在官方字典"),
    ("G039", "org", "H77777777777", "字典外机构丙", "777777", None, "active", "字典层", BASIS_R4, "码不在官方字典"),
    ("G040", "org", "H44444444444", "字典外机构己", "444444", None, "active", "字典层", BASIS_R4, "码不在官方字典"),
    ("G041", "org", "H66666666666", "字典外机构丁", "666666", None, "active", "字典层", BASIS_R4, "码不在官方字典"),
    ("G042", "org", "H55555555555", "字典外机构戊", "555555", None, "active", "字典层", BASIS_R4, "码不在官方字典"),
]
# 区划错位（6）：结构合法 + 在字典中，area_code 与机构码区划段真实不一致
NEG_AREA = [
    ("G043", "org", "H33010600012", "省级错位机构", "440300", None, "active", "业务层", BASIS_R5, "省级不一致"),
    ("G044", "org", "H33010600018", "市级错位机构", "330202", None, "active", "业务层", BASIS_R5, "市级不一致"),
    ("G045", "org", "H33010600019", "市级错位机构二", "330202", None, "active", "业务层", BASIS_R5, "市级不一致"),
    ("G046", "org", "H44030000021", "跨省错位机构", "330106", None, "active", "业务层", BASIS_R5, "省级不一致"),
    ("G047", "org", "H33010600020", "错区机构乙", "510100", None, "active", "业务层", BASIS_R5, "省级不一致"),
    ("G048", "org", "H33010600021", "错区机构丙", "330402", None, "active", "业务层", BASIS_R5, "市级不一致"),
]
# 引用缺失（4）：父节点不存在或已停用（父节点在 KNOWN_PARENTS 中但状态非 active 由 ctx 提供）
NEG_REF = [
    ("G049", "dept", "KS330106099", "孤儿科室", None, "H99999999999", "active", "业务层", BASIS_R7, "父节点缺失"),
    ("G050", "practitioner", "D330106000199", "孤儿人员", None, "H99999999999", "active", "业务层", BASIS_R7, "父节点缺失"),
    ("G051", "dept", "KS330106098", "挂停用机构的科室", None, "H33010600025", "active", "业务层", BASIS_R7, "父节点已停用"),
    ("G052", "practitioner", "D330106000198", "挂停用机构的人员", None, "H33010600025", "active", "业务层", BASIS_R7, "父节点已停用"),
]
# 字段缺失 / 口径冲突 / 拒判（8）
NEG_MISC = [
    ("G053", "org", "", "缺码机构", "330106", None, "active", "结构层", BASIS_F1, "缺机构代码"),
    ("G054", "org", "H33010600027", "", "330106", None, "active", "结构层", BASIS_F1, "缺机构名称"),
    ("G055", "org", "H33010600028", "缺区划机构", "", None, "active", "待人工判定", BASIS_MANUAL, "缺 area_code 拒判"),
    ("G056", "org", "H33010600029", "同名机构甲", "330106", None, "active", "待人工判定", BASIS_MANUAL, "同名多码歧义"),
    ("G057", "org", "H33010600030", "同名机构乙", "330106", None, "active", "待人工判定", BASIS_MANUAL, "同名多码歧义"),
    ("G058", "org", "H33010600031", "版本不可比机构", "330106", None, "active", "待人工判定", BASIS_MANUAL, "版本语义不可比"),
    ("G059", "org", "H33010600032", "顺序码冲突机构", "330106", None, "active", "业务层", BASIS_R6, "同区划顺序码冲突"),
    ("G060", "org", "H33010600026", "缺生效日期机构", "330106", None, "active", "待人工判定", BASIS_MANUAL, "version/effective_date 缺失拒判"),
]

# 父节点状态表：默认 active，以下为已停用/撤销
PARENT_STATUS = {
    "H33010600012": "active", "H33010200003": "active", "H44030000021": "active",
    "H33010600022": "active", "H33010600023": "inactive", "H33010600024": "active",
    "H33010600025": "inactive", "H33010600028": "active", "H33010600029": "active",
    "H33010600030": "active", "H00000000000": "active",
}
# 版本不可比：两侧版本语义/生效日期缺失
VERSION_UNCOMPARABLE = {"G058", "G060"}


def _entry(case_id: str, object_type: str, code: str, name: str, area_code: str | None,
           parent_code: str | None, status: str, effective_date: str = "2026-11-22",
           version: str = "v2026.11.22") -> dict:
    return {
        "object_type": object_type, "code": code, "name": name, "parent_code": parent_code,
        "status": status, "org_level": "4" if object_type == "org" else None,
        "area_code": area_code, "version": version, "effective_date": effective_date,
        "raw_line": int(case_id[1:3]) + 3,
    }


def _case(row: tuple) -> dict:
    if len(row) == 9:  # 正例：无显式 basis 字段
        (cid, otype, code, name, area, parent, status, verdict, note) = row
        _basis = ""
    else:  # 负例：带 basis
        (cid, otype, code, name, area, parent, status, verdict, _basis, note) = row
    entry = _entry(cid, otype, code, name, area, parent, status)
    if cid in VERSION_UNCOMPARABLE:
        entry["effective_date"] = ""
    all_entries: list[dict] = []
    if cid == "G059":  # 顺序码冲突：同区划同顺序码两条
        all_entries = [
            _entry("G059", "org", "H33010600032", "顺序码冲突机构", "330106", None, "active"),
            _entry("G059B", "org", "H33010600032", "顺序码冲突机构-重复", "330106", None, "active"),
        ]
    elif cid in ("G056", "G057"):  # 同名多码歧义：两侧各一个同名不同码
        entry["name"] = "同名机构"
        all_entries = [
            _entry(cid, "org", entry["code"], "同名机构", "330106", None, "active"),
            _entry(cid + "B", "org", "H33010600040", "同名机构", "330106", None, "active"),
        ]
    return {
        "case_id": cid,
        "input": {
            "entry": entry,
            "dictionary_codes": sorted(DICT_CODES),
            "known_parents": sorted(KNOWN_PARENTS),
            "parent_status": PARENT_STATUS,
            "all_entries": all_entries,
        },
        "expected_verdict": verdict,
        "expected_basis": _basis,
        "is_negative": verdict != "通过",
        "note": note,
        "source": SOURCE,
    }


def main() -> None:
    GOLD_DIR.mkdir(parents=True, exist_ok=True)
    all_cases = POSITIVES + NEG_STRUCTURE + NEG_DICT + NEG_AREA + NEG_REF + NEG_MISC
    assert len(all_cases) == 60, f"应有 60 例，实际 {len(all_cases)}"
    assert sum(1 for c in all_cases if c[7] != "通过") == 30, "应有 30 负样本"
    for row in all_cases:
        case = _case(row)
        (GOLD_DIR / f"{row[0]}.json").write_text(
            json.dumps(case, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
    print(f"已生成 {len(all_cases)} 例金标准夹具到 {GOLD_DIR}（30 正 + 30 负）")


if __name__ == "__main__":
    main()
