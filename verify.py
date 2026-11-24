"""Compare a restored file tree with a separately retained SHA-256 inventory."""

import hashlib
import json
import re
import stat
from pathlib import Path, PurePosixPath, PureWindowsPath


def load_baseline(path):
    document = json.loads(Path(path).read_text(encoding="utf-8"))
    entries = {}
    for item in document["files"]:
        name = item["path"]
        posix = PurePosixPath(name)
        if (not posix.parts or posix.is_absolute() or ".." in posix.parts
                or posix.as_posix() != name or "\\" in name
                or PureWindowsPath(name).drive or name in entries):
            raise ValueError(f"Invalid or repeated baseline path: {name!r}")
        if (type(item["bytes"]) is not int or item["bytes"] < 0
                or not re.fullmatch("[0-9a-f]{64}", item["sha256"])):
            raise ValueError(f"Invalid baseline fingerprint: {name}")
        entries[name] = {"bytes": item["bytes"], "sha256": item["sha256"]}
    if not entries:
        raise ValueError("The baseline must identify at least one file.")
    return document["snapshot"], entries


def fingerprint(path):
    digest = hashlib.sha256()
    byte_count = 0
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(65536), b""):
            digest.update(block)
            byte_count += len(block)
    return {"bytes": byte_count, "sha256": digest.hexdigest()}


def files_in(root):
    """Return regular files and unsupported entries, without following links."""
    def visit(directory):
        for entry in sorted(directory.iterdir()):
            info = entry.lstat()
            attributes = getattr(info, "st_file_attributes", 0)
            if stat.S_ISLNK(info.st_mode) or attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
                yield entry, False
            elif stat.S_ISDIR(info.st_mode):
                yield from visit(entry)
            else:
                yield entry, stat.S_ISREG(info.st_mode)

    yield from visit(root)


def verify(root, expected):
    """Record every expected and observed file. I/O failures abort the drill."""
    observed = {
        path.relative_to(root).as_posix(): fingerprint(path) if regular else None
        for path, regular in files_in(root)
    }
    results = []
    for name in sorted(expected.keys() | observed.keys()):
        before = expected.get(name)
        after = observed.get(name)
        if name not in observed:
            status = "MISSING"
        elif after is None:
            status = "UNSUPPORTED"
        elif before is None:
            status = "UNEXPECTED"
        elif before != after:
            status = "CHANGED"
        else:
            status = "MATCH"
        results.append({"path": name, "status": status, "expected": before, "observed": after})
    return results
