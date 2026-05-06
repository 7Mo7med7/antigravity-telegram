
import os
from pathlib import Path

def get_home_dir() -> Path:
    """Safely get the home directory, with environment fallbacks."""
    try:
        return Path.home()
    except RuntimeError:
        # Fallback for environments with missing HOME/USERPROFILE (common in MCP/Docker)
        home = os.environ.get("USERPROFILE") or os.environ.get("HOME") or os.path.expanduser("~")
        return Path(home)
