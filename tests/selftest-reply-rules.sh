#!/bin/sh
# Checks the answer rules answer-check took from the person's mistake log: each rule sends back
# the answer shape the person corrected, and stays silent on the answer they asked for.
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
  echo "skip  no python3 — reply-rules selftest skipped"
  exit 0
fi

export CLAUDE_PLUGIN_ROOT="$REPO" KL_STATE_DIR="$TMP/state" KL_CHECKLIST_DIR="$TMP/checklists"
mkdir -p "$TMP/proj"
: > "$TMP/proj/app.py"

# 대화 한 판: 사람 메시지, (도구 호출들), 답. 도구는 "Edit:경로" 또는 "Bash:명령" 꼴, 쉼표로 나눈다.
# 앞에 앞선 대화("앞 답|사람 답")를 붙일 수 있다.
run() {  # $1 사람 메시지, $2 답, $3 도구들, $4 앞선 대화
  "$PY" - "$TMP/t.jsonl" "$1" "$2" "${3:-}" "${4:-}" <<'PYEOF'
import json, sys
path, prompt, answer, tools, before = sys.argv[1:6]
def human(text):
    return {"origin": {"kind": "human"}, "message": {"role": "user", "content": text}}
def said(text):
    return {"message": {"role": "assistant", "content": [{"type": "text", "text": text}]}}
lines = []
if before:
    earlier_answer, earlier_reply = before.split("|", 1)
    lines += [human("시작"), said(earlier_answer), human(earlier_reply), said("알겠습니다.")]
lines.append(human(prompt))
for index, tool in enumerate(t for t in tools.split(",") if t):
    name, value = tool.split(":", 1)
    tool_input = {"file_path": value} if name == "Edit" else {"command": value}
    lines.append({"message": {"role": "assistant", "content": [
        {"type": "tool_use", "id": "t%d" % index, "name": name, "input": tool_input}]}})
    lines.append({"message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "t%d" % index}]}})
lines.append(said(answer))
with open(path, "w", encoding="utf-8") as handle:
    handle.write("\n".join(json.dumps(line, ensure_ascii=False) for line in lines) + "\n")
PYEOF
  printf '{"session_id":"s1","transcript_path":"%s"}' "$TMP/t.jsonl" | sh "$REPO/hooks/run.sh" answer-check 2>/dev/null
}
flags() {  # $1 설명, $2 찾을 말, $3 출력
  case "$3" in *'"decision": "block"'*"$2"*) ok "$1" ;; *) bad "$1 — '$2' 가 없다: $(printf '%s' "$3" | head -c 300)" ;; esac
}
quiet() {  # $1 설명, $2 없어야 할 말, $3 출력
  case "$3" in *"$2"*) bad "$1 — '$2' 로 막았다" ;; *) ok "$1" ;; esac
}

# 언어 — 한국어로 쓰는 사람에게 영어로 답한 턴(같은 지적 8번)
out="$(run "kl-skills 점검 결과 알려줘" "The check found two failing gates and one stale banner; everything else passed cleanly.")"
flags "한국어 사용자에게 영어로 답하면 막는다" "한국어가 아니다" "$out"
say_lang() { "$PY" -c 'import json,sys;print(json.dumps({"session_id":"s1","prompt":sys.argv[1]}))' "$1" | sh "$REPO/hooks/run.sh" prompt-rules >/dev/null; }
say_lang "kl-skills 점검해줘"
say_lang "Traceback (most recent call last): ValueError: bad input"
flags "한국어 세션에서 영어 오류 기록만 붙인 턴도 영어 답이면 막는다" "한국어가 아니다" \
  "$(run "Traceback (most recent call last): ValueError: bad input" "The traceback shows the parser rejects empty input; I will add a guard and a test for it.")"
quiet "한국어 답은 통과한다" "한국어가 아니다" "$(run "kl-skills 점검 결과 알려줘" "점검 결과 게이트 두 개가 실패했고 배너 숫자가 낡았습니다. 나머지는 통과했습니다.")"

