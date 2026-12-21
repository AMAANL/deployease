from pathlib import Path

import pytest

from app.root_dir import normalize_root_directory, resolve_safe_root_dir


def test_normalize_root_directory_valid() -> None:
    assert normalize_root_directory(None) == "/"
    assert normalize_root_directory("") == "/"
    assert normalize_root_directory("/") == "/"
    assert normalize_root_directory("sample-apps/node-express") == "sample-apps/node-express"
    assert normalize_root_directory("./apps/web/") == "apps/web"


@pytest.mark.parametrize(
    "bad",
    [
        "../../etc",
        "apps/../../etc",
        "/etc/passwd",
        "~/secret",
        "apps\\web",
        "../outside",
    ],
)
def test_normalize_root_directory_rejects_traversal(bad: str) -> None:
    with pytest.raises(ValueError):
        normalize_root_directory(bad)


def test_resolve_safe_root_dir_blocks_symlink_escape_and_missing(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    outside = tmp_path / "outside"
    outside.mkdir()

    # Symlink escaping repo
    escape_link = repo / "escape"
    escape_link.symlink_to(outside)

    with pytest.raises(ValueError, match="symlink"):
        resolve_safe_root_dir(repo, "escape")

    with pytest.raises(ValueError, match="not found"):
        resolve_safe_root_dir(repo, "does-not-exist")

    valid_sub = repo / "apps" / "api"
    valid_sub.mkdir(parents=True)
    assert resolve_safe_root_dir(repo, "apps/api") == valid_sub.resolve()
