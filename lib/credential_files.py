"""Shared private-file publication and account filename validation."""

import sys as _dc_sys; from pathlib import Path as _dc_Path
for _dc_p in _dc_Path(__file__).resolve().parents:
    if (_dc_p / '.datacore' / 'lib').is_dir():
        _dc_lib = str(_dc_p / '.datacore' / 'lib')
        if _dc_lib not in _dc_sys.path: _dc_sys.path.append(_dc_lib)
        break
import re
from pathlib import Path

from file_utils import atomic_write_text


def calendar_token_path(directory: Path, default: Path, account=None) -> Path:
    if account is None or account == "" or account == "default":
        return default
    if not isinstance(account, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.@-]{0,127}", account):
        raise ValueError("calendar account must be a single safe filename component")
    return directory / f"google_calendar_token_{account}.json"


def write_private_text(path: Path, content: str) -> None:
    """Publish only a completely written mode-0600 file."""
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    atomic_write_text(path, content)
