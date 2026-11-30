"""Switch the local NOMAD between the Oasis versions and the latest develop.

Modes:
  oasis  nomad-FAIR at the tag the Perseus Oasis runs, nomad-gui pinned to the
         same release (group gui-oasis in pyproject.toml).
  edge   nomad-FAIR at develop HEAD, nomad-gui at the newest develop build from
         the GitLab package index (group gui-edge).

Usage (from the repo root):
  uv run poe use-oasis | use-edge   switch mode, re-lock and sync
  uv run poe sync                   plain re-sync in the current mode
  uv run poe mode                   show mode and installed versions

When the Oasis image moves to a new release, update OASIS_NOMAD_REF below and
the gui-oasis group in pyproject.toml.
"""

import subprocess
import sys
from importlib import metadata
from pathlib import Path

OASIS_NOMAD_REF = "v2.0.1"  # nomad-lab version in perseus-image
EDGE_BRANCH = "develop"

ROOT = Path(__file__).resolve().parent.parent
FAIR = ROOT / "packages" / "nomad-FAIR"
MODE_FILE = ROOT / ".nomad-mode"
MODES = ("oasis", "edge")


def run(*cmd, capture=False):
    print("+", " ".join(cmd), flush=True)
    result = subprocess.run(
        cmd, cwd=ROOT, check=True, text=True, capture_output=capture
    )
    return result.stdout.strip() if capture else None


def fair_git(*args):
    out = subprocess.run(
        ["git", "-C", str(FAIR), *args], check=True, text=True, capture_output=True
    )
    return out.stdout.strip()


def read_mode():
    mode = MODE_FILE.read_text().strip() if MODE_FILE.exists() else "oasis"
    return mode if mode in MODES else "oasis"


def checkout_nomad_fair(mode):
    dirty = fair_git("status", "--porcelain", "--untracked-files=no")
    if dirty:
        sys.exit(
            f"packages/nomad-FAIR has local changes, stash or commit them first:\n{dirty}"
        )
    run("git", "-C", str(FAIR), "fetch", "--quiet", "--tags", "origin", EDGE_BRANCH)
    if mode == "oasis":
        run("git", "-C", str(FAIR), "checkout", "--quiet", OASIS_NOMAD_REF)
    else:
        run("git", "-C", str(FAIR), "checkout", "--quiet", EDGE_BRANCH)
        run(
            "git",
            "-C",
            str(FAIR),
            "merge",
            "--ff-only",
            "--quiet",
            f"origin/{EDGE_BRANCH}",
        )


def sync(mode, upgrade_gui=False):
    lock = ["uv", "lock"]
    if upgrade_gui:
        lock += ["--upgrade-package", "nomad-gui"]
    run(*lock)
    # nomad-lab's version comes from git (setuptools-scm), so rebuild its
    # editable install after the checkout moved.
    run("uv", "sync", "--group", f"gui-{mode}", "--reinstall-package", "nomad-lab")


def status():
    mode = read_mode()
    ref = fair_git("describe", "--tags", "--always")
    branch = fair_git("rev-parse", "--abbrev-ref", "HEAD")
    print(f"mode:        {mode}")
    print(f"nomad-FAIR:  {ref} ({branch})")
    for dist in ("nomad-lab", "nomad-gui"):
        try:
            version = metadata.version(dist)
        except metadata.PackageNotFoundError:
            version = "NOT INSTALLED (run: uv run poe sync)"
        print(f"{dist + ':':<12} {version}")


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "status"
    if cmd in MODES:
        checkout_nomad_fair(cmd)
        MODE_FILE.write_text(cmd + "\n")
        sync(cmd, upgrade_gui=(cmd == "edge"))
    elif cmd == "sync":
        sync(read_mode())
    elif cmd != "status":
        sys.exit(f"unknown command {cmd!r}; use oasis, edge, sync or status")
    status()


if __name__ == "__main__":
    main()
