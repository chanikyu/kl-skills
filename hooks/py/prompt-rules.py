#!/usr/bin/env python3
"""UserPromptSubmit gate: attach the person's own rules at the moment their words call for them.

A rules file read at the start of a session drifts out of mind in a long one; the person's
mistake log grew to 94 lines that way (2026-09 to 2026-11). This gate reads each message and:

  1. attaches the rules whose trigger words appear in it (hooks/data/prompt-rules.tsv),
     at most MAX_RULES per message so the reminder stays readable;
  2. when the message scolds the last answer (the 'complaint' phrases in rule-phrases.tsv),
     replays the person's earlier messages word for word, so the model re-reads what was
     actually asked instead of defending what it did. From the second scolding in a session
     it also says: stop, report the cause and the fix, and resume only when approved;
  3. says to count with a command when the message asks for a count, with the same phrases the
     counting rule of answer-check uses (_counts.py);
  4. writes the session state the tool gates read (_rules.state_path): the message, whether
     the person writes Korean, and whether code was asked for in the reply. A Bash call cannot
     afford to read a 56 MB transcript; this gate sees the message directly.

Asked for on 2026-12-03: turn the CLAUDE.md mistake log into hooks.
"""

import json
import os
import re
import sys

from _hook_output import is_machine_prompt, read_payload, tell_model
from _rules import (CODE_REPLY_KEEP_PROMPTS, DATA_DIR, TAIL_BYTES, code_reply_switch, found, read_state,
                    write_state, writes_korean)
from _transcript import last_answer

RULES_FILE = os.path.join(DATA_DIR, "prompt-rules.tsv")
MAX_RULES = 3            # 한 메시지에 붙이는 규칙 수. 더 붙이면 읽히지 않는다
KEPT_PROMPTS = 4         # 상태에 남기는 앞선 메시지 수(나무랄 때 그대로 다시 보여 준다)
PROMPT_CHARS_KEPT = 600  # 앞선 메시지 하나를 남기는 길이. 지시문은 대개 이 안에 든다
ANSWER_CHARS_KEPT = 1500  # 앞 답의 끝을 남기는 길이. '커밋할까요?' 같은 물음은 답 끝에 온다


def load_rules():
    """[(이름, 정규식, 규칙 글)]. 파일이 없으면 빈 목록."""
    rules = []
    try:
        with open(RULES_FILE, encoding="utf-8") as handle:
            for line in handle:
                cells = line.rstrip("\n").split("\t")
                if line.startswith("#") or len(cells) < 3:
                    continue
                rules.append((cells[0], re.compile(cells[1], re.IGNORECASE), cells[2]))
    except OSError:
        return []
    return rules


def next_state(state, prompt, previous_answer=""):
    """새 메시지를 받아 세션 상태를 갱신한 새 사전을 돌려준다. 턴마다 세는 값은 0으로 돌린다.

    previous_answer 는 이 메시지 바로 앞의 답이다. '커밋할까요?' 에 '응' 이라 답한 것을 tool-guard 가
    허락으로 읽으려면 그 물음이 있어야 한다.
    """
    # 세션에서 한 번이라도 한국어로 썼으면 끝까지 한국어 사용자로 본다. 영어 오류 기록만 붙여 넣은 메시지
    # 뒤에 영어로 답해도 잡아야 한다(2026-12-03 사용자 결정 — 전역 언어 훅은 늘 검사했다).
    korean = True if state.get("korean") is True else writes_korean(prompt)
    switch = code_reply_switch(prompt)
    code_reply, age = state.get("code_reply"), int(state.get("code_reply_age") or 0) + 1
    if switch == "on":
        code_reply, age = prompt[:PROMPT_CHARS_KEPT], 0
    elif switch == "off" or age > CODE_REPLY_KEEP_PROMPTS:
        code_reply = None
    recent = (list(state.get("recent_prompts") or []) + [prompt[:PROMPT_CHARS_KEPT]])[-(KEPT_PROMPTS + 1):]
    complained = found("complaint", prompt)
    return dict(state,
                prompt=prompt,
                previous_answer=previous_answer[-ANSWER_CHARS_KEPT:],
                # 짧은 말("응")로는 언어를 못 가린다 — 그때는 앞서 가린 값을 이어 쓴다
                korean=korean if korean is not None else state.get("korean"),
                code_reply=code_reply,
                code_reply_age=age,
                recent_prompts=recent,
                complaints=int(state.get("complaints") or 0) + (1 if complained else 0),
                agents_this_turn=0)


