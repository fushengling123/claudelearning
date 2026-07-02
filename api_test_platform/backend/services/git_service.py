"""Git 操作服务 — clone, pull。"""
import subprocess
import os


def git_clone(url: str, branch: str, target_dir: str) -> tuple:
    """Clone 仓库到 target_dir。返回 (成功, 输出)。"""
    if os.path.exists(os.path.join(target_dir, ".git")):
        return True, "already cloned"
    result = subprocess.run(
        ["git", "clone", "-b", branch, url, target_dir],
        capture_output=True, text=True, timeout=120,
    )
    return result.returncode == 0, result.stdout + result.stderr


def git_pull(target_dir: str) -> tuple:
    """Pull 最新代码。返回 (成功, 输出)。"""
    result = subprocess.run(
        ["git", "pull", "origin"],
        capture_output=True, text=True, timeout=60, cwd=target_dir,
    )
    return result.returncode == 0, result.stdout + result.stderr
