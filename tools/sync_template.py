#!/usr/bin/env python3
"""Bi-directional template & SKILL.md sync between pare-spec and child repos.

Usage:
  python3 tools/sync_template.py init <lang> <dest_dir> [--org pare-dev]
  python3 tools/sync_template.py pull <child_dir> [--dry-run]
  python3 tools/sync_template.py mirror <child_dir> [<child_dir> ...] [--dry-run]
"""

from __future__ import annotations

import argparse
import difflib
import re
import subprocess
import sys
import tomllib
from pathlib import Path
from string import Template

SPEC_ROOT = Path(__file__).resolve().parents[1]
MANIFEST_PATH = SPEC_ROOT / "template" / "manifest.toml"
MANAGED_ROOT = SPEC_ROOT / "template" / "managed"
SCAFFOLD_ROOT = SPEC_ROOT / "template" / "scaffold"
SKILLS_ROOT = SPEC_ROOT / "skills"

_SKILL_FENCE_RE = re.compile(
    r"<!-- BEGIN MANAGED: (?P<name>[^\n]+) -->\n(?P<body>.*?)<!-- END MANAGED: (?P=name) -->",
    re.DOTALL,
)


def _git_ref() -> str:
    try:
        res = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=SPEC_ROOT,
            capture_output=True,
            text=True,
            check=True,
        )
        return res.stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return "v0.1.0-draft"


def _load_manifest() -> dict:
    return tomllib.loads(MANIFEST_PATH.read_text(encoding="utf-8"))


def _render_skill(lang: str) -> str:
    base_path = SKILLS_ROOT / "SKILL.base.md"
    overlay_path = SKILLS_ROOT / "overlays" / f"{lang}.md"
    base_text = base_path.read_text(encoding="utf-8").rstrip()
    overlay_text = overlay_path.read_text(encoding="utf-8").rstrip()
    return (
        "<!-- BEGIN MANAGED: SKILL.base.md -->\n"
        f"{base_text}\n"
        "<!-- END MANAGED: SKILL.base.md -->\n\n"
        f"<!-- BEGIN MANAGED: overlays/{lang}.md -->\n"
        f"{overlay_text}\n"
        f"<!-- END MANAGED: overlays/{lang}.md -->\n"
    )


def _write_or_diff(dest: Path, content: str, *, dry_run: bool, label: str) -> bool:
    old = dest.read_text(encoding="utf-8") if dest.is_file() else ""
    if old == content:
        return False
    if dry_run:
        diff = difflib.unified_diff(
            old.splitlines(keepends=True),
            content.splitlines(keepends=True),
            fromfile=f"a/{label}",
            tofile=f"b/{label}",
        )
        sys.stdout.writelines(diff)
        return True
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(content, encoding="utf-8")
    print(f"updated: {label}")
    return True


def _managed_source_path(rel: str) -> Path:
    if rel == "LICENSE":
        return SPEC_ROOT / "LICENSE"
    return MANAGED_ROOT / rel


def _format_sync_toml(*, org: str, spec_ref: str, lang: str, meta: dict, managed_files: list[str]) -> str:
    caps = ", ".join(f'"{c}"' for c in meta["capabilities"])
    paths = "\n".join(f'  "{p}",' for p in managed_files)
    return (
        f'spec_repo = "https://github.com/{org}/pare-spec"\n'
        f'spec_ref = "{spec_ref}"\n'
        f'language = "{lang}"\n'
        f'tool_name = "{meta["tool"]}"\n'
        f"capabilities = [{caps}]\n\n"
        "managed_paths = [\n"
        f"{paths}\n"
        "]\n"
    )


def cmd_init(args: argparse.Namespace) -> int:
    manifest = _load_manifest()
    langs = manifest["languages"]
    if args.lang not in langs:
        print(f"error: unknown language {args.lang!r}; valid: {', '.join(sorted(langs))}", file=sys.stderr)
        return 2

    meta = langs[args.lang]
    org = args.org or manifest["default_org"]
    spec_ref = _git_ref()
    dest = Path(args.dest).resolve()
    dest.mkdir(parents=True, exist_ok=True)

    ctx = {
        "tool": meta["tool"],
        "label": meta["label"],
        "org": org,
        "spec_ref": spec_ref,
        "comment_prefix": meta["comment_prefix"],
        "capabilities_csv": ", ".join(meta["capabilities"]),
    }

    # 1. Stamp create-once scaffold files
    for tmpl_rel in manifest["scaffold_files"]:
        src = SCAFFOLD_ROOT / tmpl_rel
        out_rel = tmpl_rel.removesuffix(".tmpl")
        out_path = dest / out_rel
        if out_path.exists():
            print(f"skip existing scaffold: {out_rel}")
            continue
        rendered = Template(src.read_text(encoding="utf-8")).safe_substitute(ctx)
        _write_or_diff(out_path, rendered, dry_run=args.dry_run, label=str(out_path))

    # 2. Copy managed files
    managed_files: list[str] = manifest["managed_files"]
    for rel in managed_files:
        src = _managed_source_path(rel)
        if not src.is_file():
            continue
        _write_or_diff(dest / rel, src.read_text(encoding="utf-8"), dry_run=args.dry_run, label=f"{dest.name}/{rel}")

    # 3. Stitch skills/SKILL.md
    _write_or_diff(
        dest / "skills" / "SKILL.md",
        _render_skill(args.lang),
        dry_run=args.dry_run,
        label=f"{dest.name}/skills/SKILL.md",
    )

    # 4. Write .spec-sync.toml
    sync_toml = _format_sync_toml(
        org=org, spec_ref=spec_ref, lang=args.lang, meta=meta, managed_files=managed_files
    )
    _write_or_diff(dest / ".spec-sync.toml", sync_toml, dry_run=args.dry_run, label=f"{dest.name}/.spec-sync.toml")
    return 0


