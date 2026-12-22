"""Local technical diagnostics without recording conversation or credentials."""
import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path
import os
import re

def record_error(error, directory=None):
    folder = Path(directory) if directory is not None else Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "DeltaX-Translator"
    folder.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger("deltax.technical")
    logger.propagate = False
    logger.setLevel(logging.ERROR)
    handler = RotatingFileHandler(folder / "technical.log", maxBytes=262144, backupCount=2, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    try:
        logger.addHandler(handler)
        kind = re.sub(r"[^A-Za-z0-9_]", "", type(error).__name__)
        logger.error("Translation operation failed: %s", kind)
    finally:
        logger.removeHandler(handler)
        handler.close()
