#!/usr/bin/env python3
"""PreToolUse gate: stop the tool calls the person did not ask for, before they run.

Each rule comes from a correction the person had to make more than once (their mistake log,
2026-09 to 2026-11). A rule written in CLAUDE.md is read once and forgotten in a long session;
this gate runs on every call. What it does:

  ask   (the person decides in the permission prompt, auto mode included)
        - commit, push, PR, release and deploy commands when the latest message did not ask for
          them (hooks/data/tool-guard.tsv 'ship' rows). "응" to an answer that asked "커밋할까요?" counts.
        - irreversible commands: rm outside temp folders, git reset --hard / clean -f / push --force,
          find -delete, killall, dropping tables ('destructive' rows)
        - the 6th and later subagent of one message (KL_AGENT_TURN_LIMIT)
  deny  (Claude reads the reason and does it the right way)
        - git add -A / . / a folder, git commit -a: files are named one by one
        - writing a code file while the person asked for code in the reply ("코드만 알려줘")
        - a question window that points at text above it ("위의 까닭으로…"), or repeats a
          question the person already answered
        - a third external review (Codex) in one session unless the message asks for it
  note  (added to Claude's context, nothing blocked)
        - the progress note just written to a Korean speaker was not in Korean

What the person said comes from the session state prompt-rules writes (_rules.read_state); the
transcript is read only from its tail, or whole for the rare question window.
"""

import difflib
import json
import os
import re
import sys
import tempfile

from _hook_output import read_payload
from _rules import (TAIL_BYTES, code_extensions, found, not_in_korean, read_state, tool_guard_rows,
                    write_state)
from _shell import commands, walk
from _transcript import answered_questions, turn_events

AGENT_TURN_LIMIT_ENV = "KL_AGENT_TURN_LIMIT"
OFF_SWITCH_ENV = "KL_TOOL_GUARD"   # 0 이면 이 게이트를 끈다(자동 작업을 돌리는 프로젝트용)
# 사람이 묻는 창을 스스로 끈 모드. 여기서 묻기(ask)를 내면 아무도 답할 수 없다 — -p 실행에서는 그대로 거절이 된다.
# 이 모드에서는 막지도 묻지도 않고 알림으로만 남긴다(자동 봇이 커밋하다 멈추지 않게).
NO_PROMPT_MODES = {"bypassPermissions", "dontAsk"}
# 한 메시지에서 묻지 않고 부를 하위 작업자 수. 2026-10-12 회차마다 5명씩 상한 없이 돌려 약 1,200만 토큰을 썼다 —
# 5명 한 회차까지는 그대로 두고, 그 위는 사용자가 정한다.
DEFAULT_AGENT_TURN_LIMIT = 5
# 외부 검수(코덱스)는 세션당 이만큼. 2026-09-28 상한 없이 걸었다가 5번 시작·사용량 초과("코덱스 검수를 몇 번해???").
CODEX_SESSION_LIMIT = 2
CODEX_ASKED = re.compile(r"코덱스|codex|검수", re.IGNORECASE)
# 앞서 답을 받은 질문과 이만큼 닮으면 같은 질문이다(difflib 0~1). 머리말이 같고 묻는 것이 다른 두 질문이 0.7 안팎이었다.
SAME_QUESTION_RATIO = 0.8
AGENT_TOOLS = {"Agent", "Task"}
EDIT_TOOLS = {"Write": "file_path", "Edit": "file_path", "MultiEdit": "file_path", "NotebookEdit": "notebook_path"}
# git add 에서 '전부' 를 뜻하는 인자. 폴더 이름도 전부로 본다(아래에서 따로 본다).
ADD_EVERYTHING = {"-A", "--all", ".", "-u", "--update", ":/", ":/.", "*"}
GIT_PREFIX = re.compile(r"^git(?: (?:-C|-c|--git-dir|--work-tree|--namespace) \S+| --[\w-]+(?:=\S+)?)* ")
REDIRECT = re.compile(r"^\d*>>?(.*)$")
QUESTION_CHARS = 90   # 이유에 다시 보여 줄 앞선 질문의 길이


