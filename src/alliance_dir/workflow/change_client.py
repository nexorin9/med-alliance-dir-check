"""变更提交客户端（Task 35）：POST /open/v1/directory/changes + 退避重投。

Bearer $REGION_PLATFORM_TOKEN + Idempotency-Key 头；429/5xx/超时指数退避
3 次（基数 2、带抖动），401/403 不重试并报凭据无效；提交失败留在「待确认」
并记录重试次数，不静默改数据。
"""

from __future__ import annotations

import random
import time
from dataclasses import dataclass

from ..config import load_settings
from .state import State

__all__ = ["SubmitOutcome", "ChangeClient", "MAX_RETRIES"]

MAX_RETRIES = 3


@dataclass(frozen=True)
class SubmitOutcome:
    accepted: bool
    state: str
    change_request_id: str = ""
    receipt_no: str = ""
    retries: int = 0
    error_code: str = ""


class ChangeClient:
    """变更提交客户端。

    ``client`` 可注入（测试替身），产品代码默认 httpx 直连真实端点。
    """

    def __init__(self, base_url: str = "", token: str = "", client: object | None = None) -> None:
        settings = load_settings()
        self.base_url = base_url or settings.region_platform_base_url
        self.token = token or settings.region_platform_token
        self.client = client

    def submit(self, request: dict) -> SubmitOutcome:
        if not (self.base_url and self.token):
            return SubmitOutcome(False, State.PENDING, error_code="INVALID_CREDENTIAL")
        if self.client is None:
            import httpx
            self.client = httpx.Client(timeout=10.0)
        url = self.base_url.rstrip("/") + "/open/v1/directory/changes"
        headers = {
            "Authorization": f"Bearer {self.token}",
            **request.get("headers", {}),
        }
        body = request.get("body", {})
        for attempt in range(MAX_RETRIES):
            try:
                response = self.client.post(url, headers=headers, json=body, timeout=10.0)  # type: ignore[attr-defined]
            except (TimeoutError, ConnectionError):
                if attempt < MAX_RETRIES - 1:
                    time.sleep(0.01 * (2 ** attempt) + random.random() * 0.005)
                    continue
                return SubmitOutcome(False, State.PENDING, retries=attempt + 1, error_code="TIMEOUT")
            status = response.status_code  # type: ignore[attr-defined]
            if status in (401, 403):
                return SubmitOutcome(False, State.PENDING, retries=0, error_code="INVALID_CREDENTIAL")
            if status == 429 or 500 <= status < 600:
                if attempt < MAX_RETRIES - 1:
                    time.sleep(0.01 * (2 ** attempt) + random.random() * 0.005)
                    continue
                return SubmitOutcome(False, State.PENDING, retries=attempt + 1, error_code=f"HTTP_{status}")
            if 200 <= status < 300:
                payload = response.json()  # type: ignore[attr-defined]
                return SubmitOutcome(
                    True, State.SUBMITTED,
                    change_request_id=str(payload.get("change_request_id", "")),
                    receipt_no=str(payload.get("receipt_no", "")),
                    retries=attempt,
                )
            return SubmitOutcome(False, State.PENDING, retries=attempt, error_code=f"HTTP_{status}")
        return SubmitOutcome(False, State.PENDING, retries=MAX_RETRIES, error_code="RETRIES_EXHAUSTED")
