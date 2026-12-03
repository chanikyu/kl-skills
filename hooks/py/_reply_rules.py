"""Answer rules answer-check runs at Stop, taken from the person's mistake log (2026-09 to 2026-11).

Each rule reads the finished turn and names one way an answer failed the person before:

  language        the turn was written to a Korean speaker mostly in another language (8 times)
  yes-no first    a yes/no question was answered without a yes or no first (11-16, 11-20)
  deferred        requested work was put off to "a later step" without asking (11-16 twice, 09-24)
  found w/o fix   a "따로 발견한 것" list with no proposal per item (11-04 "그래서 뭐 어떻게 고치라는거야?")
  code in reply   code was asked for in the reply and none came, or it came as %%writefile cells (10-20, 10-30)
  unverified done code was changed, nothing ran after the last change, and the answer says done (09-24, 10-06, 11-17)
  asked again     a question the person already answered is asked again (10-15, 10-16, 11-24)

answer-check blocks once with all findings together, so a retry always ends the turn.
"""

import difflib
import os
import re

from _rules import code_extensions, code_reply_switch, found, not_in_korean, writes_korean
from _work_files import is_work_file

EDIT_TOOLS = {"Write": "file_path", "Edit": "file_path", "MultiEdit": "file_path", "NotebookEdit": "notebook_path"}
CODE_FENCE = re.compile(r"^\s*```", re.MULTILINE)
WRITEFILE_CELL = re.compile(r"^\s*%%writefile\b", re.MULTILINE)
SENTENCE_END = re.compile(r"(?<=[.?!？。])\s+|\n+")
MARKDOWN_LEAD = re.compile(r"^[\s>#*_\-|]+|^(결론(부터)?(\s*말하면)?|답|짧게|요약)\s*[:：]\s*")
BULLET = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+(.*)$")
HEADING_LINE = re.compile(r"^\s*(#{1,6}\s|\*\*[^*]+\*\*\s*$)")
# 같은 질문으로 볼 닮은 정도. tool-guard 의 질문 창 판정과 같은 값이다.
SAME_QUESTION_RATIO = 0.8
MIN_QUESTION_CHARS = 10   # 이보다 짧은 물음("맞죠?")은 우연히 닮기 쉬워 견주지 않는다
FIRST_LINE_CHARS = 60     # 예/아니요를 찾는 첫 줄 앞부분의 길이


def first_line(text):
    """답의 첫 글 줄. 마크다운 머리표와 '결론:' 같은 앞말은 걷어 낸다."""
    for line in (text or "").splitlines():
        stripped = MARKDOWN_LEAD.sub("", line).strip()
        if stripped:
            return stripped
    return ""


def first_sentence(text):
    """첫 줄의 첫 문장(앞부분만). 예/아니요 판정 말은 여기 있어야 '먼저 답했다' 고 본다."""
    line = first_line(text)[:FIRST_LINE_CHARS]
    return SENTENCE_END.split(line, 1)[0] if line else ""


def is_yes_no_question(prompt):
    """마지막 문장이 물음표로 끝나고 의문사가 없으면 예/아니요 질문이다."""
    sentences = [part.strip() for part in SENTENCE_END.split((prompt or "").strip()) if part.strip()]
    last = sentences[-1] if sentences else ""
    return bool(re.search(r"[?？]\s*$", last)) and not found("wh-word", last)


def found_items(answer):
    """'따로 발견한 것' 아래의 항목들. 한 항목은 맨 앞 글머리표 줄과 그 아래 들여 쓴 줄·이어진 줄을 합친 것이다."""
    items, inside = [], False
    for line in answer.splitlines():
        if found("found-heading", line):
            inside = True
            continue
        # 다음 제목이 나오면 그 목록은 끝난다
        if inside and HEADING_LINE.match(line):
            inside = False
        if not inside or not line.strip():
            continue
        bullet = BULLET.match(line)
        # 들여 쓰지 않은 글머리표가 새 항목이다. 들여 쓴 글머리표와 이어진 줄은 앞 항목의 고칠 방법일 수 있다
        if bullet and not line[:1].isspace():
            items.append(bullet.group(1).strip())
        elif items:
            items[-1] += " " + line.strip()
    return items


def found_items_without_fix(answer):
    """'따로 발견한 것' 아래 항목 가운데 '이렇게 하자' 가 없는 것."""
    return [item for item in found_items(answer) if not found("fix-proposal", item)]


def unverified_code_change(tool_calls):
    """코드 파일을 고친 뒤 아무 명령도 돌리지 않았나. 고친 마지막 코드 파일 이름(없으면 None)."""
    extensions, last_edit, ran_after = code_extensions(), None, False
    for name, tool_input in tool_calls:
        path = str(tool_input.get(EDIT_TOOLS[name]) or "") if name in EDIT_TOOLS else ""
        if path and os.path.splitext(path)[1].lower() in extensions and is_work_file(path):
            last_edit, ran_after = path, False
        elif name == "Bash" and last_edit:
            ran_after = True
    return os.path.basename(last_edit) if last_edit and not ran_after else None


