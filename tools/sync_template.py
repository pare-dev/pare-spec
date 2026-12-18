#!/usr/bin/env python3
"""Bi-directional template, schema, and SKILL.md sync between pare-spec and child repos.

Commands:
  init   <target> <dest_dir>     Bootstrap or backfill a checker (python, go, rust, typescript,
                                 sql, lean) or producer (go-cover) repository.
  pull   <child_dir>             Pull managed-file and SKILL.md edits from a child repo back
                                 into pare-spec.
  mirror <child_dir> [...]       Push updated managed files, workflows, schemas, and SKILL.md
                                 from pare-spec out to one or more child repos.

Run `python3 tools/sync_template.py --help` or `<cmd> --help` for full options and examples.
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
LANG_MANAGED_ROOT = SPEC_ROOT / "template" / "lang_managed"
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


def _render_skill(lang: str, meta: dict) -> str:
    tool_name = meta["tool"]
    label = meta["label"]
    frontmatter = (
        "---\n"
        f"name: {tool_name}\n"
        f"description: Use {tool_name} to navigate module topology, detect duplicate helpers, "
        f"and enforce structural, coverage, and hygiene invariants in {label} repositories.\n"
        "---\n\n"
    )
    base_text = (SKILLS_ROOT / "SKILL.base.md").read_text(encoding="utf-8").rstrip()
    overlay_text = (SKILLS_ROOT / "overlays" / f"{lang}.md").read_text(encoding="utf-8").rstrip()
    return (
        f"{frontmatter}"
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


def _remove_if_exists(path: Path, *, dry_run: bool, label: str) -> None:
    if not path.is_file():
        return
    if dry_run:
        print(f"would remove obsolete file: {label}")
        return
    path.unlink()
    print(f"removed obsolete file: {label}")


def _managed_source_path(rel: str) -> Path:
    if rel == "LICENSE" or rel.startswith("schemas/"):
        return SPEC_ROOT / rel
    return MANAGED_ROOT / rel


def _resolve_target(manifest: dict, name: str) -> tuple[str, dict] | None:
    if name in manifest.get("languages", {}):
        return ("checker", manifest["languages"][name])
    if name in manifest.get("producers", {}):
        return ("producer", manifest["producers"][name])
    return None


def _sync_lang_workflows(dest: Path, meta: dict, ctx: dict, *, dry_run: bool) -> None:
    wf_dir = dest / ".github" / "workflows"
    _remove_if_exists(
        wf_dir / "publish.yml", dry_run=dry_run, label=f"{dest.name}/.github/workflows/publish.yml"
    )

    ci_tmpl = meta.get("ci_template", "")
    if ci_tmpl:
        src = LANG_MANAGED_ROOT / ".github" / "workflows" / ci_tmpl
        rendered = Template(src.read_text(encoding="utf-8")).safe_substitute(ctx)
        _write_or_diff(
            wf_dir / "ci.yml",
            rendered,
            dry_run=dry_run,
            label=f"{dest.name}/.github/workflows/ci.yml",
        )

    rel_tmpl = meta.get("release_template", "")
    if rel_tmpl:
        src = LANG_MANAGED_ROOT / ".github" / "workflows" / rel_tmpl
        rendered = Template(src.read_text(encoding="utf-8")).safe_substitute(ctx)
        _write_or_diff(
            wf_dir / "release.yml",
            rendered,
            dry_run=dry_run,
            label=f"{dest.name}/.github/workflows/release.yml",
        )

    codeql_lang = meta.get("codeql_lang", "")
    if codeql_lang:
        src = LANG_MANAGED_ROOT / ".github" / "workflows" / "codeql.yml.tmpl"
        rendered = Template(src.read_text(encoding="utf-8")).safe_substitute(
            {**ctx, "codeql_lang": codeql_lang}
        )
        _write_or_diff(
            wf_dir / "codeql.yml",
            rendered,
            dry_run=dry_run,
            label=f"{dest.name}/.github/workflows/codeql.yml",
        )

    eco = meta.get("dependabot_ecosystem", "")
    eco_block = ""
    if eco:
        eco_block = (
            f'  - package-ecosystem: "{eco}"\n'
            '    directory: "/"\n'
            "    schedule:\n"
            '      interval: "weekly"\n'
            "    open-pull-requests-limit: 15\n"
            "    groups:\n"
            "      dependencies:\n"
            "        patterns:\n"
            '          - "*"\n'
            "        update-types:\n"
            '          - "minor"\n'
            '          - "patch"\n\n'
        )
    dep_src = LANG_MANAGED_ROOT / ".github" / "dependabot.yml.tmpl"
    dep_rendered = Template(dep_src.read_text(encoding="utf-8")).safe_substitute(
        {**ctx, "dependabot_ecosystem_block": eco_block}
    )
    _write_or_diff(
        dest / ".github" / "dependabot.yml",
        dep_rendered,
        dry_run=dry_run,
        label=f"{dest.name}/.github/dependabot.yml",
    )


def _format_sync_toml(
    *,
    org: str,
    spec_ref: str,
    lang: str,
    meta: dict,
    managed_files: list[str],
    kind: str = "checker",
) -> str:
    caps = ", ".join(f'"{c}"' for c in meta["capabilities"])
    paths = "\n".join(f'  "{p}",' for p in managed_files)
    kind_line = f'kind = "{kind}"\n' if kind != "checker" else ""
    return (
        f'spec_repo = "https://github.com/{org}/pare-spec"\n'
        f'spec_ref = "{spec_ref}"\n'
        f"{kind_line}"
        f'language = "{lang}"\n'
        f'tool_name = "{meta["tool"]}"\n'
        f"capabilities = [{caps}]\n\n"
        "managed_paths = [\n"
        f"{paths}\n"
        "]\n"
    )


def _build_ctx(meta: dict, *, org: str, spec_ref: str) -> dict[str, str]:
    return {
        "tool": meta["tool"],
        "label": meta["label"],
        "org": org,
        "spec_ref": spec_ref,
        "comment_prefix": meta["comment_prefix"],
        "capabilities_csv": ", ".join(meta["capabilities"]),
    }


def cmd_init(args: argparse.Namespace) -> int:
    manifest = _load_manifest()
    resolved = _resolve_target(manifest, args.lang)
    if resolved is None:
        valid = sorted({*manifest.get("languages", {}), *manifest.get("producers", {})})
        print(
            f"error: unknown target {args.lang!r}; valid: {', '.join(valid)}",
            file=sys.stderr,
        )
        return 2

    kind, meta = resolved
    tool_name = meta["tool"]
    org = args.org or manifest["default_org"]
    spec_ref = _git_ref()
    dest = Path(args.dest).resolve()
    dest.mkdir(parents=True, exist_ok=True)
    ctx = _build_ctx(meta, org=org, spec_ref=spec_ref)

    scaffold_files: list[str] = (
        manifest["producer_scaffold_files"] if kind == "producer" else manifest["scaffold_files"]
    )
    for tmpl_rel in scaffold_files:
        src = SCAFFOLD_ROOT / tmpl_rel
        if not src.is_file():
            continue
        out_rel = tmpl_rel.removesuffix(".tmpl")
        out_path = dest / out_rel
        if out_path.exists() and not args.overwrite_scaffold:
            print(f"skip existing scaffold: {out_rel}")
            continue
        rendered = Template(src.read_text(encoding="utf-8")).safe_substitute(ctx)
        _write_or_diff(out_path, rendered, dry_run=args.dry_run, label=f"{dest.name}/{out_rel}")

    managed_files: list[str] = (
        manifest["producer_managed_files"] if kind == "producer" else manifest["managed_files"]
    )
    for rel in managed_files:
        src = _managed_source_path(rel)
        if not src.is_file():
            continue
        _write_or_diff(
            dest / rel,
            src.read_text(encoding="utf-8"),
            dry_run=args.dry_run,
            label=f"{dest.name}/{rel}",
        )

    _sync_lang_workflows(dest, meta, ctx, dry_run=args.dry_run)

    if kind == "checker":
        _remove_if_exists(
            dest / "skills" / "SKILL.md", dry_run=args.dry_run, label=f"{dest.name}/skills/SKILL.md"
        )
        _write_or_diff(
            dest / "skills" / tool_name / "SKILL.md",
            _render_skill(args.lang, meta),
            dry_run=args.dry_run,
            label=f"{dest.name}/skills/{tool_name}/SKILL.md",
        )

    sync_toml = _format_sync_toml(
        org=org,
        spec_ref=spec_ref,
        lang=args.lang,
        meta=meta,
        managed_files=managed_files,
        kind=kind,
    )
    _write_or_diff(
        dest / ".spec-sync.toml", sync_toml, dry_run=args.dry_run, label=f"{dest.name}/.spec-sync.toml"
    )
    return 0


def cmd_pull(args: argparse.Namespace) -> int:
    manifest = _load_manifest()
    child = Path(args.child).resolve()
    sync_file = child / ".spec-sync.toml"
    if not sync_file.is_file():
        print(f"error: {sync_file} not found", file=sys.stderr)
        return 2

    sync_cfg = tomllib.loads(sync_file.read_text(encoding="utf-8"))
    lang = sync_cfg["language"]
    resolved = _resolve_target(manifest, lang)
    if resolved is None:
        print(f"error: unknown target {lang!r} in {sync_file}", file=sys.stderr)
        return 2
    kind, meta = resolved
    tool_name = sync_cfg.get("tool_name") or meta["tool"]
    changed = 0

    for rel in sync_cfg.get("managed_paths", []):
        child_path = child / rel
        if not child_path.is_file():
            continue
        spec_dest = _managed_source_path(rel)
        if _write_or_diff(
            spec_dest,
            child_path.read_text(encoding="utf-8"),
            dry_run=args.dry_run,
            label=f"pare-spec/{rel}",
        ):
            changed += 1

    if kind == "checker":
        skill_file = child / "skills" / tool_name / "SKILL.md"
        if not skill_file.is_file():
            skill_file = child / "skills" / "SKILL.md"

        if skill_file.is_file():
            skill_text = skill_file.read_text(encoding="utf-8")
            for match in _SKILL_FENCE_RE.finditer(skill_text):
                name = match.group("name").strip()
                body = match.group("body").rstrip() + "\n"
                if name == "SKILL.base.md":
                    if _write_or_diff(
                        SKILLS_ROOT / "SKILL.base.md",
                        body,
                        dry_run=args.dry_run,
                        label="pare-spec/skills/SKILL.base.md",
                    ):
                        changed += 1
                elif name == f"overlays/{lang}.md":
                    if _write_or_diff(
                        SKILLS_ROOT / "overlays" / f"{lang}.md",
                        body,
                        dry_run=args.dry_run,
                        label=f"pare-spec/skills/overlays/{lang}.md",
                    ):
                        changed += 1
                else:
                    pass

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
        resolved = _resolve_target(manifest, lang)
        if resolved is None:
            print(f"error: unknown target {lang!r} in {sync_file}", file=sys.stderr)
            return 2
        kind, meta = resolved
        tool_name = meta["tool"]
        managed_files: list[str] = (
            manifest["producer_managed_files"] if kind == "producer" else manifest["managed_files"]
        )
        spec_repo = sync_cfg.get("spec_repo", "").rstrip("/")
        org = spec_repo.split("/")[-2] if "/" in spec_repo else manifest["default_org"]
        ctx = _build_ctx(meta, org=org, spec_ref=spec_ref)

        if not getattr(args, "skills_only", False):
            for rel in managed_files:
                src = _managed_source_path(rel)
                if not src.is_file():
                    continue
                _write_or_diff(
                    child / rel,
                    src.read_text(encoding="utf-8"),
                    dry_run=args.dry_run,
                    label=f"{child.name}/{rel}",
                )

            _sync_lang_workflows(child, meta, ctx, dry_run=args.dry_run)

        if kind == "checker":
            _remove_if_exists(
                child / "skills" / "SKILL.md", dry_run=args.dry_run, label=f"{child.name}/skills/SKILL.md"
            )
            _write_or_diff(
                child / "skills" / tool_name / "SKILL.md",
                _render_skill(lang, meta),
                dry_run=args.dry_run,
                label=f"{child.name}/skills/{tool_name}/SKILL.md",
            )

        sync_toml = _format_sync_toml(
            org=org,
            spec_ref=spec_ref,
            lang=lang,
            meta=meta,
            managed_files=managed_files,
            kind=kind,
        )
        _write_or_diff(
            sync_file, sync_toml, dry_run=args.dry_run, label=f"{child.name}/.spec-sync.toml"
        )
    return 0


def main(argv: list[str] | None = None) -> int:
    manifest = _load_manifest()
    checkers = ", ".join(sorted(manifest.get("languages", {})))
    producers = ", ".join(sorted(manifest.get("producers", {})))

    parser = argparse.ArgumentParser(
        prog="sync_template.py",
        description=(
            "Bi-directional sync of pare-spec managed governance files, CI/release workflows,\n"
            "schemas, and SKILL.md overlays with checker and producer child repositories."
        ),
        epilog=(
            "Targets (from template/manifest.toml):\n"
            f"  checkers : {checkers}\n"
            f"  producers: {producers}\n\n"
            "Examples:\n"
            "  python3 tools/sync_template.py init python ../pare-py --org pare-dev\n"
            "  python3 tools/sync_template.py init go-cover ../pare-go-cover --dry-run\n"
            "  python3 tools/sync_template.py pull ../pare-py --dry-run\n"
            "  python3 tools/sync_template.py mirror ../pare-py ../pare-go ../pare-go-cover\n"
            "  python3 tools/sync_template.py mirror ../pare-py --skills-only"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    sub = parser.add_subparsers(dest="cmd", metavar="COMMAND", required=True)

    p_init = sub.add_parser(
        "init",
        help="Bootstrap or backfill a checker or producer child repository.",
        description=(
            "Create or backfill a child repository with scaffold files (skipped if present unless\n"
            "--overwrite-scaffold is passed), managed governance files, CI/release workflows,\n"
            "SKILL.md (checkers only), schemas (producers), and .spec-sync.toml."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p_init.add_argument(
        "lang",
        metavar="TARGET",
        help=f"Target name from template/manifest.toml (checkers: {checkers}; producers: {producers}).",
    )
    p_init.add_argument(
        "dest",
        metavar="DEST_DIR",
        help="Path to the target child repository directory (created if missing).",
    )
    p_init.add_argument(
        "--org",
        default=None,
        help=f"GitHub organization for repo links (default: {manifest['default_org']}).",
    )
    p_init.add_argument(
        "--overwrite-scaffold",
        action="store_true",
        help="Overwrite existing scaffold files (README.md, ARCHITECTURE.md, etc.) instead of skipping them.",
    )
    p_init.add_argument(
        "--dry-run",
        action="store_true",
        help="Print unified diffs of planned changes without writing or deleting files.",
    )
    p_init.set_defaults(func=cmd_init)

    p_pull = sub.add_parser(
        "pull",
        help="Pull managed-file and SKILL.md edits from a child repo into pare-spec.",
        description=(
            "Read .spec-sync.toml in CHILD_DIR and copy modified managed files (and fenced\n"
            "SKILL.base.md / language overlay sections for checkers) back into pare-spec."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p_pull.add_argument(
        "child",
        metavar="CHILD_DIR",
        help="Path to an existing child repository containing .spec-sync.toml.",
    )
    p_pull.add_argument(
        "--dry-run",
        action="store_true",
        help="Print unified diffs of planned pulls without modifying pare-spec.",
    )
    p_pull.set_defaults(func=cmd_pull)

    p_mirror = sub.add_parser(
        "mirror",
        help="Push managed files, workflows, schemas, and SKILL.md to child repos.",
        description=(
            "Read .spec-sync.toml in each CHILD_DIR and mirror updated managed files, CI/release\n"
            "workflows, schemas, and re-stitched SKILL.md (checkers only) from pare-spec."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p_mirror.add_argument(
        "children",
        metavar="CHILD_DIR",
        nargs="+",
        help="One or more child repository paths containing .spec-sync.toml.",
    )
    p_mirror.add_argument(
        "--skills-only",
        action="store_true",
        help="Only update SKILL.md (and .spec-sync.toml); skip managed files and workflows.",
    )
    p_mirror.add_argument(
        "--dry-run",
        action="store_true",
        help="Print unified diffs of planned updates without writing or deleting files.",
    )
    p_mirror.set_defaults(func=cmd_mirror)

    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
