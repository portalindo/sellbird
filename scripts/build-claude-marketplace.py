#!/usr/bin/env python3
"""Generate the Claude Code plugin marketplace for Sellbird.

Sellbird's sales playbook lives in skills/*.md, and the agents load those files
straight into their prompts. This script packages copies of them as one Claude
Code skill, so Claude can use the same playbook in a normal session.

Generated (do not edit by hand):

  .claude-plugin/marketplace.json                                  root catalog
  plugins/sellbird/.claude-plugin/plugin.json                      plugin manifest
  plugins/sellbird/skills/sellbird-sales-playbook/SKILL.md         generated index
  plugins/sellbird/skills/sellbird-sales-playbook/references/*.md  copies of skills/*.md

The plugin does NOT register Sellbird's MCP server. That server can send email,
so it stays behind the explicit `sellbird mcp install claude` command, which
shows the change and asks first.

Usage:
  python3 scripts/build-claude-marketplace.py                         # write, default repo
  python3 scripts/build-claude-marketplace.py --repo owner/name      # write for a fork
  python3 scripts/build-claude-marketplace.py [--repo owner/name] --check  # exit 1 if stale
"""

import argparse
import json
import pathlib
import re
import shutil
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC_SKILLS = ROOT / "skills"
PLUGIN_NAME = "sellbird"
PLUGIN_DIR = ROOT / "plugins" / PLUGIN_NAME
SKILL_NAME = "sellbird-sales-playbook"
SKILL_DIR = PLUGIN_DIR / "skills" / SKILL_NAME
DEFAULT_REPO = "ethanplusai/sellbird"
LICENSE = "AGPL-3.0-only"
SKIP = {"README.md"}  # index for humans; not a playbook file


def playbook_files():
    files = sorted(p for p in SRC_SKILLS.glob("*.md") if p.name not in SKIP)
    if not files:
        raise SystemExit("error: no playbook files under skills/")
    return files


def title_of(path):
    for line in path.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^#\s+(.*\S)\s*$", line)
        if m:
            return m.group(1)
    return path.stem.replace("_", " ")


def build(repo):
    """Return {relative_path: bytes | dict} for every generated file."""
    owner_name = repo.split("/", 1)[0]
    repo_url = f"https://github.com/{repo}"
    owner = {"name": owner_name, "url": f"https://github.com/{owner_name}"}
    files = playbook_files()
    outputs = {}

    lines = []
    for f in files:
        rel = (SKILL_DIR / "references" / f.name).relative_to(ROOT).as_posix()
        outputs[rel] = f.read_bytes()
        lines.append(f"- `references/{f.name}`: {title_of(f)}")

    skill_md = (
        "---\n"
        f"name: {SKILL_NAME}\n"
        "description: Sellbird's outbound sales playbook, covering cold email frameworks, "
        "signal-based openers, lead qualification, objection handling, offers, prospecting, "
        "account navigation, and LinkedIn outreach. Use when writing cold outreach, replying "
        "to a prospect, qualifying a lead, or planning how to find buyers.\n"
        "---\n\n"
        "# Sellbird sales playbook\n\n"
        "These are the same Markdown files Sellbird's agents load into their prompts. Read "
        "the reference that matches the task:\n\n"
        + "\n".join(lines) + "\n\n"
        "Rules that override everything else: nothing about a prospect is invented, nothing "
        "is sent without the user's approval, and the first cold email never pitches or "
        "links. Edit the files in `skills/` in the repository, not the copies here; the "
        "copies are regenerated.\n"
    )
    outputs[(SKILL_DIR / "SKILL.md").relative_to(ROOT).as_posix()] = skill_md.encode("utf-8")

    outputs[(PLUGIN_DIR / ".claude-plugin" / "plugin.json").relative_to(ROOT).as_posix()] = {
        "name": PLUGIN_NAME,
        "description": ("Sellbird's outbound sales playbook as a Claude skill. The full outreach "
                        "engine is installed separately; see the README."),
        "author": owner,
        "homepage": repo_url,
        "repository": repo_url,
        "license": LICENSE,
        "keywords": ["sales", "outreach", "cold-email", "prospecting"],
    }

    outputs[".claude-plugin/marketplace.json"] = {
        "name": PLUGIN_NAME,
        "owner": owner,
        "metadata": {
            "description": "Sellbird: open-source outbound sales playbook for Claude Code.",
            "homepage": repo_url,
        },
        "plugins": [{
            "name": PLUGIN_NAME,
            "source": f"./plugins/{PLUGIN_NAME}",
            "description": "Outbound sales playbook (cold email, qualification, objections, offers). Run the full engine from the README.",
            "category": "sales",
            "author": owner,
            "homepage": repo_url,
        }],
    }
    return outputs


def as_bytes(value):
    if isinstance(value, bytes):
        return value
    return (json.dumps(value, indent=2, ensure_ascii=False) + "\n").encode("utf-8")


def main(argv):
    parser = argparse.ArgumentParser(description="Generate the Sellbird Claude Code marketplace.")
    parser.add_argument("--repo", default=DEFAULT_REPO,
                        help="GitHub owner/name users add as a marketplace (default: %(default)s)")
    parser.add_argument("--check", action="store_true", help="fail if generated files are stale")
    args = parser.parse_args(argv)
    if args.repo.count("/") != 1:
        parser.error("--repo must be owner/name")

    outputs = build(args.repo)

    if args.check:
        stale = []
        for rel, value in outputs.items():
            target = ROOT / rel
            if not target.exists() or target.read_bytes() != as_bytes(value):
                stale.append(rel)
        if SKILL_DIR.exists():
            for f in SKILL_DIR.rglob("*"):
                if f.is_file() and f.relative_to(ROOT).as_posix() not in outputs:
                    stale.append(f.relative_to(ROOT).as_posix() + " (unexpected)")
        if stale:
            print("stale marketplace files (run scripts/build-claude-marketplace.py):")
            for rel in stale:
                print(f"  {rel}")
            return 1
        print("marketplace files are up to date")
        return 0

    if PLUGIN_DIR.exists():
        shutil.rmtree(PLUGIN_DIR)
    for rel, value in outputs.items():
        target = ROOT / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(as_bytes(value))
    print(f"wrote {len(outputs)} marketplace files for {args.repo}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