def cmd_pull(args: argparse.Namespace) -> int:
    child = Path(args.child).resolve()
    sync_file = child / ".spec-sync.toml"
    if not sync_file.is_file():
        print(f"error: {sync_file} not found", file=sys.stderr)
        return 2

    sync_cfg = tomllib.loads(sync_file.read_text(encoding="utf-8"))
    lang = sync_cfg["language"]
    changed = 0

    for rel in sync_cfg.get("managed_paths", []):
        child_path = child / rel
        if not child_path.is_file():
            continue
        spec_dest = _managed_source_path(rel)
        if _write_or_diff(spec_dest, child_path.read_text(encoding="utf-8"), dry_run=args.dry_run, label=f"pare-spec/{rel}"):
            changed += 1

    # Reverse-split fenced skills/SKILL.md back into SKILL.base.md + overlays/<lang>.md
    skill_file = child / "skills" / "SKILL.md"
    if skill_file.is_file():
        skill_text = skill_file.read_text(encoding="utf-8")
        for match in _SKILL_FENCE_RE.finditer(skill_text):
            name = match.group("name").strip()
            body = match.group("body").rstrip() + "\n"
            if name == "SKILL.base.md":
                if _write_or_diff(SKILLS_ROOT / "SKILL.base.md", body, dry_run=args.dry_run, label="pare-spec/skills/SKILL.base.md"):
                    changed += 1
            elif name == f"overlays/{lang}.md":
                if _write_or_diff(SKILLS_ROOT / "overlays" / f"{lang}.md", body, dry_run=args.dry_run, label=f"pare-spec/skills/overlays/{lang}.md"):
                    changed += 1

    if changed == 0:
        print("No managed changes to pull.")
    return 0


def cmd_mirror(args: argparse.Namespace) -> int:
    manifest = _load_manifest()
    spec_ref = _git_ref()

    for raw_child in args.children:
        child = Path(raw_child).resolve()
        sync_file = child / ".spec-sync.toml"
        if not sync_file.is_file():
            print(f"error: {sync_file} not found", file=sys.stderr)
            return 2

        sync_cfg = tomllib.loads(sync_file.read_text(encoding="utf-8"))
        lang = sync_cfg["language"]
        meta = manifest["languages"][lang]
        managed_files: list[str] = manifest["managed_files"]
        org = sync_cfg.get("spec_repo", "").rstrip("/").split("/")[-2] if "/" in sync_cfg.get("spec_repo", "") else manifest["default_org"]

        for rel in managed_files:
            src = _managed_source_path(rel)
            if not src.is_file():
                continue
            _write_or_diff(child / rel, src.read_text(encoding="utf-8"), dry_run=args.dry_run, label=f"{child.name}/{rel}")

        _write_or_diff(
            child / "skills" / "SKILL.md",
            _render_skill(lang),
            dry_run=args.dry_run,
            label=f"{child.name}/skills/SKILL.md",
        )

        sync_toml = _format_sync_toml(
            org=org, spec_ref=spec_ref, lang=lang, meta=meta, managed_files=managed_files
        )
        _write_or_diff(sync_file, sync_toml, dry_run=args.dry_run, label=f"{child.name}/.spec-sync.toml")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Sync pare-spec managed files and SKILL overlays with child repos.")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_init = sub.add_parser("init", help="Initialize a new language child repository from pare-spec templates.")
    p_init.add_argument("lang", help="Language key from template/manifest.toml (e.g. python, lean, go, rust, typescript, sql).")
    p_init.add_argument("dest", help="Destination directory for the child repository.")
    p_init.add_argument("--org", default=None, help="GitHub organization/user handle (defaults to manifest.toml).")
    p_init.add_argument("--dry-run", action="store_true")
    p_init.set_defaults(func=cmd_init)

    p_pull = sub.add_parser("pull", help="Pull managed file & SKILL.md edits from a child repo back into pare-spec.")
    p_pull.add_argument("child", help="Path to child repository.")
    p_pull.add_argument("--dry-run", action="store_true")
    p_pull.set_defaults(func=cmd_pull)

    p_mirror = sub.add_parser("mirror", help="Mirror managed files & re-stitched SKILL.md from pare-spec to child repos.")
    p_mirror.add_argument("children", nargs="+", help="Paths to one or more child repositories.")
    p_mirror.add_argument("--dry-run", action="store_true")
    p_mirror.set_defaults(func=cmd_mirror)

    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
