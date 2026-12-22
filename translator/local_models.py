"""Inspect local model files without downloading or running inference."""
from pathlib import Path

def inspect_models(root, manifests):
    root = Path(root)
    result = {}
    for name, paths in manifests.items():
        missing = []
        for relative in paths:
            path = root / relative
            if not path.is_file() or path.stat().st_size == 0:
                missing.append(relative)
        result[name] = {"available": not missing, "missing": missing}
    return result