def questions_in(text):
    """글 속의 물음 문장들(물음표로 끝나는 것)."""
    return [part.strip() for part in SENTENCE_END.split(text or "")
            if part.strip().endswith(("?", "？")) and len(part.strip()) >= MIN_QUESTION_CHARS]


def asked_before(answer, turns, answered):
    """이번 답의 물음 가운데 이미 답을 받은 물음과 닮은 것 (이번 물음, 앞 물음, 그때 받은 답). 없으면 None."""
    earlier = list(answered)
    # 글로 물은 것: 앞 답의 물음 뒤에 사람 메시지가 왔으면 답을 받은 것이다
    for index in range(len(turns) - 1):
        role, text = turns[index]
        next_role, next_text = turns[index + 1]
        if role == "assistant" and next_role == "user":
            earlier.extend((question, next_text) for question in questions_in(text))
    for question in questions_in(answer):
        for previous, reply in earlier:
            if difflib.SequenceMatcher(None, previous, question).ratio() >= SAME_QUESTION_RATIO:
                return question, previous, reply
    return None


def reply_problems(answer, turn_text, prompt, state, tool_calls, turns, answered, changed_work):
    """답 규칙에 걸린 것들 [글]. 하나도 없으면 빈 목록."""
    problems = []
    # 언어는 이번 턴 글 전체로 본다 — 도구 사이 안내가 영어였던 턴도 지적받았다(2026-11-16, 11-25)
    korean = state.get("korean") if state.get("korean") is not None else writes_korean(prompt)
    english, share = not_in_korean(turn_text)
    if korean and english:
        problems.append("이번 턴의 글이 한국어가 아니다(한글 %d%%). 사용자는 한국어로 쓴다 — 코드·경로는 그대로 두고"
                        " 같은 내용을 한국어로 다시 쓴다. 첫 문장과 표 머리글부터 한국어인지 확인한다." % round(share * 100))
    # 파일을 고친 턴은 작업 보고(1단계 '작업 결과')로 시작해야 해서, 예/아니요 첫 줄 규칙을 걸지 않는다
    if not changed_work and is_yes_no_question(prompt) and not found("yes-no-lead", first_sentence(answer)):
        problems.append("예/아니요로 답할 질문이다. 첫 줄을 '네'·'아니요'(또는 '일부만')로 시작하고 근거를 한 줄 붙인다."
                        " 자리만 있고 동작하지 않으면 '아니요, 동작하지 않습니다' 로 시작한다.")
    # '나중에·우선 ○○만' 처럼 사용자가 먼저 미뤄도 된다고 했으면 미룬 말이 있어도 그대로 둔다
    deferred = found("defer", answer)
    if deferred and not found("defer-approved", prompt):
        problems.append("일을 미뤘다('%s'). 사용자는 미뤄도 된다고 하지 않았다 — 요청 항목은 이번에 다 한다."
                        " 꼭 미뤄야 하면 하기 전에 '지금 할 것/미룰 것(이유)' 을 묻고 답을 받는다." % deferred)
    missing = found_items_without_fix(answer)
    if missing:
        problems.append("'따로 발견한 것' 의 항목에 고칠 방법이 없다: %s\n   항목마다 '이렇게 고치자(무엇을 바꾸고 무엇으로"
                        " 확인)' 또는 '그대로 두자(이유)' 를 붙이고, 추천 하나를 골라 묻는다." % " / ".join(item[:40] for item in missing[:3]))
    if code_reply_switch(prompt) == "on" and not CODE_FENCE.search(answer):
        problems.append("사용자가 코드를 답글로 달라고 했는데 답에 코드 블록이 없다. 답글에 ``` 코드 블록으로 쓴다.")
    if state.get("code_reply") and WRITEFILE_CELL.search(answer):
        problems.append("셀 코드에 %%writefile 이 있다. 셀 안에서 함수를 정의하고 바로 실행하게 쓴다 — 파일로 나눌 이유가"
                        " 있으면 먼저 묻는다.")
    # 확인 못 했다고 스스로 밝힌 답은 정직한 보고다 — 막지 않는다
    edited = unverified_code_change(tool_calls)
    if edited and found("done-claim", answer) and not found("unverified", answer):
        problems.append("%s 를 고친 뒤 아무것도 돌려 보지 않고 '%s' 라고 했다. 시험·실행으로 확인하고 그 결과를 쓰거나,"
                        " 못 했으면 '확인 못 함(이유)' 이라고 쓴다." % (edited, found("done-claim", answer)))
    repeated = asked_before(answer, turns, answered)
    if repeated:
        question, previous, reply = repeated
        problems.append("이미 물어 답을 받은 것을 또 묻는다: '%s'\n   앞서 '%s' 에 사용자는 '%s' 라고 답했다."
                        " 그 답 위에서 진행하고, 다시 묻지 않는다." % (question[:80], previous[:80], reply[:80]))
    return problems
