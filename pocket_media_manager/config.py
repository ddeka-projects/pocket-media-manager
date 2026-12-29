"""Validated local configuration with literal Windows paths."""

from dataclasses import dataclass
from pathlib import Path
from typing import Mapping
from urllib.parse import urlsplit

from .env import load_env

REPOSITORY = Path(__file__).resolve().parents[1]
PREFIX = "POCKET_MEDIA_MANAGER_"
DEFAULT_SUPPORTED_EXTENSIONS = frozenset({".mp4", ".mkv", ".mov", ".avi", ".webm", ".ts"})
DATA_ROOT = REPOSITORY / "data"


@dataclass(frozen=True, slots=True)
class Settings:
    media_root: Path
    # Required, so a test or script can never open the real database by default.
    data_root: Path
    host: str = "0.0.0.0"
    port: int = 8787
    public_base_url: str = "http://127.0.0.1:8787"
    # Relative folders are inside the media root; absolute ones can be anywhere.
    stream_folders: tuple[Path, ...] = (Path("_stream"),)
    supported_extensions: frozenset[str] = DEFAULT_SUPPORTED_EXTENSIONS
    mpv_path: str = "mpv"

    def __post_init__(self) -> None:
        object.__setattr__(self, "media_root", Path(self.media_root).resolve())
        object.__setattr__(self, "data_root", Path(self.data_root).resolve())
        folders = tuple((self.media_root / folder).resolve() for folder in self.stream_folders)
        object.__setattr__(self, "stream_folders", folders)
        object.__setattr__(self, "supported_extensions", frozenset(self.supported_extensions))

    @property
    def database_file(self) -> Path:
        return self.data_root / "pocket-media.sqlite3"


def _overlaps(first: Path, second: Path) -> bool:
    return first.is_relative_to(second) or second.is_relative_to(first)


def _load_stream_folders(raw: str, media_root: Path) -> tuple[Path, ...]:
    """Validate the list without requiring each folder to exist: a drive may be disconnected."""
    name = "POCKET_MEDIA_MANAGER_STREAM_FOLDER"
    folders: list[Path] = []
    for item in (part.strip() for part in raw.split("|")):
        if not item:
            continue
        entry = Path(item.replace("\\", "/"))
        folder = (media_root / entry).resolve()
        if not entry.is_absolute() and not folder.is_relative_to(media_root):
            raise ValueError(
                f"{name}: use a full path for a folder outside the media directory: {item}"
            )
        if not folder.name:
            raise ValueError(f"{name}: choose a folder, not a whole drive: {item}")
        if media_root.is_relative_to(folder):
            raise ValueError(f"{name}: a folder cannot contain the media directory: {item}")
        if _overlaps(folder, REPOSITORY):
            raise ValueError(f"{name}: keep Stream folders and the repository separate: {item}")
        for other in folders:
            if _overlaps(folder, other):
                raise ValueError(f"{name}: folders cannot overlap: {other} and {folder}")
            if folder.name.casefold() == other.name.casefold():
                raise ValueError(f"{name}: folder names must be different: {other} and {folder}")
        folders.append(folder)
    if not folders:
        raise ValueError(f"{name} must list at least one folder.")
    return tuple(folders)


def load_settings(
    env_file: Path | None = None, *, environ: Mapping[str, str] | None = None
) -> Settings:
    values = load_env(REPOSITORY / ".env" if env_file is None else Path(env_file), environ=environ)

    def value(name: str, default: str = "") -> str:
        return values.get(PREFIX + name, default).strip()

    raw_root = value("MEDIA_ROOT")
    if not raw_root:
        raise ValueError(
            "Set POCKET_MEDIA_MANAGER_MEDIA_ROOT to your existing absolute media directory."
        )
    root = Path(raw_root).expanduser()
    if not root.is_absolute():
        raise ValueError("POCKET_MEDIA_MANAGER_MEDIA_ROOT must be an absolute path.")
    root = root.resolve()
    if not root.is_dir():
        raise ValueError(f"POCKET_MEDIA_MANAGER_MEDIA_ROOT is not an available directory: {root}")
    if _overlaps(root, REPOSITORY):
        raise ValueError("Keep the media directory and repository in separate directories.")
    host = value("HOST", "0.0.0.0")
    if not host or any(character.isspace() or character in "/\\?#@" for character in host):
        raise ValueError("POCKET_MEDIA_MANAGER_HOST must be a host name or IP address.")
    try:
        port = int(value("PORT", "8787"))
    except ValueError as error:
        raise ValueError(
            "POCKET_MEDIA_MANAGER_PORT must be an integer between 1 and 65535."
        ) from error
    if not 1 <= port <= 65535:
        raise ValueError("POCKET_MEDIA_MANAGER_PORT must be between 1 and 65535.")
    public_url = value("PUBLIC_BASE_URL", f"http://127.0.0.1:{port}").rstrip("/")
    try:
        parsed = urlsplit(public_url)
        valid_url = (
            parsed.scheme in {"http", "https"}
            and parsed.hostname
            and parsed.port != 0
            and not parsed.username
            and not parsed.password
            and parsed.path in {"", "/"}
            and not parsed.query
            and not parsed.fragment
        )
    except ValueError:
        valid_url = False
    if not valid_url:
        raise ValueError(
            "POCKET_MEDIA_MANAGER_PUBLIC_BASE_URL must be an http(s) origin without a path."
        )
    stream_folders = _load_stream_folders(value("STREAM_FOLDER", "_stream"), root)
    raw_extensions = value("SUPPORTED_EXTENSIONS", ",".join(sorted(DEFAULT_SUPPORTED_EXTENSIONS)))
    extensions = frozenset(
        "." + item.strip().lower().lstrip(".") for item in raw_extensions.split(",") if item.strip()
    )
    if not extensions or any(not extension[1:].isalnum() for extension in extensions):
        raise ValueError(
            "POCKET_MEDIA_MANAGER_SUPPORTED_EXTENSIONS must list extensions such as .mp4,.mkv."
        )
    return Settings(
        root,
        DATA_ROOT,
        host,
        port,
        public_url,
        stream_folders,
        extensions,
        value("MPV_PATH", "mpv") or "mpv",
    )
