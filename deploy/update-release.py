#!/usr/bin/env python3
"""Install the current main commit after its GitHub Actions release succeeds."""

import json
import os
from pathlib import Path
import re
import subprocess
import time
from urllib.request import urlopen


ROOT = Path("/opt/message-classifier")
REPOSITORY = "https://github.com/tamtoka/AlexSupportSortBot.git"
RUNS = "https://api.github.com/repos/tamtoka/AlexSupportSortBot/actions/workflows/release.yml/runs"
MIRROR = ROOT / "source.git"
CURRENT = ROOT / "current"
PAUSED = ROOT / "deploy-paused"
SERVICE = "message-classifier.service"


def run(*args, **kwargs):
    return subprocess.run(args, check=True, **kwargs)


def git(*args, **kwargs):
    return run("git", f"--git-dir={MIRROR}", *args, **kwargs)


def activate(target):
    temporary = ROOT / ".current-next"
    temporary.unlink(missing_ok=True)
    temporary.symlink_to(target)
    os.replace(temporary, CURRENT)


def main():
    if PAUSED.exists():
        return

    git("fetch", "--no-tags", REPOSITORY, "refs/heads/main")
    revision = git("rev-parse", "FETCH_HEAD", capture_output=True, text=True).stdout.strip()
    if not re.fullmatch(r"[a-f0-9]{40}", revision):
        raise SystemExit("Unexpected Git revision")

    release = ROOT / "releases" / revision
    previous = CURRENT.resolve()
    if previous == release:
        return

    with urlopen(f"{RUNS}?branch=main&event=push&status=success&head_sha={revision}", timeout=15) as response:
        runs = json.load(response)["workflow_runs"]
    if not any(item["head_sha"] == revision and item["conclusion"] == "success" for item in runs):
        print(f"Waiting for GitHub Actions to approve {revision}", flush=True)
        return

    archive = git("archive", revision, "bot", "database", "llm", "prompts", "requirements.txt",
                  capture_output=True).stdout
    release.mkdir(parents=True, exist_ok=True)
    run("tar", "-xf", "-", "-C", str(release), input=archive)
    if (release / "requirements.txt").read_bytes() != (ROOT / "requirements.txt").read_bytes():
        raise SystemExit("Dependencies changed. Update the server environment before deploying.")

    activate(release)
    try:
        run("systemctl", "restart", SERVICE)
        time.sleep(12)
        run("systemctl", "is-active", "--quiet", SERVICE)
    except subprocess.CalledProcessError:
        PAUSED.touch()
        activate(previous)
        run("systemctl", "restart", SERVICE)
        raise
    print(f"Deployed {revision}", flush=True)


if __name__ == "__main__":
    main()