def temp_roots():
    """지워도 묻지 않는 자리: 시스템 임시 폴더들. 경로는 실제 경로로 견준다(/tmp → /private/tmp)."""
    roots = {tempfile.gettempdir(), "/tmp", "/var/folders", os.environ.get("TMPDIR") or ""}
    return [os.path.realpath(root) for root in roots if root]


def resolve(path, cwd):
    """명령 인자 경로를 절대 경로로. ~ 와 상대 경로를 푼다."""
    path = os.path.expanduser(path)
    return os.path.realpath(path if os.path.isabs(path) else os.path.join(cwd or os.getcwd(), path))


def ship_approved(approval, state):
    """마지막 사람 메시지가 이 일을 시켰나. '응' 같은 짧은 승낙은 바로 앞 답이 그 일을 물었을 때만 센다."""
    pattern = re.compile(approval, re.IGNORECASE)
    prompt = str(state.get("prompt") or "")
    if pattern.search(prompt):
        return True
    return bool(found("affirmative", prompt) and pattern.search(str(state.get("previous_answer") or "")))


def rm_targets_at_risk(words, cwd):
    """rm 의 대상 가운데 임시 폴더 밖이고 다시 생기는 것도 아닌 것. 변수·패턴은 못 풀어 위험으로 본다."""
    safe = [pattern for kind, _, pattern, _ in tool_guard_rows() if kind == "rm-safe"]
    roots, risky, options_over = temp_roots(), [], False
    for word in words[1:]:
        if word == "--":
            options_over = True
            continue
        if word.startswith("-") and not options_over:
            continue
        # $변수·`명령` 은 어디를 가리킬지 모른다 — 위험으로 본다
        if "$" in word or "`" in word:
            risky.append(word)
            continue
        real = resolve(word, cwd)
        inside_temp = any(real == root or real.startswith(root + os.sep) for root in roots)
        if not inside_temp and not any(pattern.search(word.rstrip("/")) for pattern in safe):
            risky.append(word)
    return risky


def git_add_everything(joined, cwd):
    """git add 가 파일 대신 '전부' 나 폴더를 올리면 그 인자, git commit -a 면 그 옵션. 아니면 None."""
    prefix = GIT_PREFIX.match(joined + " ")
    if not prefix:
        return None
    rest = (joined + " ")[prefix.end():].split()
    if rest[:1] == ["add"]:
        for word in rest[1:]:
            if word in ADD_EVERYTHING or (not word.startswith("-") and os.path.isdir(resolve(word, cwd))):
                return word
    if rest[:1] == ["commit"]:
        for word in rest[1:]:
            if word == "--all" or re.match(r"^-[A-Za-z]*a[A-Za-z]*$", word):
                return word
    return None


def written_code_files(words):
    """명령이 > · >> · tee 로 써 넣는 파일 가운데 코드 파일."""
    targets, extensions = [], code_extensions()
    for index, word in enumerate(words):
        redirect = REDIRECT.match(word)
        if redirect:
            targets.append(redirect.group(1) or (words[index + 1] if index + 1 < len(words) else ""))
    if words[0] == "tee":
        targets.extend(word for word in words[1:] if not word.startswith("-"))
    return [target for target in targets if os.path.splitext(target)[1].lower() in extensions]


