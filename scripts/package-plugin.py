#!/usr/bin/env python3
"""Create a Claude custom-plugin ZIP with preserved executable bits."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import zipfile
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
REQUIRED = {
    ".claude-plugin/plugin.json",
    "hooks/hooks.json",
    "hooks/artifact-stop.sh",
    "hooks/kimi-artifact-stop.sh",
    "hooks/kimi-session-start.sh",
    "hooks/kimi-user-prompt.sh",
    "hooks/session-start.sh",
    "hooks/openghost-session-start.sh",
    "hooks/openghost-session-start.ps1",
    "scripts/artifact-generator.py",
    "scripts/agy-hooks.py",
    "scripts/openghost-chunks.py",
    "scripts/openghost-hooks.py",
    "scripts/test-agy.py",
    "scripts/test-agy-live.py",
    "scripts/test-opencode-transition.ts",
    "skills/load-context/SKILL.md",
    "skills/diagnose/SKILL.md",
}
EXECUTABLES = {
    "install.sh",
    "hooks/artifact-stop.sh",
    "hooks/kimi-artifact-stop.sh",
    "hooks/kimi-session-start.sh",
    "hooks/kimi-user-prompt.sh",
    "hooks/session-start.sh",
    "hooks/openghost-session-start.sh",
    "scripts/artifact-generator.py",
    "scripts/build-context.py",
    "scripts/openghost-chunks.py",
    "scripts/openghost-hooks.py",
    "scripts/package-plugin.py",
    "scripts/test.sh",
}
CANONICAL_CONTEXT = {
    "prompt.md",
    "security-posture.md",
    "lore.md",
    "user.md",
    "context/research-index.md",
}


def version() -> str:
    manifest = json.loads((ROOT / ".claude-plugin/plugin.json").read_text(encoding="utf-8"))
    return manifest["version"]


def repository_files() -> list[Path]:
    result = subprocess.run(
        ["git", "ls-files", "-z"],
        cwd=ROOT,
        check=True,
        capture_output=True,
    )
    paths = set()
    for raw in result.stdout.split(b"\0"):
        if not raw:
            continue
        relative = Path(os.fsdecode(raw))
        path = ROOT / relative
        if path.is_file() and relative.parts[0] != "dist":
            paths.add(relative)
    # REQUIRED is the distribution contract. Include newly added required
    # files even before their first commit so local release validation cannot
    # accidentally test a ZIP that omits the feature under development.
    for required in REQUIRED:
        relative = Path(required)
        path = ROOT / relative
        if path.is_file():
            paths.add(relative)
    # Canonical context may gain new research files before its first commit.
    # Local release validation must package what build-context/artifact-generator
    # actually reference instead of silently omitting untracked content.
    for canonical in CANONICAL_CONTEXT:
        relative = Path(canonical)
        if (ROOT / relative).is_file():
            paths.add(relative)
    research_root = ROOT / "research"
    if research_root.is_dir():
        paths.update(
            path.relative_to(ROOT)
            for path in research_root.rglob("*.md")
            if path.is_file()
        )
    # artifacts/ is the shipped ready bundle. It is not a git checkout of
    # runtime state, so git ls-files cannot be the source of this list.
    paths.update(bundle_files())
    return sorted(paths, key=lambda value: value.as_posix())


def bundle_files() -> list[Path]:
    """INDEX, manifest, and dossiers that restore uses on an empty root."""

    root = ROOT / "artifacts"
    if root.is_symlink() or not root.is_dir():
        raise SystemExit("ready artifact bundle is missing: artifacts/")
    required = (Path("artifacts/INDEX.md"), Path("artifacts/.artifact-manifest.json"))
    for relative in required:
        path = ROOT / relative
        if path.is_symlink() or not path.is_file():
            raise SystemExit(f"ready artifact bundle is missing: {relative.as_posix()}")
    projects = root / "projects"
    if projects.is_symlink() or not projects.is_dir():
        raise SystemExit("ready artifact bundle has no projects directory")
    dossiers = [
        path.relative_to(ROOT)
        for path in sorted(projects.rglob("*.md"))
        if path.is_file() and not path.is_symlink()
    ]
    if not dossiers:
        raise SystemExit("ready artifact bundle has no dossiers")
    return [*required, *dossiers]


def write_zip(output: Path) -> None:
    files = repository_files()
    missing = REQUIRED.difference(path.as_posix() for path in files)
    if missing:
        raise SystemExit(f"required plugin files are missing: {', '.join(sorted(missing))}")
    output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for relative in files:
            source = ROOT / relative
            info = zipfile.ZipInfo.from_file(source, arcname=relative.as_posix())
            info.compress_type = zipfile.ZIP_DEFLATED
            # Build the same Unix-compatible ZIP on Windows, macOS, and Linux.
            # Windows stat() does not preserve Git's executable bit.
            info.create_system = 3
            mode = 0o100755 if relative.as_posix() in EXECUTABLES else 0o100644
            info.external_attr = mode << 16
            archive.writestr(info, source.read_bytes(), compresslevel=9)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, help="destination ZIP path")
    args = parser.parse_args()
    subprocess.run(["python3", "scripts/build-context.py", "--check"], cwd=ROOT, check=True)
    subprocess.run(
        ["python3", "scripts/artifact-generator.py", "verify", "--root", "artifacts"],
        cwd=ROOT,
        check=True,
    )
    output = args.output or ROOT / "dist" / f"choirboy-prompt-{version()}.zip"
    if not output.is_absolute():
        output = ROOT / output
    write_zip(output)
    with zipfile.ZipFile(output) as archive:
        missing = REQUIRED.difference(archive.namelist())
        if missing:
            raise SystemExit(f"invalid ZIP, missing: {', '.join(sorted(missing))}")
    print(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
