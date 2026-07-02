"""JSONPath 断言。"""
from core.client.base import Response


def assert_jsonpath(resp: Response, path: str, expected=None, op: str = "eq"):
    actual = resp.jsonpath(path)

    if op == "exists":
        assert actual is not None, f"路径 {path} 不存在"
    elif op == "eq":
        assert actual == expected, f"路径 {path}: 预期 {expected}，实际 {actual}"
    elif op == "ne":
        assert actual != expected, f"路径 {path}: 不应等于 {expected}"
    elif op == "contains":
        assert expected in str(actual), \
            f"路径 {path}: 预期包含 '{expected}'，实际 '{actual}'"
    else:
        raise ValueError(f"不支持的断言操作: {op}")
