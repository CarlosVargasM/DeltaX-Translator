"""Inspect local model files without downloading or running inference."""
from pathlib import Path
from hashlib import sha256

def inspect_models(root, manifests, checksums=None):
    checksums = checksums or {}
    root = Path(root)
    result = {}
    for name, paths in manifests.items():
        missing = []
        corrupt = []
        for relative in paths:
            path = root / relative
            if not path.is_file() or path.stat().st_size == 0:
                missing.append(relative)
            elif relative in checksums:
                digest = sha256()
                with path.open('rb') as stream:
                    for block in iter(lambda: stream.read(1024 * 1024), b''):
                        digest.update(block)
                if digest.hexdigest() != checksums[relative].lower():
                    corrupt.append(relative)
        result[name] = {"available": not missing and not corrupt, "missing": missing, **({"corrupt": corrupt} if checksums else {})}
    return result

def require_files(paths, checksums=None):
    """Reject missing, empty or checksum-mismatched files before loading."""
    for value in paths:
        path = Path(value)
        expected = (checksums or {}).get(str(path))
        result = inspect_models(path.parent, {"model": [path.name]},
                                {path.name: expected} if expected else None)["model"]
        if not result["available"]:
            raise ValueError("Invalid local model file: " + str(path))
