#!/bin/sh
# Checks the counting rule answer-check runs at Stop: a count said for the first time must have come
# out of a command, an opened file or the person's own words in this turn. A count recalled or added
# up in the head goes back once; repeating a count already made, a labelled estimate, a limit and a
# line reference do not. When the person asks for a count, it is counted again.
# Asked for on 2026-12-14: "숫자는 항상 명령으로 세도록 강제".
set -u

REPO="$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
fails=0

ok()  { echo "ok    $1"; }
bad() { echo "FAIL  $1"; fails=$((fails + 1)); }

PY=""
for p in python3 python; do command -v "$p" >/dev/null 2>&1 && { PY="$p"; break; }; done
if [ -z "$PY" ]; then
  echo "skip  no python3 — count-by-command selftest skipped"
  exit 0
fi

export CLAUDE_PLUGIN_ROOT="$REPO" KL_STATE_DIR="$TMP/state" KL_CHECKLIST_DIR="$TMP/checklists"

# 한 턴: 사람 메시지, 답, 도구 이름과 그 출력(없으면 도구를 안 쓴 턴). 앞 턴이 있으면 그 도구 출력과 답
run() {  # $1 사람 메시지, $2 답, $3 도구 이름, $4 도구 출력, $5 앞 턴의 도구 출력, $6 앞 턴의 답
  "$PY" - "$TMP/t.jsonl" "$1" "$2" "${3:-}" "${4:-}" "${5:-}" "${6:-앞 답입니다.}" <<'PYEOF'
import json, sys
path, prompt, answer, tool, output, earlier, earlier_answer = sys.argv[1:8]
def human(text):
    return {"origin": {"kind": "human"}, "message": {"role": "user", "content": text}}
def said(text):
    return {"message": {"role": "assistant", "content": [{"type": "text", "text": text}]}}
def used(name, text, number):
    key = "t%d" % number
    return [{"message": {"role": "assistant", "content": [
                {"type": "tool_use", "id": key, "name": name, "input": {"command": "x", "file_path": "x"}}]}},
            {"message": {"role": "user", "content": [
                {"type": "tool_result", "tool_use_id": key, "content": [{"type": "text", "text": text}]}]}}]
lines = []
if earlier:
    lines += [human("앞 질문입니다")] + used("Bash", earlier, 1) + [said(earlier_answer)]
lines.append(human(prompt))
if tool:
    lines += used(tool, output, 2)
lines.append(said(answer))
with open(path, "w", encoding="utf-8") as handle:
    handle.write("\n".join(json.dumps(line, ensure_ascii=False) for line in lines) + "\n")
PYEOF
  printf '{"session_id":"s1","transcript_path":"%s"}' "$TMP/t.jsonl" | sh "$REPO/hooks/run.sh" answer-check 2>/dev/null
}
MARK="명령으로 세지 않은 개수"
flags() { case "$2" in *'"decision": "block"'*"$MARK"*) ok "$1" ;; *) bad "$1 — 막지 않았다: $(printf '%s' "$2" | head -c 300)" ;; esac; }
quiet() { case "$2" in *"$MARK"*) bad "$1 — 막았다: $(printf '%s' "$2" | head -c 400)" ;; *) ok "$1" ;; esac; }

