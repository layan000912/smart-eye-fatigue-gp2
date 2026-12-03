import os
import sys
from pathlib import Path

_ENV_PATH = (
    Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "SmartEyeFatigue" / ".env"
    if getattr(sys, "frozen", False)
    else Path(__file__).resolve().parent.parent / ".env"
)
_loaded = False


def load_env() -> None:
    global _loaded
    if _loaded:
        return
    _loaded = True
    if not _ENV_PATH.exists():
        return
    for line in _ENV_PATH.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key:
            os.environ.setdefault(key, value)


def save_env_values(values: dict[str, str]) -> None:
    """Persist local configuration without overwriting unrelated .env entries."""
    load_env()
    current = {}
    lines = []
    if _ENV_PATH.exists():
        lines = _ENV_PATH.read_text(encoding="utf-8").splitlines()
    replacements = {str(k): str(v) for k, v in values.items()}
    for key, value in replacements.items():
        if "\n" in value or "\r" in value:
            raise ValueError(f"Invalid newline in {key}")
    output = []
    written = set()
    for line in lines:
        stripped = line.strip()
        if stripped and not stripped.startswith("#") and "=" in stripped:
            key = stripped.partition("=")[0].strip()
            if key in replacements:
                output.append(f"{key}={replacements[key]}")
                written.add(key)
                continue
        output.append(line)
    for key, value in replacements.items():
        if key not in written:
            output.append(f"{key}={value}")
    _ENV_PATH.parent.mkdir(parents=True, exist_ok=True)
    _ENV_PATH.write_text("\n".join(output).rstrip() + "\n", encoding="utf-8")
    for key, value in replacements.items():
        os.environ[key] = value
