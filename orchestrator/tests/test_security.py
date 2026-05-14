import pytest

from app.github.git_ops import ensure_allowed_branch, ensure_allowed_file_path


def test_coder_cannot_modify_file_outside_demo_app() -> None:
    with pytest.raises(ValueError):
        ensure_allowed_file_path("app/main.py")


def test_coder_cannot_modify_env_file() -> None:
    with pytest.raises(ValueError):
        ensure_allowed_file_path(".env")


def test_branch_cannot_be_main() -> None:
    with pytest.raises(ValueError):
        ensure_allowed_branch("main")

