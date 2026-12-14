"""The counting rule answer-check runs at Stop: a count said for the first time must have been counted.

A language model does not count; it predicts the next words. A count it reads off a long list,
adds up in its head or recalls from earlier in the conversation can differ every time it is asked.
A command gives the same value for the same input. So every "<number><counter word>" in the answer
is looked up in what this turn produced — command output, opened files, subagent reports, the
person's own message. A number found nowhere there goes back once, to be counted now, read from
the file that holds it, or labelled as an estimate.

Repeating a count is fine when an earlier turn counted it and said the same number with the same
counter word: the same value twice is not the problem, a value that changes is. When the person
asks for a count, though, it is counted again — what it counts may have changed since.

Earlier command output by itself is not a source. A long session has nearly every number in it
somewhere: over 30 days of real answers 1,708 of 7,812 counts were missing from their turn, but
only 51 from their whole session (results/count-rule_replay_30d_20261214.tsv). With the rule as it
is now, 277 of 1,943 answers (14.3%) would have gone back once.

What is not looked up, because it is not a count someone made: numbers in code, backticks and quotes,
limits ("최대 30줄"), labelled estimates ("약 90개"), examples ("예를 들어 30명"). Numbers under
KL_COUNT_MIN (default 10) are looked up only when the person asked for a count: small numbers turn
up by chance in any output, so finding or missing one says little.

Counter words and the exempting phrases are data: hooks/data/rule-phrases.tsv, names count-*.
Asked for on 2026-12-14: "숫자는 항상 명령으로 세도록 강제".
"""

import os
import re

from _rules import CODE_BLOCK, INLINE_CODE, found, phrases
from _transcript import iter_turns_with_outputs

MIN_COUNT_ENV = "KL_COUNT_MIN"
DEFAULT_MIN_COUNT = 10
MAX_SHOWN = 4        # 돌려보낼 때 보여 줄 개수 수. 더 많으면 나머지는 수만 덧붙인다
CONTEXT_CHARS = 14   # 걸린 개수 앞에서 같이 보여 줄 글자 수 — 무엇의 개수인지 알아볼 만큼
# 15자리까지만 수로 본다. 그보다 긴 숫자열은 개수가 아니라 해시·자료이고, 4300자리를 넘으면 int() 가 죽는다(3.11+)
WHOLE_NUMBER = r"\d{1,3}(?:,\d{3}){1,4}|\d{1,15}"
NUMBER_IN_OUTPUT = re.compile(r"(?<!\d)(?:%s)(?!\d)" % WHOLE_NUMBER)
# 따옴표 안은 누군가의 말이나 보기를 옮긴 것이지 내가 센 값이 아니다
QUOTED = re.compile(r"\"[^\"\n]*\"|“[^”\n]*”|「[^」\n]*」")
# Read 도구는 줄마다 번호를 붙여 준다. 그 번호는 '○행' 의 근거일 뿐, 다른 것의 개수가 아니다
READ_LINE_NUMBER = re.compile(r"^\s*(\d+)(?:\t|→)", re.MULTILINE)


def min_count():
    """묻지 않은 개수를 찾아보는 가장 작은 값. 환경 변수가 숫자가 아니면 기본값."""
    try:
        return int(os.environ.get(MIN_COUNT_ENV, DEFAULT_MIN_COUNT))
    except ValueError:
        return DEFAULT_MIN_COUNT


def numbers_in(text):
    """글 속 정수들의 집합. 쉼표는 뺀다(10,543 과 10543 은 같은 수)."""
    return {int(match.group(0).replace(",", "")) for match in NUMBER_IN_OUTPUT.finditer(text or "")}


def sources(outputs, prompt):
    """(이번 턴에 나온 수, 연 파일의 줄 번호). outputs 는 [(도구 이름, 출력 글)] 이다."""
    seen, line_numbers = numbers_in(prompt), set()
    for tool, text in outputs:
        if tool == "Read":
            line_numbers.update(int(number) for number in READ_LINE_NUMBER.findall(text))
            text = READ_LINE_NUMBER.sub("", text)
        seen |= numbers_in(text)
    return seen, line_numbers