def bash_findings(command, cwd, state):
    """Bash 명령 하나에 대한 판정 [(결정, 까닭)]."""
    findings = []
    rows = tool_guard_rows()
    # 명령 글 전체가 아니라 실제로 도는 명령 하나씩 본다. 커밋 메시지 안의 'push' 같은 글은 명령이 아니다.
    for words, cwd in walk(command, cwd):
        joined = " ".join(words)
        shown = joined if len(joined) <= 120 else joined[:117] + "…"
        for kind, label, pattern, fourth in rows:
            if not pattern.match(joined):
                continue
            if kind == "ship" and not ship_approved(fourth, state):
                findings.append(("ask", "kl-skills: 이번 메시지에 '%s' 요청이 없습니다. 실행할까요? → %s" % (label, shown)))
            elif kind == "destructive":
                findings.append(("ask", "kl-skills: %s — %s. 실행할까요? → %s" % (label, fourth, shown)))
        # rm 은 표의 정규식이 아니라 대상 경로로 가른다 — 임시 폴더 안을 지우는 것까지 물으면 게이트가 꺼진다
        if words[0] == "rm":
            risky = rm_targets_at_risk(words, cwd)
            if risky:
                findings.append(("ask", "kl-skills: 임시 폴더 밖을 지웁니다(대상: %s). 되돌릴 수 없습니다. 실행할까요? → %s"
                                 % (", ".join(risky[:5]), shown)))
        everything = git_add_everything(joined, cwd)
        if everything:
            findings.append(("deny", "tool-guard: '%s' 는 파일을 한꺼번에 올린다. git status --short 로 대상을 보고,"
                                     " 올릴 파일 이름을 하나씩 적어 git add 한다(검토 중인 파일이 섞여 커밋된 일이 있다)."
                                     % everything))
        if state.get("code_reply"):
            files = written_code_files(words)
            if files:
                findings.append(("deny", code_reply_reason(state, files[0])))
    return findings


def code_reply_reason(state, path):
    """코드를 답글로 달라는데 코드 파일을 쓰려 할 때의 까닭."""
    return ("tool-guard: 사용자가 코드를 답글로 달라고 했다('%s'). 코드 파일(%s)을 만들지 말고 답글에 코드 블록으로 쓴다."
            " 파일이 꼭 필요하면 먼저 묻는다." % (str(state["code_reply"])[:80], os.path.basename(path)))


def question_findings(tool_input, transcript):
    """질문 창: 앞 글을 가리키거나, 이미 답을 받은 질문을 또 묻는가."""
    questions = [item for item in tool_input.get("questions") or [] if isinstance(item, dict)]
    findings, answered = [], None
    for item in questions:
        text = str(item.get("question") or "")
        pointer = found("back-reference", text)
        if pointer:
            findings.append(("deny", "tool-guard: 질문이 '%s' 로 앞 글을 가리킨다. 사용자는 질문 창만 볼 수 있다 —"
                                     " 판단에 필요한 까닭을 질문 글 안에 직접 쓴다." % pointer))
        if answered is None:
            answered = answered_questions(transcript) if transcript else []
        for earlier, answer in answered:
            if difflib.SequenceMatcher(None, earlier, text).ratio() >= SAME_QUESTION_RATIO:
                findings.append(("deny", "tool-guard: 이미 물어 답을 받은 질문이다 — '%s' → '%s'. 정해진 답 위에서"
                                         " 진행한다. 정말 바뀐 사정이 있으면 그 사정을 질문에 적는다."
                                 % (earlier[:QUESTION_CHARS], answer[:QUESTION_CHARS])))
                break
    return findings


def is_codex_call(name, tool_input):
    """외부 검수(코덱스)를 부르는 호출인가."""
    if name in AGENT_TOOLS:
        return str(tool_input.get("subagent_type") or "").startswith("codex")
    if name == "Skill":
        return str(tool_input.get("skill") or "").startswith("codex")
    if name == "Bash":
        return any(words[0] == "codex" or "codex-companion" in " ".join(words)
                   for words in commands(str(tool_input.get("command") or "")))
    return False


def budget_findings(name, tool_input, state):
    """하위 작업자 수와 외부 검수 횟수. 센 값은 상태에 적는다. (판정, 바뀐 상태)."""
    findings, changed = [], dict(state)
    if name in AGENT_TOOLS:
        changed["agents_this_turn"] = int(state.get("agents_this_turn") or 0) + 1
        try:
            limit = int(os.environ.get(AGENT_TURN_LIMIT_ENV, DEFAULT_AGENT_TURN_LIMIT))
        except ValueError:
            limit = DEFAULT_AGENT_TURN_LIMIT
        if changed["agents_this_turn"] > limit:
            findings.append(("ask", "kl-skills: 이번 메시지에서 하위 작업자를 %d번째 부릅니다(상한 %d). 사용량이 커집니다."
                                    " 계속할까요?" % (changed["agents_this_turn"], limit)))
    if is_codex_call(name, tool_input):
        changed["codex_calls"] = int(state.get("codex_calls") or 0) + 1
        if changed["codex_calls"] > CODEX_SESSION_LIMIT and not CODEX_ASKED.search(str(state.get("prompt") or "")):
            findings.append(("deny", "tool-guard: 외부 검수(코덱스)는 세션당 %d번까지다. 더 돌리기 전에 자체 검사를 마치고,"
                                     " 사용자에게 몇 번 더 돌릴지 묻는다." % CODEX_SESSION_LIMIT))
    return findings, changed


