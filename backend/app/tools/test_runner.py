import shlex
import subprocess
import time
import os
import shutil
from pathlib import Path
from app.core.config import settings

SANDBOX_EXECUTION_BLOCKED_EXIT_CODE = 125

_RUNTIME_IMAGES = {
    "python": "codelith-sandbox-python:3.13",
    "node": "codelith-sandbox-node:22",
}
_RUNTIME_ALIASES = {
    "py": "python",
    "python3": "python",
    "javascript": "node",
    "js": "node",
    "node.js": "node",
    "typescript": "node",
    "ts": "node",
    "react": "node",
    "vite": "node",
    "next.js": "node",
}


class TestRunner:
    def run(
        self,
        command: str,
        workspace: Path,
        timeout_seconds: int = 120,
        language: str = "python",
    ):
        started = time.monotonic()
        try:
            workspace.mkdir(parents=True, exist_ok=True)
            argv = shlex.split(command)
            if not argv:
                return 0, "No test command configured.", "", 0
            sandbox_mode = settings.sandbox_mode.lower()
            if sandbox_mode == "docker":
                normalized_language = language.strip().lower()
                runtime = _RUNTIME_ALIASES.get(
                    normalized_language, normalized_language
                )
                if normalized_language.startswith(("python", "py ")):
                    runtime = "python"
                elif normalized_language.startswith(
                    ("javascript", "node", "typescript", "react", "vite", "next")
                ):
                    runtime = "node"
                if runtime not in _RUNTIME_IMAGES:
                    duration_ms = int((time.monotonic() - started) * 1000)
                    return (
                        SANDBOX_EXECUTION_BLOCKED_EXIT_CODE,
                        "",
                        f"Sandbox runtime is not supported for language '{language}'.",
                        duration_ms,
                    )

                docker_path = shutil.which("docker")
                if not docker_path:
                    duration_ms = int((time.monotonic() - started) * 1000)
                    return (
                        SANDBOX_EXECUTION_BLOCKED_EXIT_CODE,
                        "",
                        "Docker sandbox is unavailable; the test command was not run.",
                        duration_ms,
                    )

                docker_command = [
                    docker_path,
                    "run",
                    "--rm",
                    "--init",
                    "--pull=never",
                    "--network",
                    "none",
                    "--memory",
                    "512m",
                    "--cpus",
                    "1",
                    "--pids-limit",
                    "128",
                    "--read-only",
                    "--cap-drop",
                    "ALL",
                    "--security-opt",
                    "no-new-privileges",
                    "--user",
                    f"{os.getuid()}:{os.getgid()}",
                    "--tmpfs",
                    "/tmp:rw,noexec,nosuid,size=64m",
                    "-v",
                    f"{workspace.resolve()}:/workspace",
                    "-w",
                    "/workspace",
                    "-e",
                    "HOME=/tmp",
                    "-e",
                    "PYTHONDONTWRITEBYTECODE=1",
                    _RUNTIME_IMAGES[runtime],
                    "sh",
                    "-lc",
                    command,
                ]
                result = subprocess.run(
                    docker_command,
                    capture_output=True,
                    text=True,
                    timeout=timeout_seconds,
                    check=False,
                    shell=False,
                )
            elif sandbox_mode == "host":
                result = subprocess.run(
                    argv,
                    cwd=workspace,
                    capture_output=True,
                    text=True,
                    timeout=timeout_seconds,
                    check=False,
                    env=os.environ.copy(),
                    shell=False,
                )
            else:
                duration_ms = int((time.monotonic() - started) * 1000)
                return (
                    SANDBOX_EXECUTION_BLOCKED_EXIT_CODE,
                    "",
                    f"Test execution is disabled (SANDBOX_MODE={sandbox_mode}); the command was not run.",
                    duration_ms,
                )
            duration_ms = int((time.monotonic() - started) * 1000)
            return result.returncode, result.stdout, result.stderr, duration_ms
        except subprocess.TimeoutExpired:
            duration_ms = int((time.monotonic() - started) * 1000)
            return 124, "", "Test command timed out.", duration_ms
        except FileNotFoundError as exc:
            duration_ms = int((time.monotonic() - started) * 1000)
            return 127, "", str(exc), duration_ms
        except ValueError as exc:
            duration_ms = int((time.monotonic() - started) * 1000)
            return 2, "", f"Invalid test command: {exc}", duration_ms
        except OSError as exc:
            duration_ms = int((time.monotonic() - started) * 1000)
            return 126, "", f"Test execution could not start: {exc}", duration_ms
