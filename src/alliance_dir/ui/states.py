"""主屏三态（加载 / 空 / 错）的文案、错误分类与动效约束。

界面不允许出现空白面板：每种非就绪状态都必须说清「现在怎么了」和
「下一步点哪里」。文案集中在本文件，便于自检逐条断言不为空。

动效只在三处：按钮按下位移 1px、面板进出 240ms、轨迹步进 320ms。
提供全局降级开关，关掉后时长归零；自检断言使用处不超过三处。
"""

from __future__ import annotations

from dataclasses import dataclass

__all__ = [
    "STATE_READY",
    "STATE_LOADING",
    "STATE_EMPTY",
    "STATE_ERROR",
    "STATES",
    "StateCopy",
    "LOADING_COPY",
    "EMPTY_COPY",
    "error_copy",
    "loading_copy",
    "KNOWN_ERROR_LAYERS",
    "ERROR_CATEGORIES",
    "error_copy_for",
    "ANIMATION_SLOTS",
    "ANIMATION_TOKENS",
    "animations_enabled",
    "set_animations_enabled",
    "animation_duration",
    "max_animations",
]


#: 动效只用三处（Task 42）：按钮按下位移 1px、面板进出 240ms、轨迹步进 320ms
ANIMATION_SLOTS: tuple[str, ...] = (
    "按钮按下位移 1px",
    "面板进出 240ms",
    "轨迹步进 320ms",
)

#: 动效落点 → 令牌键（真值只在 design-system/tokens.json）
ANIMATION_TOKENS: dict[str, str] = {
    "按钮按下位移 1px": "motion.press-shift",
    "面板进出 240ms": "motion.dur-3",
    "轨迹步进 320ms": "motion.dur-4",
}

#: 降级开关：关掉后 :func:`animation_duration` 一律返回 0
_ANIMATIONS_ENABLED = True


def animations_enabled() -> bool:
    """动效是否开启。"""
    return _ANIMATIONS_ENABLED


def set_animations_enabled(enabled: bool) -> None:
    """动效降级开关（关掉后所有动效时长归零）。"""
    global _ANIMATIONS_ENABLED
    _ANIMATIONS_ENABLED = bool(enabled)


def animation_duration(slot: str, tokens: dict[str, str] | None = None) -> int:
    """取某处动效时长（毫秒）。降级时返回 0。

    ``motion.press-shift`` 是位移令牌（1px），按令牌层的 120ms 按钮时长处理；
    其余按 ``NNNms`` 解析。调用方可注入令牌表，未注入时现读令牌真源。
    """
    if not _ANIMATIONS_ENABLED:
        return 0
    if slot not in ANIMATION_TOKENS:
        raise ValueError(f"未登记的动效落点：{slot}")
    if tokens is None:
        from . import theme

        tokens = theme.load_tokens()
    token_name = ANIMATION_TOKENS[slot]
    value = tokens[token_name]
    if value.endswith("ms"):
        return int(value[:-2])
    # 位移令牌没有时长语义，回落到按钮令牌的最短档
    return int(tokens["motion.dur-1"][:-2])


def max_animations() -> int:
    """动效使用处上限（≤3，供自检断言）。"""
    return len(ANIMATION_SLOTS)


#: 就绪：表格里有数据
STATE_READY = "ready"
#: 加载中：正在取某一层
STATE_LOADING = "loading"
#: 空态：本轮没有差异
STATE_EMPTY = "empty"
#: 错态：某一层取数失败
STATE_ERROR = "error"

#: 全部状态名
STATES: tuple[str, ...] = (STATE_READY, STATE_LOADING, STATE_EMPTY, STATE_ERROR)


@dataclass(frozen=True)
class StateCopy:
    """一段状态文案：标题 + 说明 + 下一步动作。"""

    title: str
    detail: str
    action: str


#: 加载态文案（进度文案由调用方按当前取数层覆盖）
LOADING_COPY = StateCopy(
    title="正在取数",
    detail="正在拉取目录并逐条比对，完成后差异会直接列在左侧表格里。",
    action="这一步通常在一分半钟以内，可继续处理手头的事。",
)

#: 空态文案：不给空白页，给下一步动作
EMPTY_COPY = StateCopy(
    title="本轮没有差异",
    detail="本院目录与区域目录逐条比对后，没有发现可判定的问题。",
    action="导出整改单留档，或点右上角「拉今日目录」再拉一次。",
)

#: 错态会点名的层
KNOWN_ERROR_LAYERS: tuple[str, ...] = (
    "区域目录",
    "本院目录",
    "官方编码字典",
    "模型编排",
    "变更提交",
)

#: 错误分类：按层归类，四类失败分别给出处理建议
ERROR_CATEGORIES: dict[str, tuple[str, str]] = {
    "取数失败": (
        "检查目录接口 / 投递目录是否可达、凭据是否有效；其余已取到的层照常出判定。",
        "区域平台目录、本院导出件",
    ),
    "字典失败": (
        "官方编码字典服务恢复后重试本层；未取到的码值一律标「字典层未校验」，不判非法。",
        "官方编码字典",
    ),
    "模型失败": (
        "模型端点不可达时走固定三层校验，所有结论标「待人工判定」；端点恢复后重试归因。",
        "模型编排",
    ),
    "提交失败": (
        "差异项留在「待确认」；退避重投 3 次，401/403 直接检查凭据，不重试。",
        "变更提交",
    ),
}


def loading_copy(layer: str | None = None) -> StateCopy:
    """加载态文案：点名当前正在取哪一层。"""
    if not layer:
        return LOADING_COPY
    return StateCopy(
        title=f"正在取「{layer}」",
        detail=f"正在拉取并比对{layer}，完成后差异会直接列在左侧表格里。",
        action=LOADING_COPY.action,
    )


def error_copy(layer: str) -> StateCopy:
    """错态文案：必须说清**哪一层**失败、其余层怎么办。"""
    return StateCopy(
        title=f"{layer}这一层取数失败",
        detail=f"本轮跳过了「{layer}」，其余已取到的层照常给出判定。",
        action="按状态条里的失败原因处理后重试本层；未取到的层不会出结论。",
    )


def error_copy_for(kind: str, layer: str | None = None) -> StateCopy:
    """按错误分类给文案（四类分开报，不给空白面板）。"""
    try:
        advice, default_layer = ERROR_CATEGORIES[kind]
    except KeyError as exc:
        raise ValueError(f"未登记的错误分类：{kind}") from exc
    target = layer or default_layer
    return StateCopy(
        title=f"{kind}：{target}",
        detail=f"本轮「{target}」没有拿到结果，其余已取到的层照常给出判定。",
        action=advice,
    )
