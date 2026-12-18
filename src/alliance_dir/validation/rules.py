"""判定规则表。

每条规则必须带**依据（文件 + 文号 + 条款）**与**判定算子**；没有外部条款
依据的规则显式标明「经验推断」，不与硬规则混在一起（spec.md §3）。
"""

from __future__ import annotations

from dataclasses import dataclass

__all__ = ["Layer", "Rule", "RULES", "LAYER_PRIORITY", "rule_basis", "rule_by_id", "all_rule_ids"]


class Layer:
    """判定层。"""

    STRUCTURE = "结构层"
    DICTIONARY = "字典层"
    BUSINESS = "业务层"
    VERSION = "版本层"


#: 归因折叠优先级：结构层 > 字典层 > 业务层 > 版本层（spec.md、task 17）
LAYER_PRIORITY: tuple[str, ...] = (
    Layer.STRUCTURE,
    Layer.DICTIONARY,
    Layer.BUSINESS,
    Layer.VERSION,
)


@dataclass(frozen=True)
class Rule:
    rule_id: str
    title: str
    layer: str
    basis: str
    operator: str
    decidability: str
    source_file: str = ""
    has_external_basis: bool = True


_BASIS_ORG = "医保发〔2019〕55号附件 第一条（机构码 12 位 = H + 6 位行政区划 + 5 位顺序码）"
_BASIS_AREA = "医保发〔2019〕55号附件 第一条第 2 部分（GB/T 2260 省 2 + 市 2 + 县 2）"
_BASIS_SEQ = "医保发〔2019〕55号附件 第一条第 3 部分（同区划顺序码唯一）"
_BASIS_PERSON = "医保发〔2019〕55号附件 第二/三/五条（医师 D+6+6、护士 N+6+6、药师 Y+6+6）"
_BASIS_SYSTEM = "医保发〔2019〕55号附件 第六/七条（系统单位 S+6+2+3、系统工作人员 E+6+2+4）"
_BASIS_DICT = "domain/dictionaries/医保编码规则_ICD与药品.md §5（医保发〔2019〕55号：字典表外置可更新）"
_BASIS_REF = "医保发〔2019〕55号附件 第七条（人员挂机构/科室引用完整）"
_BASIS_VERSION = "互联互通标准化成熟度测评：注册/更新/查询三服务分离，两侧为带时点副本"

RULES: dict[str, Rule] = {
    "R1": Rule("R1", "机构码 12 位结构校验", Layer.STRUCTURE, _BASIS_ORG,
               "正则 ^H\\d{11}$ + 位段切分 1/6/5", "可判定",
               "domain/corpus/dictionary/code_rules_15_…15项编码标准.docx"),
    "R2": Rule("R2", "医师/护士/药师码结构校验", Layer.STRUCTURE, _BASIS_PERSON,
               "^D\\d{12}$ / ^N\\d{12}$ / ^Y\\d{12}$ + 位段切分", "可判定",
               "domain/corpus/dictionary/code_rules_15_…15项编码标准.docx"),
    "R3": Rule("R3", "系统单位码/系统工作人员码结构校验", Layer.STRUCTURE, _BASIS_SYSTEM,
               "^S\\d{11}$ / ^E\\d{12}$ + 第 8-9 位类别码段", "可判定（类别码字典外置）",
               "domain/corpus/dictionary/code_rules_15_…15项编码标准.docx"),
    "R4": Rule("R4", "字典映射：码必须存在于官方字典库", Layer.DICTIONARY, _BASIS_DICT,
               "集合成员判定 code ∈ 字典增量表", "可判定",
               "domain/dictionaries/医保编码规则_ICD与药品.md"),
    "R5": Rule("R5", "机构码行政区划段与登记地一致", Layer.BUSINESS, _BASIS_AREA,
               "机构码区划段市级位 == 登记地 area_code 市级位", "可判定（缺 area_code 则拒判）",
               "domain/corpus/dictionary/code_rules_15_…15项编码标准.docx"),
    "R6": Rule("R6", "顺序码在同市级行政区内唯一", Layer.BUSINESS, _BASIS_SEQ,
               "groupby(区划 6 位 + 顺序码 5 位) 计数 > 1 → 冲突", "可判定（不编造建议码值）",
               "domain/corpus/dictionary/code_rules_15_…15项编码标准.docx"),
    "R7": Rule("R7", "引用完整性：科室挂机构、人员挂机构/科室", Layer.BUSINESS, _BASIS_REF,
               "parent_code 外键完整性 + 父节点启停位检查", "可判定",
               "domain/corpus/dictionary/code_rules_15_…15项编码标准.docx"),
    "R8": Rule("R8", "目录版本对齐：版本差 vs 值不一致", Layer.VERSION, _BASIS_VERSION,
               "version/effective_date 双侧齐备且语义可比才进入值比对", "部分可判定（平台语义未公开→待人工判定）",
               ""),
    "R9": Rule("R9", "停用/撤销的机构与人员仍作为有效目录项", Layer.BUSINESS,
               "经验推断（domain/ 资产层未覆盖机构停用口径）", "本院状态位 + 平台 status 联合判定",
               "可判定但无外部依据，进待确认清单", "", False),
    "F1": Rule("F1", "必填字段缺失", Layer.STRUCTURE,
               "数据格式规范 spec.md §2「最小数据格式与字段要求」（产品自有约束，无外部条款依据）",
               "必填字段非空断言", "可判定（依据为产品格式规范，非医保条款）", "", False),
}


def rule_basis(rule_id: str) -> str:
    """取规则的依据文本（写入判定结果的 basis 列）。"""
    return RULES[rule_id].basis


def rule_by_id(rule_id: str) -> Rule:
    return RULES[rule_id]


def all_rule_ids() -> tuple[str, ...]:
    return tuple(RULES.keys())
