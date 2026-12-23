#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.13"
# dependencies = []
# ///
"""A review verdict bound to the exact change it reviewed.

    review-receipt.py write --repo <checkout> --base <ref> --head <ref>
          --verdict <PASS|PASS+NOTES|FAIL> --reviewer "<runtime, model, effort>"
          --independence <other-runtime|single-family> [--report <file>] [--session <id>]
          --out <receipt.json>
    review-receipt.py check <receipt.json> --base <ref> --head <ref> [--repo <checkout>]
          [--as-merger | --author <session-id> ...]
    review-receipt.py summary <receipt.json>

WHY. A verdict covers a change, not a SHA: a rebase moves every commit without
changing what was reviewed, and a one-line push after the review changes it
without changing the branch name. So the receipt records the change itself:
for every path that merge-base(<base>, <head>)..<head> touches, its mode and
blob before and after (`file_images`). `change_id` is the SHA-256 of that
table, for quoting in a PR.

`check` passes when the verdict is PASS or PASS+NOTES and the change between
merge-base(<base>, <head>) and <head> has exactly the recorded file images.
Consequences, all intended:
- A rebase over commits that touch only other files keeps the verdict.
- A rebase over a base that changed one of the reviewed files needs a new
  review, even if the diff text is the same: the same edit can mean
  something else in a different file.
- Whitespace counts (indentation is syntax in Python and YAML), file order
  does not.
- A review of a smaller range than the PR (the last commit only) never
  approves the whole PR: `check` has to be told the PR's base and compares
  that range, not the one the reviewer chose.
Test results are never carried over this way; gates re-run at the new head.

Refs are resolved in `--repo` (default: the current directory), so in a
linked worktree `HEAD` is that worktree's.

Independence is `other-runtime` (another runtime family reviewed) or
`single-family` (another session of the same runtime). The receipt records
who wrote it: both CLAUDE_CODE_SESSION_ID and CODEX_THREAD_ID, because a Codex
reviewer started from a Claude Code shell inherits the Claude id. A tool that
sets neither names its session with `--session`. A check with
an author (`--as-merger` uses this session's ids, `--author` names another
session's) refuses a receipt the author wrote: every id the writer carries is
one the author carries.

Needs only git (>= 2.31) and Python >= 3.13. The idea of a rebase-surviving
verdict is adapted from pstack's shipping playbook (cursor/plugins, MIT).

Exit codes: 0 pass, 1 a refusal, 2 bad input.
"""

import argparse
import datetime
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

SCHEMA = "im-stack/review-receipt/v6"  # v6: no base_ref; the check names the base
VERDICTS = ("PASS", "PASS+NOTES", "FAIL")
PASSING = ("PASS", "PASS+NOTES")
INDEPENDENCE = ("other-runtime", "single-family")
IDENTITY_VARS = ("CLAUDE_CODE_SESSION_ID", "CODEX_THREAD_ID")
HEX = set("0123456789abcdef")


class ReceiptError(Exception):
    """Input this module cannot judge (exit 2)."""


def git(git_dir: str, *args: str) -> subprocess.CompletedProcess[str]:
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_CONFIG_")}
    return subprocess.run(["git", "-C", git_dir, *args], text=True, capture_output=True,
                          check=False, env=env, errors="surrogateescape")  # a file name need not be UTF-8


def identity() -> dict[str, str]:
    """The session that runs this process: every runtime id it carries."""

    return {var: os.environ.get(var, "") for var in IDENTITY_VARS}


def common_dir(repo: str) -> str:
    proc = git(repo, "rev-parse", "--path-format=absolute", "--git-common-dir")
    if proc.returncode != 0:
        raise ReceiptError(f"not a git checkout: {repo}")
    return proc.stdout.strip()


def resolve(repo: str, ref: str) -> str:
    proc = git(repo, "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}")
    if proc.returncode != 0:
        raise ReceiptError(f"{ref} is not a commit in {repo}; fetch it there, then re-run")
    return proc.stdout.strip()


