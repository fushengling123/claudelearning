"""多环境配置加载器。优先级: CLI参数 > 环境变量 > YAML文件 > default.yaml"""
import os
import yaml
from pathlib import Path
from copy import deepcopy


def deep_merge(base: dict, override: dict) -> dict:
    result = deepcopy(base)
    for key, value in override.items():
        if key in result and isinstance(result[key], dict) and isinstance(value, dict):
            result[key] = deep_merge(result[key], value)
        else:
            result[key] = value
    return result


def load_config(config_dir: Path, env: str = "test") -> dict:
    default_file = config_dir / "default.yaml"
    env_file = config_dir / f"{env}.yaml"

    if not default_file.exists():
        raise FileNotFoundError(f"默认配置文件不存在: {default_file}")

    with open(default_file, "r", encoding="utf-8") as f:
        config = yaml.safe_load(f) or {}

    if env_file.exists():
        with open(env_file, "r", encoding="utf-8") as f:
            env_config = yaml.safe_load(f) or {}
        config = deep_merge(config, env_config)

    if os.getenv("TEST_BASE_URL"):
        config.setdefault("backend", {})["base_url"] = os.getenv("TEST_BASE_URL")
    if os.getenv("TEST_MYSQL_HOST"):
        config.setdefault("mysql", {})["host"] = os.getenv("TEST_MYSQL_HOST")

    return config