# --- 막는 것
flags "도구를 안 쓰고 개수를 말하면 막는다" "$(run "정리해줘" "문서는 모두 93개입니다.")"
out="$(run "정리해줘" "문서 84개와 위키 9개, 합쳐 93개를 봤습니다." Bash "check_terms: 0건 — 파일 84개")"
flags "명령 출력에 없는 합계(머릿속 덧셈)를 막는다" "$out"
case "$out" in *"93개"*) ok "걸린 개수를 보여 준다" ;; *) bad "무엇이 걸렸는지 없다: $out" ;; esac
case "$out" in *"문서 84개"*"84개'"*) bad "출력에 있는 84 까지 지적했다" ;; *) ok "출력에 있는 개수는 지적하지 않는다" ;; esac
flags "앞 턴 출력에 우연히 있던 수는 근거가 되지 않는다" "$(run "정리해줘" "문서는 955건입니다." "" "" "requests 955")"
flags "앞에서 세지 않고 말한 수는 다시 말해도 막는다" "$(run "정리해줘" "문서는 955건입니다." "" "" "done" "문서는 955건입니다.")"
flags "앞에서 센 것과 다른 값을 새로 말하면 막는다" "$(run "정리해줘" "문서는 972건입니다." "" "" "docs 955" "문서는 955건입니다.")"
flags "개수를 다시 물으면 앞에서 센 값이라도 새로 세게 한다" \
  "$(run "지금은 문서가 몇 건이야?" "955건입니다." "" "" "docs 955" "문서는 955건입니다.")"
flags "'몇 개야?' 에는 작은 수도 명령 없이 답하면 막는다" "$(run "용어집에 단어가 몇 개 있어?" "2개 있습니다.")"
flags "쉼표 든 큰 수도 본다" "$(run "정리해줘" "표는 모두 10,543줄입니다." Bash "done")"

# 어림·비율을 뜻하는 말로 끝나기만 하는 다른 낱말은 예외가 아니다 (2026-12-14 검토에서 찾음)
for claim in "예약 120건을 처리했습니다." "요약 120건을 처리했습니다." "해당 120건을 처리했습니다." \
             "담당 120명입니다." "12월 기준 120건입니다." "120개 이상한 파일을 찾았습니다." "We discover 120 files here."; do
  flags "예외 말로 끝나는 낱말에 속지 않는다: $claim" "$(run "정리해줘" "$claim")"
done
# 아주 긴 숫자열(해시·자료 덩어리)이 출력이나 답에 있어도 죽지 않는다: 새 파이썬은 4300자리 넘는 수를 int 로 못 바꾼다
long="$("$PY" -c 'print("1" * 5000)')"
flags "출력에 긴 숫자열이 있어도 판정한다" "$(run "정리해줘" "문서는 120건입니다." Bash "$long")"
run "정리해줘" "값은 ${long}개입니다." >/dev/null
printf '{"session_id":"s1","transcript_path":"%s"}' "$TMP/t.jsonl" | sh "$REPO/hooks/run.sh" answer-check >/dev/null 2>"$TMP/err"
code=$?
if [ "$code" -eq 0 ] && ! grep -q Traceback "$TMP/err"; then ok "답에 긴 숫자열이 있어도 죽지 않는다"; else bad "긴 숫자열에 죽었다(종료 $code)"; fi

# --- 막지 않는 것
quiet "'개당 120건' 같은 비율은 센 값이 아니다" "$(run "정리해줘" "파일당 120건으로 나눕니다.")"
quiet "명령 출력에 있는 개수는 통과한다" "$(run "용어집에 단어가 몇 개 있어?" "2개 있습니다." Bash "pairs=2")"
quiet "앞에서 세어 말한 수를 같은 값으로 다시 말하면 통과한다" \
  "$(run "정리해줘" "그 955건을 나눠 옮깁니다." "" "" "docs 955" "문서는 955건입니다.")"