def language_note(transcript, state):
    """방금 쓴 안내 글이 한국어 사용자에게 한국어가 아니면 알림 글. 같은 글은 한 번만 알린다. (알림, 바뀐 상태)."""
    if not transcript or state.get("korean") is not True:
        return None, state
    events = turn_events(transcript, TAIL_BYTES)
    texts = [index for index, (kind, _) in enumerate(events) if kind == "text"]
    # 안내 글 뒤에 도구 결과가 이미 있으면 지난 도구 호출 때 본 글이다
    if not texts or any(kind == "tool_result" for kind, _ in events[texts[-1] + 1:]):
        return None, state
    text = events[texts[-1]][1]
    english, share = not_in_korean(text)
    mark = "%d:%s" % (len(text), text[:40])
    if not english or state.get("language_flagged") == mark:
        return None, state
    return ("tool-guard: 방금 쓴 안내 글이 한국어가 아니다(한글 %d%%). 사용자는 한국어로 쓴다 — 도구 사이 한 줄 안내부터"
            " 한국어로 쓴다. 영어 도구 결과를 읽은 직후일수록 첫 낱말을 확인한다." % round(share * 100)), \
        dict(state, language_flagged=mark)


def main():
    """도구 호출 하나를 판정해 묻기·막기·알림을 JSON 하나로 낸다. 판단할 수 없으면 조용히 0으로 끝난다."""
    raw_payload = read_payload()
    try:
        event = json.loads(raw_payload) if raw_payload.strip() else {}
    except ValueError:
        return 0
    if not isinstance(event, dict) or os.environ.get(OFF_SWITCH_ENV) == "0":
        return 0
    name = str(event.get("tool_name") or "")
    tool_input = event.get("tool_input") if isinstance(event.get("tool_input"), dict) else {}
    cwd = event.get("cwd") if isinstance(event.get("cwd"), str) else ""
    transcript = event.get("transcript_path") if isinstance(event.get("transcript_path"), str) else ""
    session_id = event.get("session_id")
    # 사람이 한 말은 기록 대신 prompt-rules 가 적어 둔 상태에서 읽는다(기록은 수십 MB 가 된다)
    state = read_state(session_id)

    findings, changed = budget_findings(name, tool_input, state)
    if name == "Bash":
        findings += bash_findings(str(tool_input.get("command") or ""), cwd, state)
    elif name in EDIT_TOOLS and state.get("code_reply"):
        path = str(tool_input.get(EDIT_TOOLS[name]) or "")
        if os.path.splitext(path)[1].lower() in code_extensions():
            findings.append(("deny", code_reply_reason(state, path)))
    elif name == "AskUserQuestion":
        findings += question_findings(tool_input, transcript)
    note, changed = language_note(transcript, changed)
    if changed != state:
        write_state(session_id, changed)

    # 막기(deny)가 묻기(ask)보다 앞선다. 막을 때는 물을 까닭도 같이 보여, 고쳐 다시 부를 때 한 번에 고치게 한다.
    output = {"hookEventName": "PreToolUse"}
    if event.get("permission_mode") in NO_PROMPT_MODES and findings:
        note = "\n".join([reason for _, reason in findings] + ([note] if note else []))
        findings = []
    denied = [reason for decision, reason in findings if decision == "deny"]
    asked = [reason for decision, reason in findings if decision == "ask"]
    if denied:
        output.update(permissionDecision="deny", permissionDecisionReason="\n".join(denied + asked))
    elif asked:
        output.update(permissionDecision="ask", permissionDecisionReason="\n".join(asked))
    if note:
        output["additionalContext"] = note
    if len(output) > 1:
        print(json.dumps({"hookSpecificOutput": output}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
