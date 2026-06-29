from __future__ import annotations

import locale
import re
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]

SOURCE_EXTENSIONS = {
    ".css",
    ".csv",
    ".html",
    ".ini",
    ".js",
    ".json",
    ".md",
    ".mako",
    ".py",
    ".txt",
    ".yml",
    ".yaml",
}

EXCLUDED_DIRS = {
    ".git",
    ".pytest_cache",
    "__pycache__",
    "venv",
}

EXCLUDED_FILES = {
    "database.db",
}

MOJIBAKE_PATTERNS = [
    "\u951f",
    "\ufffd",
    "\u6d94\u8fa9\u721c",
    "\u8119",
    "\u8117",
    "\u76f2",
    "\u6c13",
    "\u5fd9",
    "\u83bd",
    "\u8305",
    "\u732b",
    "\u9225",
    "\u934f",
    "\u93c8",
    "\u7025",
    "\u7f02",
    "\u93c1",
    "\u9352",
    "\u95ab",
    "\u7ba0",
    "\u93c3",
    "\u6fbe",
    "\u7481",
    "\u60e7",
    "\u6924",
]

CHINESE_RE = re.compile(r"[\u4e00-\u9fff]+")


def iter_source_files() -> list[Path]:
    files: list[Path] = []
    for path in ROOT.rglob("*"):
        if not path.is_file():
            continue
        if any(part in EXCLUDED_DIRS for part in path.relative_to(ROOT).parts):
            continue
        if path.name in EXCLUDED_FILES:
            continue
        if path.suffix.lower() in SOURCE_EXTENSIONS:
            files.append(path)
    return sorted(files)


def can_roundtrip_to_readable_chinese(text: str) -> bool:
    try:
        repaired = text.encode("gbk").decode("utf-8")
    except UnicodeError:
        return False
    if repaired == text:
        return False
    original_hits = sum(text.count(pattern) for pattern in MOJIBAKE_PATTERNS)
    repaired_hits = sum(repaired.count(pattern) for pattern in MOJIBAKE_PATTERNS)
    return bool(CHINESE_RE.search(repaired)) and repaired_hits < original_hits


def suspicious_segments(text: str) -> list[tuple[int, str, str | None]]:
    findings: list[tuple[int, str, str | None]] = []
    for line_number, line in enumerate(text.splitlines(), start=1):
        if not any(pattern in line for pattern in MOJIBAKE_PATTERNS):
            continue
        for match in CHINESE_RE.finditer(line):
            segment = match.group(0)
            if not any(pattern in segment for pattern in MOJIBAKE_PATTERNS):
                continue
            repaired = None
            if can_roundtrip_to_readable_chinese(segment):
                repaired = segment.encode("gbk").decode("utf-8")
            findings.append((line_number, segment, repaired))
    return findings


def main() -> int:
    files = iter_source_files()
    non_utf8: list[tuple[Path, str]] = []
    mojibake: list[tuple[Path, list[tuple[int, str, str | None]]]] = []

    for path in files:
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError as exc:
            non_utf8.append((path, str(exc)))
            continue
        hits = suspicious_segments(text)
        if hits:
            mojibake.append((path, hits))

    print(f"Checked files: {len(files)}")
    print(f"Python stdout encoding: {sys.stdout.encoding}")
    print(f"Preferred encoding: {locale.getpreferredencoding(False)}")
    print(f"Filesystem encoding: {sys.getfilesystemencoding()}")

    if non_utf8:
        print("\nNon-UTF-8 files:")
        for path, error in non_utf8:
            print(f"- {path.relative_to(ROOT)}: {error}")

    if mojibake:
        print("\nPossible mojibake content:")
        for path, hits in mojibake:
            print(f"- {path.relative_to(ROOT)}")
            for line_number, segment, repaired in hits[:20]:
                suffix = f" -> {repaired}" if repaired else ""
                print(f"  line {line_number}: {segment}{suffix}")

    if non_utf8 or mojibake:
        return 1

    print("\nEncoding check passed: all scanned source files are UTF-8 and no mojibake patterns were found.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
