import subprocess
from pathlib import Path
from unittest.mock import Mock

import pytest

from app.tools.repository import (
    RepositoryCheckoutError,
    checkout_public_repository,
    validate_public_repository_url,
)


@pytest.mark.parametrize(
    "repository_url",
    [
        "https://github.com/example/project.git",
        "https://gitlab.com/group/subgroup/project",
        "https://bitbucket.org/example/project",
    ],
)
def test_validate_supported_public_repository_urls(repository_url):
    assert validate_public_repository_url(repository_url) == repository_url


@pytest.mark.parametrize(
    "repository_url",
    [
        "http://github.com/example/project",
        "https://user:password@github.com/example/project",
        "https://github.com:8443/example/project",
        "https://github.com/example/project?token=secret",
        "https://127.0.0.1/example/project",
        "https://github.com/example/../private",
    ],
)
def test_reject_unsafe_or_unsupported_repository_urls(repository_url):
    with pytest.raises(ValueError):
        validate_public_repository_url(repository_url)


def test_checkout_uses_shallow_clone_without_running_repository_code(tmp_path, monkeypatch):
    repository_url = "https://github.com/example/project.git"
    destination = tmp_path / "run-workspace"
    monkeypatch.setattr("app.tools.repository.shutil.which", lambda _: "/usr/bin/git")

    def fake_git_clone(command, **kwargs):
        staging = Path(command[-1])
        staging.mkdir(parents=True)
        (staging / ".git").mkdir()
        (staging / "README.md").write_text("checked out source", encoding="utf-8")
        return subprocess.CompletedProcess(command, 0, "", "")

    run_git = Mock(side_effect=fake_git_clone)
    monkeypatch.setattr("app.tools.repository.subprocess.run", run_git)

    cloned = checkout_public_repository(repository_url, destination)

    assert cloned is True
    assert (destination / "README.md").read_text(encoding="utf-8") == "checked out source"
    command = run_git.call_args.args[0]
    assert "clone" in command
    assert "--depth=1" in command
    assert "--no-recurse-submodules" in command
    assert run_git.call_args.kwargs["shell"] is False
    assert run_git.call_args.kwargs["env"]["GIT_TERMINAL_PROMPT"] == "0"


def test_failed_checkout_does_not_replace_existing_workspace(tmp_path, monkeypatch):
    repository_url = "https://github.com/example/project.git"
    destination = tmp_path / "run-workspace"
    destination.mkdir()
    existing_file = destination / "keep.txt"
    existing_file.write_text("preserve", encoding="utf-8")
    run_git = Mock()
    monkeypatch.setattr("app.tools.repository.shutil.which", lambda _: "/usr/bin/git")
    monkeypatch.setattr("app.tools.repository.subprocess.run", run_git)

    with pytest.raises(RepositoryCheckoutError, match="refusing to overwrite"):
        checkout_public_repository(repository_url, destination)

    run_git.assert_not_called()
    assert existing_file.read_text(encoding="utf-8") == "preserve"


def test_failed_git_clone_leaves_no_partial_workspace(tmp_path, monkeypatch):
    repository_url = "https://github.com/example/project.git"
    destination = tmp_path / "run-workspace"
    monkeypatch.setattr("app.tools.repository.shutil.which", lambda _: "/usr/bin/git")

    def failed_git_clone(command, **kwargs):
        Path(command[-1]).mkdir(parents=True)
        return subprocess.CompletedProcess(command, 128, "", "repository not found")

    monkeypatch.setattr("app.tools.repository.subprocess.run", failed_git_clone)

    with pytest.raises(RepositoryCheckoutError, match="checkout failed"):
        checkout_public_repository(repository_url, destination)

    assert not destination.exists()
