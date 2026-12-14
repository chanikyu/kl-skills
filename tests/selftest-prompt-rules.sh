#!/bin/sh
# Checks the gate that attaches the person's own rules when their message calls for them, replays
# their earlier messages when they push back, and writes the state tool-guard reads.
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
  echo "skip  no python3 — prompt-rules selftest skipped"
  exit 0
fi

export KL_STATE_DIR="$TMP/state" KL_CHECKLIST_DIR="$TMP/checklists"
say() { "$PY" -c 'import json,sys;print(json.dumps({"session_id":"s1","prompt":sys.argv[1]}))' "$1" \
        | sh "$REPO/hooks/run.sh" prompt-rules 2>/dev/null; }
state() { "$PY" -c 'import json,sys;print(json.load(open(sys.argv[1]))[sys.argv[2]])' "$TMP/state/s1.json" "$1"; }

# --- 그 말이 나온 메시지에만 규칙을 붙인다
out="$(say "모국어 뜻 뒤 괄호 설명 없애줘")"
case "$out" in *"모든 곳"*) ok "'없애줘' 에 모든 곳에 적용하라는 규칙을 붙인다" ;; *) bad "'없애줘' 규칙이 없다: $out" ;; esac
out="$(say "확대하고 그리기를 실시간으로 보여줘")"
case "$out" in *"중간 결과"*) ok "'실시간' 에 중간 결과 규칙을 붙인다" ;; *) bad "'실시간' 규칙이 없다: $out" ;; esac
out="$(say "사물 인식부터 해!")"
case "$out" in *"순서"*) ok "'○○부터' 는 순서라고 알린다" ;; *) bad "'부터' 규칙이 없다: $out" ;; esac
out="$(say "용어집에 단어가 몇 개 있어?")"
case "$out" in *"지금 명령으로 세"*"count-by-command"*) ok "개수를 물으면 명령으로 세라고 알린다" ;; *) bad "개수 질문에 조용했다: $out" ;; esac
out="$(say "몇 가지 생각할 게 있어")"
case "$out" in *"명령으로 세"*) bad "개수를 묻지 않은 '몇' 에 말했다: $out" ;; *) ok "'몇 가지' 같은 말에는 세라고 하지 않는다" ;; esac
out="$(say "오늘 회의 안건 정리 고마워")"
[ -z "$out" ] && ok "평범한 메시지에는 조용하다" || bad "평범한 메시지에 말했다: $out"

# --- 나무라면 앞선 메시지를 그대로 다시 보여 주고, 두 번째부터는 멈추라고 한다
out="$(say "텍스트도 고쳐야한다고 하지 않았니???")"
case "$out" in *"나무랐다"*"> 사물 인식부터 해!"*) ok "나무라면 앞선 메시지를 그대로 보여 준다" ;; *) bad "앞선 메시지가 없다: $out" ;; esac
case "$out" in *"멈추고"*) bad "첫 지적에서 멈추라고 했다" ;; *) ok "첫 지적에서는 멈추라고 하지 않는다" ;; esac
out="$(say "왜 말을 안 듣니")"
case "$out" in *"2번째 지적"*"멈추고"*) ok "두 번째 지적에서는 멈추고 원인부터 보고하라고 한다" ;; *) bad "두 번째 지적을 놓쳤다: $out" ;; esac

# --- tool-guard 가 읽는 상태
say "ipynb에 복사해서 쓸 거라 거기에 맞춰 출력해줘" >/dev/null
[ "$(state code_reply)" != "None" ] && ok "코드 답글 요청을 상태에 적는다" || bad "코드 답글 요청이 상태에 없다"
[ "$(state korean)" = "True" ] && ok "한국어로 쓰는 사람임을 적는다" || bad "언어 판정이 틀렸다: $(state korean)"
say "응" >/dev/null
[ "$(state korean)" = "True" ] && ok "짧은 말('응')은 앞서 가린 언어를 이어 쓴다" || bad "짧은 말에서 언어를 잃었다"
[ "$(state code_reply)" != "None" ] && ok "다음 메시지에도 코드 답글 요청이 이어진다" || bad "코드 답글 요청이 바로 사라졌다"
say "이 파일 고쳐줘" >/dev/null
[ "$(state code_reply)" = "None" ] && ok "파일을 고치라면 코드 답글 요청이 꺼진다" || bad "파일 요청 뒤에도 코드 답글이 켜져 있다"
say "Traceback (most recent call last): File app.py, line 3, in main ValueError: bad input" >/dev/null
[ "$(state korean)" = "True" ] && ok "한국어로 쓴 세션은 영어 오류 기록만 붙여도 한국어 사용자로 남는다" \
  || bad "영어 메시지 하나에 한국어 검사가 꺼졌다"
export KL_STATE_DIR="$TMP/state-en"
say "Please fix the failing test in app.py" >/dev/null
[ "$("$PY" -c 'import json,sys;print(json.load(open(sys.argv[1]))["korean"])' "$TMP/state-en/s1.json")" = "False" ] \
  && ok "처음부터 영어로 쓰는 사람은 한국어 사용자로 보지 않는다" || bad "영어 사용자를 한국어 사용자로 봤다"
export KL_STATE_DIR="$TMP/state"

# --- 기계가 보낸 알림은 사람 말이 아니다
before="$(cat "$TMP/state/s1.json")"
out="$(say "<task-notification>작업이 끝났다</task-notification>")"
[ -z "$out" ] && [ "$before" = "$(cat "$TMP/state/s1.json")" ] && ok "작업 끝 알림에는 조용하고 상태도 그대로다" \
  || bad "알림을 사람 말로 읽었다"

before="$(cat "$TMP/state/s1.json")"
out="$(say "Another Claude session sent a message: <teammate-message teammate_id=\"reviewer\">3번 근거가 틀렸다. 왜 또 빠졌지??</teammate-message>")"
[ -z "$out" ] && [ "$before" = "$(cat "$TMP/state/s1.json")" ] && ok "다른 세션이 보낸 메시지는 나무람으로 세지 않는다" \
  || bad "다른 세션 메시지를 사람 말로 읽었다: $out"

for payload in '' 'not json' '[]' '{"prompt":123}'; do
  printf '%s' "$payload" | sh "$REPO/hooks/run.sh" prompt-rules >/dev/null 2>&1
  [ $? -eq 0 ] && ok "모양이 틀린 입력 '$payload' 에도 0으로 끝난다" || bad "입력 '$payload' 에서 0이 아니다"
done

echo
if [ "$fails" -eq 0 ]; then
  echo "all prompt-rules checks passed"
  exit 0
fi
echo "$fails check(s) failed"
exit 1
