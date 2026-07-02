"""HTTP 状态码 + 业务 code 断言。"""
from core.client.base import Response


def assert_status(resp: Response, expected: int):
    assert resp.status_code == expected, \
        f"预期 HTTP {expected}，实际 {resp.status_code}，msg: {resp.msg}"


def assert_code(resp: Response, expected: int):
    assert resp.code == expected, \
        f"预期 code={expected}，实际 code={resp.code}，msg: {resp.msg}"
