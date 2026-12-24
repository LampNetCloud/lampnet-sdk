#!/usr/bin/env python3
"""Kiểm khối mã trong các tệp Markdown của kho: khối nào cũng đóng, khối `json` đọc được.

KHÔNG kiểm liên kết. Khối mã nằm trong trích dẫn (`> `) không được nhận là khối mã.
"""
import json
import re
import subprocess
import sys
from pathlib import Path

# Thụt lề bao nhiêu cũng nhận, vì khối mã có thể nằm trong mục danh sách. Phần sau dấu
# huyền không được chứa dấu huyền: "```x```" là mã trong dòng, không phải khối.
FENCE = re.compile(r"^\s*(?:(`{3,})([^`]*)|(~{3,})(.*))$")


def reject_constant(name: str):
    raise ValueError(f"{name} không phải JSON")


def check(text: str):
    """Trả (số khối mã, [(dòng, lỗi)])."""
    count, errors = 0, []
    marker, lang, start, body = "", "", 0, []
    for number, line in enumerate(text.splitlines(), 1):
        found = FENCE.match(line)
        fence = (found.group(1) or found.group(3)) if found else ""
        info = (found.group(2) or found.group(4) or "").strip() if found else ""
        if not marker:
            if found:
                marker, start, body = fence, number, []
                lang = info.split()[0].lower() if info else ""
        elif fence.startswith(marker) and not info:
            count += 1
            marker = ""
            if lang == "json":
                try:
                    json.loads("\n".join(body), parse_constant=reject_constant)
                except ValueError as error:
                    errors.append((start, f"khối json không đọc được: {error}"))
        else:
            body.append(line)
    if marker:
        errors.append((start, "khối mã không đóng"))
    return count, errors


def main() -> int:
    root = Path(__file__).resolve().parent.parent
    listed = subprocess.run(
        ["git", "-C", str(root), "ls-files", "-z", "*.md"], check=True, capture_output=True
    ).stdout.decode()
    names = [name for name in listed.split("\0") if name]
    if not names:
        print("không có tệp Markdown nào để kiểm")
        return 1
    blocks = failed = 0
    for name in names:
        count, errors = check((root / name).read_text(encoding="utf-8"))
        blocks, failed = blocks + count, failed + len(errors)
        for number, message in errors:
            print(f"{name}:{number}: {message}")
    print(f"{len(names)} tệp · {blocks} khối mã đã kiểm · {failed} lỗi · liên kết KHÔNG kiểm")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
