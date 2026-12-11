#!/usr/bin/env python3
"""Check catalog links, README coverage, and fenced JSON examples."""

import json
import re
import subprocess
from pathlib import Path
from urllib.parse import unquote, urlsplit


ROOT = Path(__file__).resolve().parents[1]
LINK = re.compile(r"(?<!!)\]\(\s*(?:<([^>\n]+)>|([^\s)]+))")
FENCE = re.compile(r"\s*(`{3,}|~{3,})(.*)")


def reject_json_constant(value):
    raise ValueError(f"{value} is not a JSON value")


def main():
    tracked = subprocess.check_output(
        ["git", "ls-files", "-z"], cwd=ROOT, text=True
    ).split("\0")
    rules_directory = ROOT / "rules"
    rule_directories = {path for path in rules_directory.iterdir() if path.is_dir()}
    listed_rules = set()
    errors = []
    links = 0
    json_blocks = 0

    for name in filter(None, tracked):
        path = ROOT / name
        is_markdown = path.suffix.lower() == ".md"
        if not is_markdown and path.suffix.lower() != ".mdc" and path.name != ".cursorrules":
            continue

        fence = None
        json_start = None
        json_lines = []
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            match = FENCE.fullmatch(line)
            if fence is not None:
                if match and match[1].startswith(fence) and not match[2].strip():
                    if json_start is not None:
                        try:
                            json.loads("\n".join(json_lines), parse_constant=reject_json_constant)
                        except ValueError as error:
                            errors.append(f"{name}:{json_start}: invalid JSON ({error})")
                        json_blocks += 1
                    fence = None
                    json_start = None
                elif json_start is not None:
                    json_lines.append(line)
                continue

            if match:
                fence = match[1]
                if match[2].strip().lower() == "json":
                    json_start = number
                    json_lines = []
                continue

            if not is_markdown:
                continue
            for angle_destination, bare_destination in LINK.findall(line):
                destination = angle_destination or bare_destination
                url = urlsplit(destination)
                if url.scheme or url.netloc or not url.path:
                    continue
                links += 1
                target = (path.parent / unquote(url.path)).resolve()
                if not target.is_relative_to(ROOT) or not target.exists():
                    errors.append(f"{name}:{number}: missing local link ({destination})")
                elif name == "README.md" and rules_directory in target.parents:
                    rule = target.relative_to(rules_directory).parts[0]
                    listed_rules.add(rules_directory / rule)

        if json_start is not None:
            errors.append(f"{name}:{json_start}: unclosed JSON fence")

    for path in sorted(rule_directories - listed_rules):
        errors.append(f"README.md: no link to {path.relative_to(ROOT)}")

    for error in errors:
        print(error)
    print(f"Checked {links} local links, {json_blocks} JSON examples, and {len(rule_directories)} rule directories.")
    return bool(errors)


if __name__ == "__main__":
    raise SystemExit(main())