def file_images(git_dir: str, base: str, head: str) -> dict[str, list[str]]:
    """path -> [mode:blob before, mode:blob after] for every path merge-base..head changes."""

    merge_base = git(git_dir, "merge-base", base, head).stdout.strip()
    # --ignore-submodules=none: a repository's diff.ignoreSubmodules or a
    # .gitmodules `ignore` would otherwise drop a changed pin from the change.
    proc = git(git_dir, "diff", "--raw", "--no-renames", "-z", "--no-abbrev",
               "--ignore-submodules=none", merge_base, head)
    if proc.returncode != 0 or not merge_base:
        raise ReceiptError(f"cannot list the changed paths of {base}..{head}")
    fields = proc.stdout.split("\0")
    out: dict[str, list[str]] = {}
    for meta, path in zip(fields[0::2], fields[1::2]):
        if not meta.startswith(":"):
            continue
        old_mode, new_mode, old_blob, new_blob, _ = meta[1:].split(" ", 4)
        # The mode is part of the change too (an executable bit, a symlink, a gitlink).
        out[path] = [f"{old_mode}:{old_blob}", f"{new_mode}:{new_blob}"]
    return out


def change_id(images: dict[str, list[str]]) -> str:
    canonical = json.dumps(images, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def write(args: argparse.Namespace) -> int:
    if args.verdict not in VERDICTS:
        raise ReceiptError(f"--verdict must be one of {', '.join(VERDICTS)}")
    if args.independence not in INDEPENDENCE:
        raise ReceiptError(f"--independence must be one of {', '.join(INDEPENDENCE)}")
    if not args.reviewer.strip():
        raise ReceiptError("--reviewer names the runtime, model and effort that reviewed")
    writer = identity()
    if any(writer.values()):
        if args.session:
            raise ReceiptError("--session is for a tool that sets no session id, and this process carries one: "
                               + ", ".join(f"{var}={value}" for var, value in writer.items() if value))
    else:
        if not args.session:
            raise ReceiptError("this tool sets no session id in the environment; name the reviewing session with "
                               "--session, because a check refuses a receipt that does not say who wrote it")
        writer = {"session": args.session}
    git_dir = common_dir(args.repo)
    base_sha, head = resolve(args.repo, args.base), resolve(args.repo, args.head)
    images = file_images(git_dir, base_sha, head)
    if not images:
        raise ReceiptError(f"{args.base}..{args.head} changes nothing; there is nothing to review")
    merge_base = git(git_dir, "merge-base", base_sha, head).stdout.strip()
    receipt: dict[str, Any] = {
        "schema": SCHEMA,
        "merge_base": merge_base,
        "head_sha": head,
        "change_id": change_id(images),
        "file_images": images,
        "verdict": args.verdict,
        "reviewer": args.reviewer.strip(),
        "independence": args.independence,
        "written_by": writer,
        "created_at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    if args.report:
        report = Path(args.report).resolve()
        if not report.is_file():
            raise ReceiptError(f"--report {args.report} is not a file")
        receipt["report"] = str(report)
        receipt["report_sha256"] = hashlib.sha256(report.read_bytes()).hexdigest()
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    print(f"review receipt: {out} ({args.verdict} at {head[:12]}, change {receipt['change_id'][:12]})")
    return 0


def load(path: str) -> tuple[dict[str, Any], bytes]:
    try:
        raw = Path(path).read_bytes()
        data = json.loads(raw.decode("utf-8"))
    except (OSError, ValueError) as exc:
        raise ReceiptError(f"review receipt {path} is not readable JSON ({exc})") from exc
    if not isinstance(data, dict) or data.get("schema") != SCHEMA:
        raise ReceiptError(f"review receipt {path} is not a {SCHEMA} record; write it again")
    for key in ("head_sha", "change_id", "verdict", "reviewer", "independence"):
        if not isinstance(data.get(key), str) or not data[key]:
            raise ReceiptError(f"review receipt {path} has no '{key}'")
    if not isinstance(data.get("file_images"), dict):
        raise ReceiptError(f"review receipt {path} has no 'file_images'")
    return data, raw


def own_review(writer: dict[str, str], author: set[str]) -> bool:
    """Every id the writer carries is one of the author's: the author wrote it."""

    ids = {str(v) for v in writer.values() if v}
    return bool(ids) and bool(author) and ids <= author


def check(path: str, repo: str, head: str, base: str, author: set[str] | None = None) -> tuple[bool, list[str]]:
    """(passes, lines): the lines say why, one fact each.

    `author` is the set of ids of the session that wrote the change; None skips
    the self-review check, for a reviewer validating its own receipt. Raises
    ReceiptError for unreadable input.
    """

    data, _ = load(path)
    reasons: list[str] = []
    if data["verdict"] not in PASSING:
        reasons.append(f"review verdict is {data['verdict']}, not a pass")
    if data["independence"] not in INDEPENDENCE:
        reasons.append(f"independence '{data['independence']}' is not one of {', '.join(INDEPENDENCE)}")
    writer = data.get("written_by")
    if not isinstance(writer, dict) or not any(isinstance(v, str) and v for v in writer.values()):
        reasons.append("the receipt does not say which session wrote it (written_by)")
    elif author is not None and own_review(writer, author):
        reasons.append("the author's session wrote the receipt, so it is the author's own review; "
                       "have another session or runtime review the change")
    if data.get("report_sha256") and Path(str(data.get("report"))).is_file():
        now = hashlib.sha256(Path(str(data["report"])).read_bytes()).hexdigest()
        if now != data["report_sha256"]:
            reasons.append(f"the review report {data['report']} changed after the verdict")
    if reasons:
        return False, reasons

    git_dir = common_dir(repo)
    head_sha = resolve(repo, head)
    base_sha = resolve(repo, base)
    now_images = file_images(git_dir, base_sha, head_sha)
    reviewed = data["file_images"]
    if now_images != reviewed:
        moved = sorted(p for p in set(now_images) | set(reviewed)
                       if now_images.get(p) != reviewed.get(p))
        return False, [f"the change is not the one reviewed at {data['head_sha'][:12]}: "
                       f"{', '.join(moved[:5])}{' ...' if len(moved) > 5 else ''} differ; "
                       "review the change again, or fetch a stale base"]
    label = f"{data['verdict']} by {data['reviewer']} ({data['independence']})"
    where = ("at this exact head" if data["head_sha"] == head_sha
             else f"at {data['head_sha'][:12]}; same change now at {head_sha[:12]}")
    return True, [f"{label}, change {data['change_id'][:12]} {where}"]


def summary(path: str) -> str:
    """One line of public proof for a PR body, without exporting the receipt's metadata."""

    data, raw = load(path)
    if len(data["head_sha"]) not in (40, 64) or not set(data["head_sha"]) <= HEX:
        raise ReceiptError("cannot publish a noncanonical head_sha: expected a full lowercase SHA")
    if len(data["change_id"]) != 64 or not set(data["change_id"]) <= HEX:
        raise ReceiptError("cannot publish a noncanonical change_id: expected SHA-256 hex")
    digest = hashlib.sha256(raw).hexdigest()
    return (f"Review: {data['verdict']}, change {data['change_id']}, "
            f"reviewed at {data['head_sha']}, receipt-sha256 {digest}")


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="review-receipt")
    sub = parser.add_subparsers(dest="cmd", required=True)
    w = sub.add_parser("write")
    w.add_argument("--repo", required=True)
    w.add_argument("--base", required=True)
    w.add_argument("--head", required=True)
    w.add_argument("--verdict", required=True)
    w.add_argument("--reviewer", required=True)
    w.add_argument("--independence", required=True)
    w.add_argument("--report")
    w.add_argument("--session", help="the reviewing session's id, for a tool that sets none in the environment")
    w.add_argument("--out", required=True)
    c = sub.add_parser("check")
    c.add_argument("receipt")
    c.add_argument("--head", required=True)
    c.add_argument("--base", required=True, help="what the change will be merged into, such as origin/main")
    c.add_argument("--repo", default=".")
    who = c.add_mutually_exclusive_group()
    who.add_argument("--as-merger", action="store_true",
                     help="refuse a receipt this session wrote (the merging session is the author)")
    who.add_argument("--author", action="append", metavar="SESSION_ID",
                     help="refuse a receipt written by this session id (repeatable)")
    s = sub.add_parser("summary")
    s.add_argument("receipt")
    args = parser.parse_args(argv)
    sys.stdout.reconfigure(errors="backslashreplace")
    try:
        if args.cmd == "write":
            return write(args)
        if args.cmd == "summary":
            print(summary(args.receipt))
            return 0
        author = set(args.author) if args.author else None
        if args.as_merger:
            author = {v for v in identity().values() if v}
            if not author:
                raise ReceiptError("this session has no id in the environment, so --as-merger cannot tell whether it "
                                   "wrote the receipt itself; name the author's session with --author")
        ok, lines = check(args.receipt, args.repo, args.head, args.base, author)
    except ReceiptError as exc:
        print(f"review-receipt: {exc}", file=sys.stderr)
        return 2
    for line in lines:
        print(f"review-receipt: {'ok' if ok else 'REFUSED'}: {line}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
