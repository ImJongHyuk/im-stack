#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.13"
# dependencies = []
# ///
"""A review verdict bound to the patch it reviewed. Run it through scripts/review-receipt.sh.

    write --repo <checkout> --base <ref> --head <ref> --verdict <PASS|PASS+NOTES|FAIL>
          --reviewer "<runtime, model, effort>" --independence <other-runtime|single-family>
          [--report <file>] --out <receipt.json>
    check <receipt.json> --head <sha> [--base <ref>] [--as-merger]

WHY. A verdict covers a patch, not a SHA: a rebase moves every commit without
changing what was reviewed, and a one-line push after the review changes it
without changing the branch name. `scripts/patch-id.sh` existed from 2026-10-22
and the review report carried its output as text, but nothing read it back, so
a merge could cite a review of a different change (gap found 2026-10-26).
`check` is what `scripts/pr-merge-gate.sh --review` runs.

`check` passes when the verdict is PASS or PASS+NOTES and the patch-id of
merge-base(<base>, head)..head equals the recorded one. The merge gate passes
the pull request's own merge-base (from GitHub), so a review of a smaller
range than the PR -- the last commit only -- never approves the whole PR, and a
rebase that keeps the patch keeps the verdict. Test receipts are never carried
this way; the merge gate still wants a gate receipt for the exact head.

`--head` and `--base` are resolved to commits in `--repo` itself before the
shared object store is used: in a linked worktree `HEAD` is that worktree's,
never the control checkout's. Only a plain shared ref (`origin/main`,
a branch or tag name) keeps its name, so a later check follows a rebase; any
other expression (`HEAD~1`, `@{u}`, a SHA) is stored as the commit it named
(review findings N4 and R4, 2026-10-26).

The fingerprint is two parts, both of which must match. `git patch-id
--verbatim` (through patch-id.sh): file order does not matter, whitespace does,
because indentation is syntax in Python and YAML. And, for every changed
path, its blob before and after the change (`file_images`): patch-id ignores
where a hunk applies, so the same edit moved to another function kept the id
(R3), and a rebase over a main that changed the same file can end in the same
file while the PR now changes something else (T1). A rebase over commits that
touch only other files keeps both parts and so keeps the verdict; one that
touches the PR's files needs a new review.

Independence is `other-runtime` or `single-family` (another session of the same
runtime family; root AGENTS.md § Agent model choice). A receipt records who
wrote it: both CLAUDE_CODE_SESSION_ID and CODEX_THREAD_ID, because a Codex
reviewer started from a Claude Code shell inherits the Claude id. When the
merging session (`--as-merger`, which the merge gate always is) has the same
identity as the writer, the receipt is the author's own review and is refused
whatever its label. Precisely: it is the author's own review when every id the
writer carries is one the author carries. The author defaults to the merging
session; a release owner merging another session's PR names the implementing
session (its `agent-workdir.sh` OWNER `session=`) with `--author <id>`.

Exit codes: 0 pass, 1 a refusal, 2 bad input.
"""

from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

SCHEMA = "im-stack/review-receipt/v4"  # v4: patch-id plus each changed file's before and after
VERDICTS = ("PASS", "PASS+NOTES", "FAIL")
PASSING = ("PASS", "PASS+NOTES")
INDEPENDENCE = ("other-runtime", "single-family")
IDENTITY_VARS = ("CLAUDE_CODE_SESSION_ID", "CODEX_THREAD_ID")
PATCH_ID = Path(__file__).resolve().parents[1] / "patch-id.sh"


class ReceiptError(Exception):
    """Input this module cannot judge (exit 2)."""


def git(git_dir: str, *args: str) -> subprocess.CompletedProcess[str]:
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_CONFIG_")}
    return subprocess.run(["git", "-C", git_dir, *args], text=True, capture_output=True,
                          check=False, env=env)


def identity() -> dict[str, str]:
    """The session that runs this process: every runtime id it carries."""

    return {var: os.environ.get(var, "") for var in IDENTITY_VARS}