quiet "쉼표가 있고 없고는 같은 수다" "$(run "정리해줘" "표는 모두 10,543줄입니다." Bash "   10543 table.tsv")"
quiet "사용자가 말한 개수는 되받아 쓸 수 있다" "$(run "파일 25개를 옮겨줘" "파일 25개를 옮겼습니다." Bash "done")"
quiet "'약·정도' 라고 밝힌 어림은 통과한다" "$(run "정리해줘" "문서는 약 90개입니다. 줄은 1200줄 정도입니다.")"
quiet "'어림' 이라고 밝힌 줄은 통과한다" "$(run "정리해줘" "문서는 93개입니다(어림, 세지 않았습니다).")"
quiet "한도를 말하는 숫자는 센 값이 아니다" "$(run "정리해줘" "답은 최대 30줄이고, 파일은 100개 이하로 둡니다.")"
quiet "보기로 든 숫자는 센 값이 아니다" "$(run "설명해줘" "예를 들어 반에 30명이 있다고 합시다.")"
quiet "코드와 백틱 안의 숫자는 보지 않는다" "$(run "보여줘" 'ok 입니다. `93개` 같은 글은 글일 뿐입니다.
```
total 93개
```')"
quiet "'8만 1,867개' 를 잘라 읽지 않는다" "$(run "정리해줘" "이름은 8만 1,867개입니다.")"
quiet "따옴표로 옮긴 말 속의 숫자는 보지 않는다" "$(run "정리해줘" '보고에는 "시험 12개 중 12개 통과" 처럼 씁니다.')"
quiet "'칸당 300개' 같은 설정값은 센 값이 아니다" "$(run "정리해줘" "칸당 300개로 둡니다.")"
quiet "열 미만은 묻지 않았으면 보지 않는다" "$(run "정리해줘" "고칠 곳은 3개입니다.")"
quiet "연 파일의 줄 번호는 '○행' 의 근거다" "$(run "찾아줘" "그 값은 159행에 있습니다." Read "   158	a
   159	b")"
flags "연 파일의 줄 번호가 다른 개수의 근거가 되지는 않는다" "$(run "찾아줘" "항목은 159개입니다." Read "   158	a
   159	b")"
quiet "KL_COUNT_MIN 으로 기준을 올릴 수 있다" "$(KL_COUNT_MIN=100 run "정리해줘" "문서는 모두 93개입니다.")"

# --- 코덱스 기록: 명령 출력뿐 아니라 MCP 도구와 웹 검색이 돌려준 글도 근거다
codex() {  # $1 답, $2 도구 item(JSON, 없으면 빈 글)
  "$PY" - "$TMP/codex.jsonl" "$1" "${2:-}" <<'PYEOF'
import json, sys
path, answer, tool = sys.argv[1:4]
items = [{"type": "UserMessage", "content": [{"type": "text", "text": "정리해줘"}]}]
items += [json.loads(tool)] if tool else []
items.append({"type": "AgentMessage", "content": [{"type": "Text", "text": answer}]})
with open(path, "w", encoding="utf-8") as handle:
    for item in items:
        handle.write(json.dumps({"type": "event_msg", "payload": {"type": "item_completed", "item": item}}) + "\n")
PYEOF
  printf '{"session_id":"s1","transcript_path":"%s"}' "$TMP/codex.jsonl" | sh "$REPO/hooks/run.sh" answer-check 2>/dev/null
}
flags "코덱스: 도구 없이 말한 개수를 막는다" "$(codex "문서는 모두 93개입니다.")"
quiet "코덱스: 명령 출력에 있는 개수는 통과한다" \
  "$(codex "문서는 모두 93개입니다." '{"type":"CommandExecution","command":["ls"],"aggregated_output":"93"}')"
quiet "코덱스: MCP 도구가 돌려준 개수는 통과한다" \
  "$(codex "문서는 모두 93개입니다." '{"type":"McpToolCall","result":{"content":[{"type":"text","text":"total 93"}]}}')"
quiet "코덱스: 웹 검색 결과에 있는 개수는 통과한다" \
  "$(codex "문서는 모두 93개입니다." '{"type":"Extension","results":[{"snippet":"93 documents"}]}')"

# --- 두 번째에는 막지 않는다 (무한 반복 방지)
run "정리해줘" "문서는 모두 93개입니다." >/dev/null
out="$(printf '{"session_id":"s1","transcript_path":"%s","stop_hook_active":true}' "$TMP/t.jsonl" | sh "$REPO/hooks/run.sh" answer-check 2>/dev/null)"
case "$out" in *'"decision"'*) bad "두 번째에도 막았다" ;; *) ok "두 번째에는 막지 않는다" ;; esac

echo
if [ "$fails" -eq 0 ]; then
  echo "all count-by-command checks passed"
  exit 0
fi
echo "$fails check(s) failed"
exit 1
