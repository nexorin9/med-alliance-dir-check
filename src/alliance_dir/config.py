"""环境变量配置面。

全部凭据与端点只从环境变量读取，源码内无硬编码密钥（spec.md §2、§9）。
字段名与 spec.md §2「凭据位」逐字一致。
"""

from __future__ import annotations

import os
from dataclasses import dataclass

__all__ = [
    "CREDENTIAL_ENV_NAMES",
    "Settings",
    "load_settings",
    "credential_status",
]

#: 凭据位环境变量名（与 spec.md §2 一致）
CREDENTIAL_ENV_NAMES: tuple[str, ...] = (
    "REGION_PLATFORM_BASE_URL",
    "REGION_PLATFORM_TOKEN",
    "CODE_DICT_BASE_URL",
    "CODE_DICT_TOKEN",
    "HIS_DB_DSN",
    "MODEL_BASE_URL",
    "MODEL_API_KEY",
    "MODEL_NAME",
    "MODEL_TIMEOUT",
)


@dataclass(frozen=True)
class Settings:
    """一次运行所需的全部外部配置。

    所有字段来自环境变量；缺省值为空串 / 安全默认，绝不内嵌真实凭据。
    """

    region_platform_base_url: str = ""
    region_platform_token: str = ""
    code_dict_base_url: str = ""
    code_dict_token: str = ""
    his_db_dsn: str = ""
    model_base_url: str = ""
    model_api_key: str = ""
    model_name: str = ""
    model_timeout: float = 30.0

    @property
    def region_configured(self) -> bool:
        return bool(self.region_platform_base_url and self.region_platform_token)

    @property
    def code_dict_configured(self) -> bool:
        return bool(self.code_dict_base_url and self.code_dict_token)

    @property
    def his_configured(self) -> bool:
        return bool(self.his_db_dsn)

    @property
    def model_configured(self) -> bool:
        return bool(self.model_base_url and self.model_api_key and self.model_name)


def load_settings(env: dict[str, str] | None = None) -> Settings:
    """从环境变量（或注入的 dict，便于测试）读取配置。"""
    source = os.environ if env is None else env

    def _float(name: str, default: float) -> float:
        raw = source.get(name, "")
        if not raw:
            return default
        try:
            return float(raw)
        except ValueError:
            return default

    return Settings(
        region_platform_base_url=source.get("REGION_PLATFORM_BASE_URL", ""),
        region_platform_token=source.get("REGION_PLATFORM_TOKEN", ""),
        code_dict_base_url=source.get("CODE_DICT_BASE_URL", ""),
        code_dict_token=source.get("CODE_DICT_TOKEN", ""),
        his_db_dsn=source.get("HIS_DB_DSN", ""),
        model_base_url=source.get("MODEL_BASE_URL", ""),
        model_api_key=source.get("MODEL_API_KEY", ""),
        model_name=source.get("MODEL_NAME", ""),
        model_timeout=_float("MODEL_TIMEOUT", 30.0),
    )


def credential_status(env: dict[str, str] | None = None) -> dict[str, bool]:
    """只返回每个凭据位是否配置，绝不返回取值（供 doctor 打印）。"""
    source = os.environ if env is None else env
    return {name: bool(source.get(name)) for name in CREDENTIAL_ENV_NAMES}