# 예/아니요 — 2026-11-20 "배지는 다른 메뉴에도 적용되어 있는 거 맞지?"
out="$(run "배지는 다른 메뉴에도 적용되어 있는 거 맞지?" "배지 자리는 메뉴마다 있고, 숫자는 메일함에서만 셉니다.")"
flags "예/아니요 질문에 답부터 하지 않으면 막는다" "예/아니요" "$out"
quiet "'아니요' 로 시작하면 통과한다" "예/아니요" "$(run "배지는 다른 메뉴에도 적용되어 있는 거 맞지?" "아니요, 숫자는 메일함에서만 셉니다. 다른 메뉴는 자리만 있습니다.")"
quiet "열린 질문에는 예/아니요를 요구하지 않는다" "예/아니요" "$(run "배지는 어떻게 세는데?" "메일함에 안 읽은 메일 수를 셉니다.")"

# 미룸 — 2026-11-16 한/영 버튼을 '뒤 단계' 로 미뤘다
out="$(run "위키 이전하고 한/영 버튼도 만들어줘" "위키 이전을 마쳤습니다. 한/영 버튼은 다음 단계에서 진행합니다.")"
flags "묻지 않고 미루면 막는다" "미뤘다" "$out"
quiet "사용자가 먼저 나눠 하라 했으면 통과한다" "미뤘다" "$(run "우선 위키 이전만 먼저 해줘" "위키 이전을 마쳤습니다. 한/영 버튼은 다음 단계에서 진행합니다.")"

# 따로 발견한 것 — 2026-11-04 "그래서 뭐 어떻게 고치라는거야?"
out="$(run "메일함 고쳐줘" "메일함을 고쳤습니다.

**따로 발견한 것**
- 입력 칸 색이 너무 옅다
- 목록 글씨가 작다 → 14px 로 키우자")"
flags "고칠 방법 없는 발견 항목을 막는다" "입력 칸 색이 너무 옅다" "$out"
case "$out" in *"목록 글씨가 작다"*) bad "고칠 방법을 단 항목까지 지적했다" ;; *) ok "고칠 방법을 단 항목은 지적하지 않는다" ;; esac

# 코드 답글 — 2026-10-30 "코드를 출력하라니까???", 10-20 %%writefile 셀
flags "코드를 달라는데 코드 블록이 없으면 막는다" "코드 블록이 없다" "$(run "너는 코드 출력해주면 돼" "클립보드에 넣어 두었습니다.")"
quiet "코드 블록이 있으면 통과한다" "코드 블록이 없다" "$(run "너는 코드 출력해주면 돼" '```python
print(1)
```')"
say_state() { "$PY" -c 'import json,sys;print(json.dumps({"session_id":"s1","prompt":sys.argv[1]}))' "$1" | sh "$REPO/hooks/run.sh" prompt-rules >/dev/null; }
say_state "코랩에서 돌릴 코드로 각 셀별로"
flags "셀 코드에 %%writefile 이 있으면 막는다" "%%writefile" "$(run "코랩에서 돌릴 코드로 각 셀별로" '```python
%%writefile asura/model.py
print(1)
```')"

# 확인 없는 완료 — 2026-09-24·10-06·11-17 시험 없이 완료라 함
out="$(run "app.py 고쳐줘" "완료했습니다. 이제 동작합니다." "Edit:$TMP/proj/app.py")"
flags "코드를 고치고 아무것도 안 돌린 채 완료라 하면 막는다" "돌려 보지 않고" "$out"
quiet "고친 뒤 명령을 돌렸으면 통과한다" "돌려 보지 않고" "$(run "app.py 고쳐줘" "완료했습니다." "Edit:$TMP/proj/app.py,Bash:python3 -m pytest -q")"
quiet "확인 못 했다고 밝히면 통과한다" "돌려 보지 않고" "$(run "app.py 고쳐줘" "고쳤습니다. 기기가 없어 확인 못 함." "Edit:$TMP/proj/app.py")"

# 다시 묻기 — 2026-10-15 검증 값을 세 번 연달아 물었다
out="$(run "자동 계산으로 해줘" "거치 높이를 줄자로 재서 알려 주실 수 있을까요?" "" "거치 높이를 줄자로 재서 알려 주실 수 있을까요?|자동 계산을 할 수 있다며")"
flags "이미 답을 받은 물음을 또 하면 막는다" "이미 물어 답을 받은" "$out"
quiet "새 물음은 통과한다" "이미 물어 답을 받은" "$(run "자동 계산으로 해줘" "주행 영상은 어느 폴더에 있나요?" "" "거치 높이를 줄자로 재서 알려 주실 수 있을까요?|자동 계산을 할 수 있다며")"

echo
if [ "$fails" -eq 0 ]; then
  echo "all reply-rules checks passed"
  exit 0
fi
echo "$fails check(s) failed"
exit 1
