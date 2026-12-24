#!/usr/bin/env python3
"""Kiểm các tệp Markdown của kho: khối mã đóng đủ, JSON đọc được, liên kết nội bộ có đích.

Đích phải là tệp git đang theo dõi. Liên kết http(s) không được kiểm và được đếm riêng ở
dòng cuối. Dạng liên kết mà bộ kiểm không đọc được thì báo lỗi, không bỏ qua.
"""
import json
import os
import re
import subprocess
import sys
import unicodedata
from pathlib import Path
from urllib.parse import unquote

# Đích trong <…> được chứa dấu cách; đích trần được chứa một tầng ngoặc cân.
DESTINATION = r"(?:<([^<>]*)>|((?:[^\s()<>]|\([^\s()]*\))*))"
TITLE = r"(?:\s+(?:\"[^\"]*\"|'[^']*'|\([^()]*\)))?"
INLINE = re.compile(r"\]\(\s*" + DESTINATION + TITLE + r"\s*\)")
DEFINITION = re.compile(r"^ {0,3}\[([^\]]+)\]:\s*" + DESTINATION + TITLE + r"\s*$")
REFERENCE = re.compile(r"\[([^\[\]]+)\]\[([^\[\]]*)\]")
HTML = re.compile(r"\b(?:href|src)\s*=\s*(?:\"([^\"]*)\"|'([^']*)')", re.I)
# Dấu hiệu "chỗ này là liên kết", dùng để đếm chỗ các mẫu trên không đọc được.
INLINE_SIGN = re.compile(r"\]\(")
HTML_SIGN = re.compile(r"<[a-z][^>]*\b(?:href|src)\s*=", re.I)

HEADING = re.compile(r"^ {0,3}#{1,6}\s+(.*?)\s*#*\s*$")
SETEXT = re.compile(r"^ {0,3}(?:=+|-+)\s*$")
# Thụt lề bao nhiêu cũng nhận, vì khối mã có thể nằm trong mục danh sách. Phần sau dấu
# huyền không được chứa dấu huyền: "```x```" là mã trong dòng, không phải khối.
FENCE = re.compile(r"^\s*(?:>\s*)*(?:(`{3,})([^`]*)|(~{3,})(.*))$")


def slug(title: str) -> str:
    """Neo của một tiêu đề theo cách GitHub sinh ra."""
    title = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", title)
    # Dấu nhấn _…_ không vào neo; dấu gạch dưới giữa từ (session_id) và trong mã thì giữ.
    pieces = re.split(r"(`[^`]*`)", title)
    title = "".join(
        piece if piece.startswith("`") else re.sub(r"(?<!\w)(_{1,2})(\S(?:.*?\S)?)\1(?!\w)", r"\2", piece)
        for piece in pieces
    )
    title = unicodedata.normalize("NFC", title).strip().lower()
    kept = "".join(c for c in title if c.isalnum() or c in "-_ " or unicodedata.combining(c))
    return kept.replace(" ", "-")


def scan(text: str):
    """Trả (dòng văn xuôi, khối mã, dòng mở khối chưa đóng)."""
    prose, blocks = [], []
    marker, lang, start, body = None, "", 0, []
    for number, line in enumerate(text.split("\n"), 1):
        line = line.rstrip("\r")
        found = FENCE.match(line)
        fence = (found.group(1) or found.group(3)) if found else ""
        info = (found.group(2) or found.group(4) or "").strip() if found else ""
        if marker is None:
            if found:
                marker, start, body = fence, number, []
                lang = info.split()[0].lower() if info else ""
            else:
                prose.append((number, line))
        elif found and fence.startswith(marker) and not info:
            blocks.append((lang, start, "\n".join(body)))
            marker = None
        else:
            body.append(line)
    return prose, blocks, start if marker else None


def anchors(path: Path) -> set:
    seen, result = {}, set()
    previous = ""
    for _, line in scan(path.read_text(encoding="utf-8"))[0]:
        found = HEADING.match(line)
        title = found.group(1) if found else None
        if title is None and SETEXT.match(line) and previous.strip():
            title = previous
        if title is not None:
            base = slug(title)
            count = seen.get(base, 0)
            seen[base] = count + 1
            result.add(f"{base}-{count}" if count else base)
        previous = "" if title is not None else line
    return result


def label(text: str) -> str:
    return " ".join(text.split()).lower()


def targets(prose):
    """Trả ([(dòng, đích)], [(dòng, lỗi)]) cho mọi dạng liên kết trong văn xuôi."""
    links, errors, defined, used = [], [], set(), []
    for number, line in prose:
        line = re.sub(r"(`+)(?!`).*?(?<!`)\1(?!`)", "", line)
        definition = DEFINITION.match(line)
        if definition:
            defined.add(label(definition.group(1)))
            links.append((number, definition.group(2) or definition.group(3) or ""))
            continue
        inline = INLINE.findall(line)
        html = HTML.findall(line)
        links += [(number, first or second) for first, second in inline + html]
        if len(inline) < len(INLINE_SIGN.findall(line)) or (HTML_SIGN.search(line) and not html):
            errors.append((number, "có liên kết mà bộ kiểm không đọc được"))
        if re.match(r"^ {0,3}\[[^\]^]+\]:", line):
            errors.append((number, "định nghĩa liên kết mà bộ kiểm không đọc được"))
        used += [(number, name or text) for text, name in REFERENCE.findall(line)]
    for number, name in used:
        if label(name) not in defined:
            errors.append((number, f"không có định nghĩa liên kết: [{name}]"))
    return links, errors


def check(path: Path, root: Path, tracked: set):
    internal = external = 0
    prose, blocks, unclosed = scan(path.read_text(encoding="utf-8"))
    links, errors = targets(prose)
    if unclosed:
        errors.append((unclosed, "khối mã không đóng"))
    for lang, start, body in blocks:
        if lang == "json":
            try:
                json.loads(body)
            except ValueError as error:
                errors.append((start, f"khối json không đọc được: {error}"))
    for number, target in links:
        if re.match(r"[a-z][a-z0-9+.-]*:|//", target, re.I):
            external += 1
            continue
        internal += 1
        name, _, fragment = target.partition("#")
        name = unquote(name)
        if not target or target == "#":
            errors.append((number, "liên kết rỗng"))
            continue
        # "/x" tính từ gốc kho, như GitHub hiển thị.
        base = root if name.startswith("/") else path.parent
        destination = Path(os.path.normpath(base / name.lstrip("/"))) if name else path
        if destination != root and destination not in tracked:
            errors.append((number, f"không có tệp đích trong git: {target}"))
        elif fragment and destination.suffix == ".md":
            if unicodedata.normalize("NFC", unquote(fragment)) not in anchors(destination):
                errors.append((number, f"không có tiêu đề đích: {target}"))
    return sorted(errors), internal, external


def main() -> int:
    root = Path(__file__).resolve().parent.parent
    listed = subprocess.run(
        ["git", "-C", str(root), "ls-files", "-z"], check=True, capture_output=True
    ).stdout.decode()
    every = [root / name for name in listed.split("\0") if name]
    tracked = set(every)
    for path in every:
        tracked.update(parent for parent in path.parents if root in parent.parents)
    files = [path for path in every if path.suffix == ".md"]
    if not files:
        print("không có tệp Markdown nào để kiểm")
        return 1
    failed = internal = external = 0
    for path in files:
        errors, inside, outside = check(path, root, tracked)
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