def patch_id(git_dir: str, base: str, head: str) -> tuple[str, str]:
    """(patch-id, full head sha) from scripts/patch-id.sh: one algorithm, not two."""

    proc = subprocess.run([str(PATCH_ID), git_dir, base, head], text=True,
                          capture_output=True, check=False)
    if proc.returncode != 0:
        raise ReceiptError(proc.stderr.strip() or f"patch-id.sh exit {proc.returncode}")
    pid, sha = proc.stdout.split()
    return pid, sha


def common_dir(repo: str) -> str:
    proc = git(repo, "rev-parse", "--path-format=absolute", "--git-common-dir")
    if proc.returncode != 0:
        raise ReceiptError(f"not a git checkout: {repo}")
    return proc.stdout.strip()


def file_images(git_dir: str, base: str, head: str) -> dict[str, list[str]]:
    """path -> [blob before, blob after] for every path merge-base..head changes."""

    merge_base = git(git_dir, "merge-base", base, head).stdout.strip()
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


def shared_ref(repo: str, git_dir: str, ref: str, sha: str) -> bool:
    """A plain branch, remote-tracking or tag name that names the same commit everywhere."""

    if any(ch in ref for ch in "~^@:{}") or ref.upper() == "HEAD":
        return False
    full = git(repo, "rev-parse", "--symbolic-full-name", ref).stdout.strip()
    if not full.startswith(("refs/remotes/", "refs/heads/", "refs/tags/")):
        return False
    return git(git_dir, "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}").stdout.strip() == sha


def resolve(repo: str, ref: str) -> str:
    proc = git(repo, "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}")
    if proc.returncode != 0:
        raise ReceiptError(f"{ref} is not a commit in {repo}")
    return proc.stdout.strip()


def write(args: argparse.Namespace) -> int:
    if args.verdict not in VERDICTS:
        raise ReceiptError(f"--verdict must be one of {', '.join(VERDICTS)}")
    if args.independence not in INDEPENDENCE:
        raise ReceiptError(f"--independence must be one of {', '.join(INDEPENDENCE)}")
    if not args.reviewer.strip():
        raise ReceiptError("--reviewer names the runtime, model and effort that reviewed")
    git_dir = common_dir(args.repo)
    base_sha, head_sha = resolve(args.repo, args.base), resolve(args.repo, args.head)
    pid, head = patch_id(git_dir, base_sha, head_sha)
    merge_base = git(git_dir, "merge-base", base_sha, head).stdout.strip()
    base_ref = args.base if shared_ref(args.repo, git_dir, args.base, base_sha) else base_sha
    receipt: dict[str, Any] = {
        "schema": SCHEMA,
        "git_dir": git_dir,
        "base_ref": base_ref,
        "merge_base": merge_base,
        "head_sha": head,
        "patch_id": pid,
        "file_images": file_images(git_dir, base_sha, head),
        "verdict": args.verdict,
        "reviewer": args.reviewer.strip(),
        "independence": args.independence,
        "written_by": identity(),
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
    print(f"review receipt: {out} ({args.verdict} at {head[:12]}, patch-id {pid[:12]})")
    return 0


def load(path: str) -> tuple[dict[str, Any], bytes]:
    try:
        raw = Path(path).read_bytes()
        data = json.loads(raw.decode("utf-8"))
    except (OSError, ValueError) as exc:
        raise ReceiptError(f"review receipt {path} is not readable JSON ({exc})") from exc
    if not isinstance(data, dict) or data.get("schema") != SCHEMA:
        raise ReceiptError(f"review receipt {path} is not a {SCHEMA} record")
    for key in ("git_dir", "base_ref", "head_sha", "patch_id", "verdict", "reviewer",
                "independence"):
        if not isinstance(data.get(key), str) or not data[key]:
            raise ReceiptError(f"review receipt {path} has no '{key}'")
    return data, raw


def own_review(writer: dict[str, str], author: set[str]) -> bool:
    """Every id the writer carries is one of the author's: the author wrote it."""

    ids = {str(v) for v in writer.values() if v}
    return bool(ids) and bool(author) and ids <= author


def check(path: str, head: str, base: str | None = None,
          author: set[str] | None = None) -> tuple[bool, list[str]]:
    """(passes, lines): the lines say why, one fact each.

    `base` is the range's base (the merge gate passes the PR's merge-base);
    None means the receipt's own base_ref. `author` is the set of ids of the
    session that wrote the change (the merge gate: the merging session's, or
    the ones `--author` names); None skips the self-review check, for a
    reviewer validating its own receipt. Raises ReceiptError for an unreadable
    receipt.
    """

    data, _ = load(path)
    return _check(data, head, base, author)


def _check(data: dict[str, Any], head: str, base: str | None,
           author: set[str] | None) -> tuple[bool, list[str]]:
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
                       "have another session or runtime review, or merge with --no-review "
                       "\"<reason>\"")
    if data.get("report_sha256") and Path(str(data.get("report"))).is_file():
        now = hashlib.sha256(Path(str(data["report"])).read_bytes()).hexdigest()
        if now != data["report_sha256"]:
            reasons.append(f"the review report {data['report']} changed after the verdict")
    if reasons:
        return False, reasons

    git_dir = data["git_dir"]
    base = base or data["base_ref"]
    for ref in (head, base):
        if git(git_dir, "cat-file", "-e", f"{ref}^{{commit}}").returncode != 0:
            return False, [f"{ref} is not in {git_dir}; fetch it there, then re-run"]
    try:
        pid, full_head = patch_id(git_dir, base, head)
    except ReceiptError as exc:
        return False, [f"cannot compute the patch-id of {head[:12]}: {exc}"]
    reviewed_images = data.get("file_images")
    if not isinstance(reviewed_images, dict):
        return False, ["the receipt records no file_images; write it again with this version"]
    try:
        now_images = file_images(git_dir, base, head)
    except ReceiptError as exc:
        return False, [str(exc)]
    if now_images != reviewed_images:
        moved = sorted(p for p in set(now_images) | set(reviewed_images)
                       if now_images.get(p) != reviewed_images.get(p))
        return False, [f"the changed files differ from what was reviewed ({', '.join(moved[:5])}); "
                       "review the change again"]
    if pid != data["patch_id"]:
        return False, [f"the reviewed patch is not this change: patch-id {data['patch_id'][:12]} "
                       f"(reviewed at {data['head_sha'][:12]}) vs {pid[:12]} for "
                       f"{base[:12]}..{full_head[:12]}; review the change again, or fetch a "
                       "stale base"]
    label = f"{data['verdict']} by {data['reviewer']} ({data['independence']})"
    where = ("at this exact head" if data["head_sha"] == full_head
             else f"at {data['head_sha'][:12]}; same patch-id now at {full_head[:12]}")
    return True, [f"{label}, patch-id {pid[:12]} {where}"]


