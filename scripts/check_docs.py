#!/usr/bin/env python3
"""Kiểm các tệp Markdown của kho: khối mã đóng đủ, JSON đọc được, liên kết nội bộ có đích.

Liên kết http(s) không được kiểm và được đếm riêng ở dòng cuối.
"""
import json
import re
import subprocess
import sys
import unicodedata
from pathlib import Path
from urllib.parse import unquote

LINK = re.compile(r"\]\(<?([^)\s>]*)>?(?:\s+\"[^\"]*\")?\)")
HEADING = re.compile(r"^#{1,6}\s+(.*?)\s*#*\s*$")
FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})\s*([^\s`]*)")


def slug(title: str) -> str:
    """Neo của một tiêu đề theo cách GitHub sinh ra."""
    title = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", title)
    title = unicodedata.normalize("NFC", title).strip().lower()
    kept = "".join(c for c in title if c.isalnum() or c in "-_ " or unicodedata.combining(c))
    return kept.replace(" ", "-")


def scan(text: str):
    """Trả (dòng văn xuôi, khối mã, dòng mở khối chưa đóng)."""
    prose, blocks = [], []
    marker, lang, start, body = None, "", 0, []
    for number, line in enumerate(text.splitlines(), 1):
        found = FENCE.match(line)
        if marker is None:
            if found:
                marker, lang, start, body = found.group(1), found.group(2).lower(), number, []
            else:
                prose.append((number, line))
        elif found and found.group(1).startswith(marker) and not found.group(2):
            blocks.append((lang, start, "\n".join(body)))
            marker = None
        else:
            body.append(line)
    return prose, blocks, start if marker else None


def anchors(path: Path) -> set:
    seen, result = {}, set()
    for _, line in scan(path.read_text(encoding="utf-8"))[0]:
        found = HEADING.match(line)
        if found:
            base = slug(found.group(1))
            count = seen.get(base, 0)
            seen[base] = count + 1
            result.add(f"{base}-{count}" if count else base)
    return result


def check(path: Path, root: Path):
    errors, internal, external = [], 0, 0
    prose, blocks, unclosed = scan(path.read_text(encoding="utf-8"))
    if unclosed:
        errors.append((unclosed, "khối mã không đóng"))
    for lang, start, body in blocks:
        if lang == "json":
            try:
                json.loads(body)
            except ValueError as error:
                errors.append((start, f"khối json không đọc được: {error}"))
    for number, line in prose:
        for target in LINK.findall(re.sub(r"`[^`]*`", "", line)):
            if re.match(r"[a-z][a-z0-9+.-]*:", target, re.I):
                external += 1
                continue
            internal += 1
            name, _, fragment = target.partition("#")
            destination = (path.parent / unquote(name)).resolve() if name else path
            if not target or target == "#":
                errors.append((number, "liên kết rỗng"))
            elif not destination.is_relative_to(root) or not destination.exists():
                errors.append((number, f"không có tệp đích: {target}"))
            elif fragment and destination.suffix == ".md":
                if unicodedata.normalize("NFC", unquote(fragment)) not in anchors(destination):
                    errors.append((number, f"không có tiêu đề đích: {target}"))
    return errors, internal, external


def main() -> int:
    root = Path(__file__).resolve().parent.parent
    listed = subprocess.run(
        ["git", "-C", str(root), "ls-files", "-z", "*.md"], check=True, capture_output=True
    ).stdout.decode()
    files = [root / name for name in listed.split("\0") if name]
    if not files:
        print("không có tệp Markdown nào để kiểm")
        return 1
    failed = internal = external = 0
    for path in files:
        errors, inside, outside = check(path, root)
        internal, external, failed = internal + inside, external + outside, failed + len(errors)
        for number, message in errors:
            print(f"{path.relative_to(root)}:{number}: {message}")
    print(
        f"{len(files)} tệp · {internal} liên kết nội bộ đã kiểm · "
        f"{external} liên kết ngoài KHÔNG kiểm · {failed} lỗi"
    )
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
