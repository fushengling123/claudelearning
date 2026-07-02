"""YAML 测试用例加载。"""
import yaml
from pathlib import Path


def load_yaml_cases(filepath: str) -> list[dict]:
    path = Path(filepath)
    if not path.is_absolute():
        path = Path.cwd() / path
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f) or []