def complaint_note(state, complained):
    """나무라는 메시지에 붙일 글: 앞선 사용자 말을 그대로, 두 번째부터는 멈추라는 말까지."""
    earlier = [text for text in state.get("recent_prompts", [])[:-1] if text.strip()]
    lines = ["prompt-rules: 사용자가 앞 답을 나무랐다('%s'). 하던 방식을 지키려 하지 말고," % complained,
             "  사용자의 앞선 말을 낱말 단위로 다시 읽어, 한 일과 하나씩 대조해 빠뜨리거나 좁게 읽은 것을 찾는다."]
    if earlier:
        lines.append("  사용자의 앞선 메시지(오래된 것부터):")
        lines.extend("    > " + text.replace("\n", " ")[:PROMPT_CHARS_KEPT] for text in earlier)
    if state.get("complaints", 0) >= 2:
        lines.append("  이 세션 %d번째 지적이다. 하던 일을 멈추고 (1) 무엇을 어떻게 잘못 읽었는지 (2) 재발 방지를"
                     " 먼저 보고한 뒤, 사용자가 승인하면 다시 시작한다." % state["complaints"])
    return "\n".join(lines)


def main():
    """규칙을 붙이고 세션 상태를 적는다. 늘 0으로 끝난다."""
    raw_payload = read_payload()
    try:
        event = json.loads(raw_payload) if raw_payload.strip() else {}
    except ValueError:
        return 0
    prompt = str(event.get("prompt") or "") if isinstance(event, dict) else ""
    # 작업 끝 알림처럼 기계가 보낸 글은 사람 말이 아니다. 상태도 규칙도 건드리지 않는다.
    if not prompt.strip() or is_machine_prompt(prompt) or found("not-a-person", prompt):
        return 0
    session_id = event.get("session_id")
    transcript = event.get("transcript_path") if isinstance(event.get("transcript_path"), str) else ""
    state = next_state(read_state(session_id), prompt, last_answer(transcript, TAIL_BYTES) if transcript else "")
    write_state(session_id, state)

    notes = []
    complained = found("complaint", prompt)
    if complained:
        notes.append(complaint_note(state, complained))
    matched = [text for name, pattern, text in load_rules() if pattern.search(prompt)]
    if matched:
        notes.append("prompt-rules: 이 메시지에 걸린 규칙\n" + "\n".join("  - " + text for text in matched[:MAX_RULES]))
    if state.get("code_reply") and code_reply_switch(prompt) == "on":
        notes.append("prompt-rules: 코드를 답글로 달라는 요청이다. 답글에 코드 블록으로 쓰고(줄은 짧게, 주석은 따로 줄),"
                     " 파일·%%writefile·시험 스크립트를 만들지 않는다. 확인이 필요하면 '돌려서 확인할까요' 를 먼저 묻는다.")
    # 답을 쓴 뒤 막히면 한 번 더 써야 한다. 개수를 묻는 순간에 일러 두면 그 한 번을 아낀다(_counts.py 와 같은 말투 목록)
    if found("count-question", prompt):
        notes.append("prompt-rules: 개수를 묻는 말이다. 기억이나 눈대중으로 답하지 말고 지금 명령으로 세어, 값과 함께 무엇을"
                     " 어떤 조건으로 셌는지 말한다. 합계·차이도 명령으로 계산한다. 셀 수 없으면 '어림' 이라고 밝힌다"
                     " (방법: kl-skills:count-by-command).")
    if notes:
        tell_model("UserPromptSubmit", "\n".join(notes))
    return 0


if __name__ == "__main__":
    sys.exit(main())
