#!/usr/bin/env python3
"""Replay the counting rule (hooks/py/_counts.py) over recorded conversations and count what it catches.

hook-replay starts one process per message; this calls the rule's own functions, so a month of
conversations takes a minute. Each turn sees only what came before it, as the gate would have.
Writes totals only - no text of the conversations - so the result can be committed.

  count_rule_replay.py --days 30 --out results/count-rule_replay_30d.tsv
"""

import argparse
import glob
import os
import sys
import time

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "hooks", "py"))

from _counts import count_claims, min_count, numbers_in, split_by_source  # noqa: E402 — 경로를 넣은 뒤에만 찾는다
from _rules import found                                                  # noqa: E402
from _transcript import iter_turns_with_outputs                           # noqa: E402


def replay_session(path, totals):
    """기록 하나를 턴 차례대로 돌려 totals 에 더한다."""
    counted_before, seen_in_session = set(), set()
    for prompt, answers, outputs in iter_turns_with_outputs(path):
        for text in [prompt] + [text for _, text in outputs]:
            seen_in_session |= numbers_in(text)
        if answers:
            _, missing = split_by_source(answers[-1], prompt, outputs)
            asked = bool(found("count-question", prompt))
            caught = [claim for claim in missing if claim[0] >= (1 if asked else min_count())
                      and (asked or claim[:2] not in counted_before)]
            totals["turns"] += 1
            totals["count_claims"] += len(count_claims(answers[-1]))
            totals["claims_not_in_their_turn"] += len(missing)
            totals["claims_not_in_their_session"] += sum(claim[0] not in seen_in_session for claim in missing)
            totals["turns_sent_back"] += bool(caught)
            totals["count_questions"] += asked
            totals["count_questions_sent_back"] += bool(asked and caught)
        counted, _ = split_by_source("\n".join(answers), prompt, outputs)
        counted_before |= {claim[:2] for claim in counted}


def main():
    """지난 며칠의 기록을 모두 돌려 합계 표를 쓴다."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--projects", default=os.path.join(os.path.expanduser("~"), ".claude", "projects"))
    parser.add_argument("--days", type=float, default=30, help="conversations changed within this many days")
    parser.add_argument("--skip", action="append", default=["observer-sessions"],
                        help="leave out project folders whose name holds this (repeatable)")
    parser.add_argument("--out", required=True, help="TSV of totals")
    args = parser.parse_args()

    cutoff = time.time() - args.days * 86400
    paths = [path for path in glob.glob(os.path.join(args.projects, "*", "*.jsonl"))
             if os.path.getmtime(path) >= cutoff and not any(word in path for word in args.skip)]
    totals = dict.fromkeys(["turns", "count_claims", "claims_not_in_their_turn", "claims_not_in_their_session",
                            "turns_sent_back", "count_questions", "count_questions_sent_back"], 0)
    for path in paths:
        replay_session(path, totals)
    share = 100.0 * totals["turns_sent_back"] / totals["turns"] if totals["turns"] else 0.0
    # 표에 조건을 같이 적는다. 기록은 계속 자라서, 날짜와 기간 없이는 같은 값을 다시 낼 수 없다
    lines = ["measured_on\t%s" % time.strftime("%Y-%m-%d"), "days\t%g" % args.days, "min_count\t%d" % min_count(),
             "conversations\t%d" % len(paths)]
    lines += ["%s\t%d" % (name, count) for name, count in totals.items()] + ["turns_sent_back_percent\t%.1f" % share]
    with open(args.out, "w", encoding="utf-8") as handle:
        handle.write("\n".join(lines) + "\n")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
