"""数据驱动装饰器。"""
import pytest
from core.data.yaml_loader import load_yaml_cases


def parametrize_from_yaml(filepath: str):
    cases = load_yaml_cases(filepath)
    ids = [c.get("name", f"case_{i}") for i, c in enumerate(cases)]
    return pytest.mark.parametrize("case", cases, ids=ids)
