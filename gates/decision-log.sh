#!/usr/bin/env bash
# Append one row to a decision log (TSV), the trail the `reflect` playbook and
# long, unattended, multi-phase or measured work keep.
#
#   decision-log.sh <logfile> <phase> <decision> <why> <evidence> <result>
#
# Columns: ts (UTC, stamped here), phase, decision, why, evidence, result. The
# header is written on first use. Append-only: a wrong row is superseded by a
# new one, never edited.
#
# Every cell stays on one line (tabs, CR and LF become spaces), a double quote
# becomes a single one (a TSV reader would otherwise unwrap `"=1"` into a
# formula, or let an unmatched `"` swallow the next rows), and a cell a
# spreadsheet would read as a formula (= + - @) gets a leading quote: evidence
# is often a PR title, a file name or model output, and the log is opened in
# spreadsheets and GitHub's table view.
#
# Adapted from pstack's show-me-your-work log.sh (cursor/plugins, MIT, d1453c11).
set -euo pipefail

if [[ $# -ne 6 ]]; then
  sed -n '5p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//' >&2
  exit 2
fi
log="$1"
shift
[[ -n "$log" ]] || { echo "decision-log: name the log file" >&2; exit 2; }
mkdir -p -- "$(dirname -- "$log")"

clean() {
  local v
  v="$(printf '%s' "$1" | tr '\t\r\n"' "   '")"
  case "$v" in
    [=+@-]*) printf "'%s" "$v" ;;
    *) printf '%s' "$v" ;;
  esac
}

# `>>` only: on a network mount `-s` can misjudge an existing log, and the cost
# of that is one stray header row, never lost rows.
if [[ ! -s "$log" ]]; then
  printf 'ts\tphase\tdecision\twhy\tevidence\tresult\n' >>"$log"
elif [[ -n "$(tail -c 1 -- "$log")" ]]; then
  printf '\n' >>"$log" # someone's editor left the last row without its newline
fi
printf '%s\t%s\t%s\t%s\t%s\t%s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" \
  "$(clean "$1")" "$(clean "$2")" "$(clean "$3")" "$(clean "$4")" "$(clean "$5")" >>"$log"