def count_claims(answer):
    """답에서 센 값으로 말한 것 [(수, 세는 말, 보여 줄 글)]. 어림·한도·보기는 뺀다."""
    unit = phrases().get("count-unit")
    if not unit:
        return []
    claim = re.compile(r"(?<![\d.,:/~\-–—#A-Za-z])(%s)\s?(%s)" % (WHOLE_NUMBER, unit.pattern), re.IGNORECASE)
    claims = []
    for line in QUOTED.sub(" ", INLINE_CODE.sub(" ", CODE_BLOCK.sub(" ", answer or ""))).splitlines():
        if found("count-soft-line", line):
            continue
        for match in claim.finditer(line):
            if found("count-soft-before", line[:match.start()]) or found("count-soft-after", line[match.end():]):
                continue
            shown = line[max(0, match.start() - CONTEXT_CHARS):match.end()].strip(" |*-")
            claims.append((int(match.group(1).replace(",", "")), match.group(2), shown))
    return claims


def split_by_source(answer, prompt, outputs):
    """답의 개수를 (근거 있는 것, 없는 것) 으로 나눈다. 둘 다 [(수, 세는 말, 보여 줄 글)]."""
    seen, line_numbers = sources(outputs, prompt)
    counted, missing = [], []
    for claim in count_claims(answer):
        number, unit, _ = claim
        known = number in seen or (found("count-line-unit", unit) and number in line_numbers)
        (counted if known else missing).append(claim)
    return counted, missing


def counted_before(transcript):
    """앞 턴에서 센 뒤 말한 개수들 {(수, 세는 말)}. 세지 않고 말한 것은 다시 말해도 근거가 되지 않는다."""
    said, newest = set(), set()
    for prompt, answers, outputs in iter_turns_with_outputs(transcript):
        # 마지막으로 읽은 턴은 이번 턴일 수 있으니, 다음 턴이 나온 뒤에야 앞 턴으로 넣는다
        said |= newest
        counted, _ = split_by_source("\n".join(answers), prompt, outputs)
        newest = {(number, unit) for number, unit, _ in counted}
    return said


def counts_without_source(answer, transcript):
    """센 적 없는 개수들의 보여 줄 글. 기록을 못 읽으면 판정할 수 없으므로 빈 목록 — 막지 않는다."""
    if not count_claims(answer):
        return []   # 개수를 말하지 않은 답이면 기록을 읽을 일도 없다
    this_turn = None
    for this_turn in iter_turns_with_outputs(transcript):
        pass
    if this_turn is None:
        return []
    prompt, _, outputs = this_turn
    asked = bool(found("count-question", prompt))
    smallest = 1 if asked else min_count()
    missing = [claim for claim in split_by_source(answer, prompt, outputs)[1] if claim[0] >= smallest]
    # 앞 턴들은 걸린 것이 있을 때만 견준다 — 긴 세션에서는 그것도 일이다
    if missing and not asked:
        before = counted_before(transcript)
        missing = [claim for claim in missing if (claim[0], claim[1]) not in before]
    return list(dict.fromkeys(shown for _, _, shown in missing))


def count_problem(answer, transcript):
    """answer-check 에 넣을 지적 한 덩이. 걸린 것이 없으면 빈 글."""
    missing = counts_without_source(answer, transcript)
    if not missing:
        return ""
    listed = ", ".join("'%s'" % shown for shown in missing[:MAX_SHOWN])
    if len(missing) > MAX_SHOWN:
        listed += " 외 %d곳" % (len(missing) - MAX_SHOWN)
    return ("명령으로 세지 않은 개수가 있다: %s\n"
            "   이번 턴의 명령 출력·연 파일·사용자 말에 없고, 앞에서 세어 말한 적도 없는 수다. 기억하거나 머리로 더한 값은 물을 때마다 달라진다.\n"
            "   지금 명령으로 세거나(합계도 명령으로), 그 값이 적힌 파일을 열어 옮긴다. 셀 수 없으면 '약·어림' 이라고 밝힌다"
            " (방법: kl-skills:count-by-command)." % listed)