def summary(path: str) -> str:
    """Public proof only; bind the original private receipt without exporting its metadata."""

    return _summary(*load(path))


def _summary(data: dict[str, Any], raw: bytes) -> str:
    for key in ("head_sha", "patch_id"):
        if len(data[key]) != 40 or any(c not in "0123456789abcdef" for c in data[key]):
            raise ReceiptError(f"cannot publish noncanonical {key}: "
                               "expected a full lowercase SHA-1 fingerprint")
    digest = hashlib.sha256(raw).hexdigest()
    return (f"Review: {data['verdict']}, patch-id {data['patch_id']}, "
            f"reviewed at {data['head_sha']}, receipt-sha256 {digest}")


def check_with_summary(path: str, head: str, base: str,
                       author: set[str]) -> tuple[bool, list[str], str]:
    """Validate and summarize the same receipt snapshot for the merge gate."""

    data, raw = load(path)
    ok, lines = _check(data, head, base, author)
    return ok, lines, _summary(data, raw) if ok else ""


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
    w.add_argument("--out", required=True)
    c = sub.add_parser("check")
    c.add_argument("receipt")
    c.add_argument("--head", required=True)
    c.add_argument("--base")
    c.add_argument("--as-merger", action="store_true",
                   help="also refuse a receipt this session wrote (the merge gate does this)")
    args = parser.parse_args(argv)
    try:
        if args.cmd == "write":
            return write(args)
        mine = {v for v in identity().values() if v}
        ok, lines = check(args.receipt, args.head, args.base, mine if args.as_merger else None)
    except ReceiptError as exc:
        print(f"review-receipt: {exc}", file=sys.stderr)
        return 2
    for line in lines:
        print(f"review-receipt: {'ok' if ok else 'REFUSED'}: {line}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
