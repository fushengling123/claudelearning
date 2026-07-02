"""自定义断言扩展。"""
import re
import math


def assert_match(actual: str, pattern: str):
    assert re.search(pattern, actual), \
        f"预期匹配模式 '{pattern}'，实际: '{actual}'"


def assert_close(actual: float, expected: float, tolerance: float = 0.01):
    assert math.isclose(actual, expected, rel_tol=tolerance), \
        f"预期 {expected} (容差 {tolerance})，实际 {actual}"


def assert_list_contains(items: list, expected_item: dict, key: str = "id"):
    ids = [item.get(key) for item in items]
    assert expected_item.get(key) in ids, \
        f"列表中未找到 {key}={expected_item.get(key)}"


def assert_list_not_empty(items: list):
    assert items and len(items) > 0, "预期列表非空"
