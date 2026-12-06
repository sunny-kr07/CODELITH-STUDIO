import subprocess
from unittest.mock import Mock

from app.core.config import settings
from app.tools.test_runner import SANDBOX_EXECUTION_BLOCKED_EXIT_CODE, TestRunner


def test_docker_mode_fails_closed_when_docker_is_unavailable(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "sandbox_mode", "docker")
    monkeypatch.setattr("app.tools.test_runner.shutil.which", lambda _: None)
    run_command = Mock(
        side_effect=AssertionError("test command must not run on the host")
    )
    monkeypatch.setattr("app.tools.test_runner.subprocess.run", run_command)

    exit_code, stdout, stderr, _ = TestRunner().run("pytest", tmp_path)

    assert exit_code == SANDBOX_EXECUTION_BLOCKED_EXIT_CODE
    assert stdout == ""
    assert "was not run" in stderr
    run_command.assert_not_called()


def test_docker_mode_uses_restricted_container_options(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "sandbox_mode", "docker")
    monkeypatch.setattr(
        "app.tools.test_runner.shutil.which", lambda _: "/usr/bin/docker"
    )
    run_command = Mock(
        return_value=subprocess.CompletedProcess([], 0, "passed", ""),
    )
    monkeypatch.setattr("app.tools.test_runner.subprocess.run", run_command)

    exit_code, stdout, stderr, _ = TestRunner().run("pytest", tmp_path)

    assert (exit_code, stdout, stderr) == (0, "passed", "")
    command = run_command.call_args.args[0]
    assert "--network" in command
    assert "--read-only" in command
    assert "--cap-drop" in command
    assert "--pids-limit" in command
    assert "--pull=never" in command
    assert "codelith-sandbox-python:3.13" in command
    assert run_command.call_args.kwargs["shell"] is False


def test_docker_mode_selects_node_image_for_typescript(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "sandbox_mode", "docker")
    monkeypatch.setattr("app.tools.test_runner.shutil.which", lambda _: "/usr/bin/docker")
    run_command = Mock(
        return_value=subprocess.CompletedProcess([], 0, "passed", ""),
    )
    monkeypatch.setattr("app.tools.test_runner.subprocess.run", run_command)

    exit_code, stdout, stderr, _ = TestRunner().run(
        "node --test", tmp_path, language="TypeScript"
    )

    assert (exit_code, stdout, stderr) == (0, "passed", "")
    assert "codelith-sandbox-node:22" in run_command.call_args.args[0]
    assert "--pull=never" in run_command.call_args.args[0]


def test_docker_mode_blocks_unsupported_runtime_without_launching_container(
    tmp_path, monkeypatch
):
    monkeypatch.setattr(settings, "sandbox_mode", "docker")
    monkeypatch.setattr("app.tools.test_runner.shutil.which", lambda _: "/usr/bin/docker")
    run_command = Mock(side_effect=AssertionError("unsupported runtime must not run"))
    monkeypatch.setattr("app.tools.test_runner.subprocess.run", run_command)

    exit_code, stdout, stderr, _ = TestRunner().run(
        "make test", tmp_path, language="Fortran"
    )

    assert exit_code == SANDBOX_EXECUTION_BLOCKED_EXIT_CODE
    assert stdout == ""
    assert "not supported" in stderr
    run_command.assert_not_called()


def test_invalid_test_command_is_reported_without_starting_process(
    tmp_path, monkeypatch
):
    monkeypatch.setattr(settings, "sandbox_mode", "host")
    run_command = Mock(side_effect=AssertionError("invalid input must not run"))
    monkeypatch.setattr("app.tools.test_runner.subprocess.run", run_command)

    exit_code, stdout, stderr, _ = TestRunner().run("pytest '", tmp_path)

    assert exit_code == 2
    assert stdout == ""
    assert "Invalid test command" in stderr
    run_command.assert_not_called()
