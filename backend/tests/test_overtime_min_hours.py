"""批次二 #15：加班最短時數門檻（0.5 小時）。"""
from datetime import datetime, timezone
from unittest.mock import patch

import app.schemas.request as request_schemas


async def _login(client, email, password):
    res = await client.post("/auth/login", json={"email": email, "password": password})
    return res.json()["token"]


async def test_half_hour_boundary_returns_201(client):
    token = await _login(client, "employee@demo.com", "Employee123!")
    res = await client.post(
        "/overtime-requests",
        headers={"Authorization": f"Bearer {token}"},
        json={"start_time": "2026-01-10T18:00:00+08:00", "end_time": "2026-01-10T18:30:00+08:00", "reason": "加班"},
    )
    assert res.status_code == 201
    assert float(res.json()["request"]["hours"]) == 0.5


def test_below_half_hour_rejected_with_dedicated_code():
    """半小時對齊後，兩個相異時刻的最小間隔本就是 0.5 小時，故直接對齊檢查與
    hours>=0.5 檢查在正常輸入下互為多餘防線；這裡繞過對齊檢查單獨驗證這條規則本身。
    """
    start = datetime(2026, 1, 10, 18, 0, tzinfo=timezone.utc)
    end = datetime(2026, 1, 10, 18, 12, tzinfo=timezone.utc)  # 12 分鐘，< 0.5 小時

    with patch.object(request_schemas, "_is_half_hour_aligned", return_value=True):
        try:
            request_schemas.parse_create_overtime_request(
                {"start_time": start, "end_time": end, "reason": "加班"}
            )
            assert False, "應拋出 AppError"
        except Exception as exc:  # noqa: BLE001
            assert getattr(exc, "code", None) == "OVERTIME_TOO_SHORT"
            assert exc.status_code == 400
