import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from urllib.parse import unquote, urlsplit


_PUBLIC_GIT_HOSTS = {"bitbucket.org", "github.com", "gitlab.com"}
_REPOSITORY_TIMEOUT_SECONDS = 90


class RepositoryCheckoutError(RuntimeError):
    pass


def validate_public_repository_url(repository_url: str | None) -> str | None:
    if repository_url is None or not repository_url.strip():
        return None

    value = repository_url.strip()
    try:
        parsed = urlsplit(value)
        port = parsed.port
    except ValueError as exc:
        raise ValueError("Enter a public HTTPS repository URL from GitHub, GitLab, or Bitbucket.") from exc

    if (
        parsed.scheme != "https"
        or parsed.hostname not in _PUBLIC_GIT_HOSTS
        or parsed.username is not None
        or parsed.password is not None
        or port not in {None, 443}
        or parsed.query
        or parsed.fragment
        or any(character.isspace() or ord(character) < 32 for character in value)
    ):
        raise ValueError("Enter a public HTTPS repository URL from GitHub, GitLab, or Bitbucket.")

    path_parts = [unquote(part) for part in parsed.path.strip("/").split("/") if part]
    minimum_parts = 2
    if any(part in {".", ".."} for part in path_parts):
        raise ValueError("Repository URL paths cannot contain traversal segments.")
    if len(path_parts) < minimum_parts:
        raise ValueError("Repository URL must include an owner or group and repository name.")
    if parsed.hostname in {"github.com", "bitbucket.org"} and len(path_parts) != 2:
        raise ValueError("Repository URL must identify one repository.")

    return value


def checkout_public_repository(
    repository_url: str | None,
    workspace: Path,
) -> bool:
    try:
        validated_url = validate_public_repository_url(repository_url)
    except ValueError as exc:
        raise RepositoryCheckoutError(str(exc)) from exc
    if validated_url is None:
        return False
    if workspace.is_symlink():
        raise RepositoryCheckoutError("The run workspace cannot be a symbolic link.")

    destination = workspace.resolve()
    if destination.exists():
        if not destination.is_dir():
            raise RepositoryCheckoutError("The run workspace path is not a directory.")
        if (destination / ".git").is_dir():
            return False
        if any(destination.iterdir()):
            raise RepositoryCheckoutError(
                "The run workspace is not empty and has no Git checkout; refusing to overwrite files."
            )

    git_path = shutil.which("git")
    if not git_path:
        raise RepositoryCheckoutError("Git is unavailable on this server; repository was not checked out.")

    destination.parent.mkdir(parents=True, exist_ok=True)
    environment = {
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_LFS_SKIP_SMUDGE": "1",
        "GIT_TERMINAL_PROMPT": "0",
        "HOME": tempfile.gettempdir(),
        "PATH": os.defpath,
    }
    command = [
        git_path,
        "-c",
        "core.hooksPath=/dev/null",
        "-c",
        "http.followRedirects=false",
        "-c",
        "protocol.ext.allow=never",
        "-c",
        "protocol.file.allow=never",
        "clone",
        "--depth=1",
        "--quiet",
        "--no-tags",
        "--no-recurse-submodules",
        "--",
        validated_url,
    ]

    try:
        with tempfile.TemporaryDirectory(
            dir=destination.parent,
            prefix=f".{destination.name}-checkout-",
        ) as temporary_directory:
            staging = Path(temporary_directory) / "repository"
            result = subprocess.run(
                [*command, str(staging)],
                capture_output=True,
                text=True,
                timeout=_REPOSITORY_TIMEOUT_SECONDS,
                check=False,
                env=environment,
                shell=False,
            )
            if result.returncode != 0:
                raise RepositoryCheckoutError(
                    f"Public repository checkout failed (git exit code {result.returncode})."
                )
            if not (staging / ".git").is_dir():
                raise RepositoryCheckoutError("Git did not create a valid repository checkout.")

            if destination.exists():
                if destination.is_symlink():
                    raise RepositoryCheckoutError("The run workspace cannot be a symbolic link.")
                if (destination / ".git").is_dir():
                    return False
                if any(destination.iterdir()):
                    raise RepositoryCheckoutError(
                        "The run workspace became non-empty during checkout; refusing to overwrite files."
                    )
                destination.rmdir()
            os.replace(staging, destination)
    except subprocess.TimeoutExpired as exc:
        raise RepositoryCheckoutError(
            "Public repository checkout timed out; no repository code was executed."
        ) from exc
    except FileNotFoundError as exc:
        raise RepositoryCheckoutError(
            "Git became unavailable during checkout; repository was not checked out."
        ) from exc

    return True
