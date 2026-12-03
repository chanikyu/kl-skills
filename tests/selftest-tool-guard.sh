#!/bin/sh
# Checks the gate that runs before a tool call: it asks before work the person did not ask for
# and refuses the ways of working they corrected more than once — and stays silent on ordinary
# commands, because a gate that asks about everything gets switched off.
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
  echo "skip  no python3 — tool-guard selftest skipped"
  exit 0
fi

export KL_STATE_DIR="$TMP/state" KL_CHECKLIST_DIR="$TMP/checklists"
mkdir -p "$TMP/work/hooks"

# 사람 메시지 하나(prompt-rules 가 상태를 적는다)
say() { "$PY" -c 'import json,sys;print(json.dumps({"session_id":"s1","prompt":sys.argv[1],"transcript_path":sys.argv[2]}))' \
          "$1" "${2:-}" | sh "$REPO/hooks/run.sh" prompt-rules >/dev/null; }
# 도구 호출 하나 → "결정|까닭·알림" 한 줄. 아무것도 안 내면 "silent".
tool() { "$PY" -c 'import json,sys;print(json.dumps({"session_id":"s1","tool_name":sys.argv[1],"cwd":sys.argv[3],"transcript_path":sys.argv[4],"tool_input":json.loads(sys.argv[2])}))' \
           "$1" "$2" "${CWD:-$TMP/work}" "${3:-}" | sh "$REPO/hooks/run.sh" tool-guard 2>/dev/null \
         | "$PY" -c 'import json,sys
text=sys.stdin.read().strip()
if not text: print("silent"); sys.exit()
out=json.loads(text)["hookSpecificOutput"]
print("%s|%s%s" % (out.get("permissionDecision","note"), out.get("permissionDecisionReason",""), out.get("additionalContext","")))'; }
bash_cmd() { tool Bash "$("$PY" -c 'import json,sys;print(json.dumps({"command":sys.argv[1]}))' "$1")"; }
expect() {  # $1 설명, $2 기대 결정(ask|deny|note|silent), $3 실제 출력
  case "$3" in "$2"*) ok "$1" ;; *) bad "$1 — 기대 $2, 실제: $3" ;; esac
}

# --- 시키지 않은 커밋·푸시·배포는 묻는다. 2026-11-18 "배포를 왜 하는데???"
say "README 오타 고쳐줘"
expect "시키지 않은 커밋은 묻는다" ask "$(bash_cmd 'git commit -m "fix typo"')"
expect "전역 옵션 뒤의 push 도 묻는다" ask "$(bash_cmd 'git -C /x push origin main')"
expect "sh -c 안의 push 도 묻는다" ask "$(bash_cmd 'bash -c "git push"')"
expect "판 올리기 스크립트도 묻는다" ask "$(bash_cmd 'python3 scripts/release.py bump 1.2.0')"
expect "commit 이 검색어인 git log 는 조용하다" silent "$(bash_cmd 'git log --grep commit')"
expect "글 속의 'git push' 는 명령이 아니다" silent "$(bash_cmd 'echo "git push" > notes.txt')"
say "커밋하고 푸시해줘"
expect "커밋을 시키면 묻지 않는다" silent "$(bash_cmd 'git commit -m x')"
expect "푸시를 시키면 묻지 않는다" silent "$(bash_cmd 'git push')"
expect "시킨 것 밖의 배포는 여전히 묻는다" ask "$(bash_cmd 'npm publish')"
printf '%s\n' '{"message":{"role":"assistant","content":[{"type":"text","text":"시험이 통과했습니다. 커밋할까요?"}]}}' > "$TMP/asked.jsonl"
say "응" "$TMP/asked.jsonl"
expect "'커밋할까요?' 에 '응' 이면 커밋을 묻지 않는다" silent "$(bash_cmd 'git commit -m x')"
expect "'응' 은 묻지 않은 푸시까지 허락하지 않는다" ask "$(bash_cmd 'git push')"

# --- 파일은 이름을 하나씩. 2026-10-01 git add -A docs 로 검토 중인 파일이 두 번 커밋됐다
say "이거 커밋해줘"
expect "git add -A 는 막는다" deny "$(bash_cmd 'git add -A')"
expect "폴더째 git add 는 막는다" deny "$(bash_cmd 'git add hooks')"
expect "git commit -am 은 막는다" deny "$(bash_cmd 'git commit -am wip')"
expect "파일 이름을 적은 git add 는 조용하다" silent "$(bash_cmd 'git add README.md hooks/a.py')"

# --- 되돌리기 어려운 일은 묻는다
# 작업 폴더가 임시 폴더 밖이어야 '밖' 이다 — 리포를 작업 폴더로 준다(명령은 실제로 돌지 않는다)
expect "임시 폴더 밖 rm 은 묻는다" ask "$(CWD="$REPO" bash_cmd 'rm -rf build_out')"
expect "변수로 된 rm 대상은 풀 수 없어 묻는다" ask "$(bash_cmd 'rm -rf "$DIR"')"
expect "임시 폴더 안 rm 은 조용하다" silent "$(bash_cmd "rm -rf $TMP/work/x /tmp/kl-x")"
expect "캐시 지우기는 조용하다" silent "$(bash_cmd 'rm -r __pycache__ .pytest_cache')"
expect "git reset --hard 는 묻는다" ask "$(bash_cmd 'git reset --hard HEAD~1')"
expect "git restore --staged 는 조용하다" silent "$(bash_cmd 'git restore --staged a.py')"
expect "다른 앱 끄기는 묻는다" ask "$(bash_cmd 'pkill -f Claude')"
expect "평범한 명령은 조용하다" silent "$(bash_cmd 'ls -la && python3 -m pytest -q')"

# --- 코드를 답글로 달라면 코드 파일을 만들지 않는다. 2026-10-14·10-16·10-20 같은 지적 세 번
say "셀별로 돌릴 거라 코드만 알려주면 돼"
expect "코드 답글 요청 뒤 .py 쓰기는 막는다" deny "$(tool Write '{"file_path":"/tmp/x/cell.py","content":"x"}')"
expect "코드 답글 요청 뒤 셸로 .py 만들기도 막는다" deny "$(bash_cmd 'cat > /tmp/a.py <<EOF
print(1)
EOF')"
expect "코드 답글 요청 뒤라도 .md 쓰기는 조용하다" silent "$(tool Write '{"file_path":"/tmp/x/notes.md","content":"x"}')"
say "좋아 이제 그 코드를 파일로 저장해줘"
expect "파일로 저장하라면 다시 쓸 수 있다" silent "$(tool Write '{"file_path":"/tmp/x/cell.py","content":"x"}')"

# --- 질문 창: 앞 글을 가리키거나 이미 답한 질문. 2026-11-23 "왜 그런지 알아야 선택을 하지"
"$PY" - "$TMP/answered.jsonl" <<'PYEOF'
import json, sys
with open(sys.argv[1], "w", encoding="utf-8") as handle:
    handle.write(json.dumps({"toolUseResult": {"questions": [], "answers": {
        "소비자 선호 조사를 어느 범위로 할까요? 라인업은 6개 품목입니다.": "6개 품목 중심"}}}, ensure_ascii=False) + "\n")
PYEOF
ask_window() { tool AskUserQuestion "$("$PY" -c 'import json,sys;print(json.dumps({"questions":[{"question":sys.argv[1],"header":"x","options":[]}]}))' "$1")" "$TMP/answered.jsonl"; }
expect "'위의 까닭으로' 질문은 막는다" deny "$(ask_window '위의 까닭으로 어떻게 할까요?')"
expect "이미 답한 질문은 막는다" deny "$(ask_window '소비자 선호 조사를 어느 범위로 할까요? 라인업은 6개 품목입니다.')"
expect "새 질문은 조용하다" silent "$(ask_window '훅을 넣을 때 막기와 묻기 중 무엇으로 할까요?')"

# --- 하위 작업자는 한 메시지에 5명까지, 외부 검수는 세션에 2번까지
say "조사해줘"
for i in 1 2 3 4 5; do out="$(tool Agent '{"prompt":"x","subagent_type":"general-purpose"}')"; done
expect "5번째 하위 작업자까지는 조용하다" silent "$out"
expect "6번째 하위 작업자는 묻는다" ask "$(tool Agent '{"prompt":"x","subagent_type":"general-purpose"}')"
say "다음 조사"
expect "새 메시지가 오면 작업자 수를 다시 센다" silent "$(tool Agent '{"prompt":"x","subagent_type":"general-purpose"}')"
tool Skill '{"skill":"codex:rescue"}' >/dev/null; tool Skill '{"skill":"codex:rescue"}' >/dev/null
expect "세 번째 외부 검수는 막는다" deny "$(tool Skill '{"skill":"codex:rescue"}')"
say "코덱스 검수 한 번 더 돌려"
expect "사용자가 검수를 시키면 막지 않는다" silent "$(tool Skill '{"skill":"codex:rescue"}')"

# --- 한국어 사용자에게 쓴 안내가 영어면 알린다(막지는 않는다). 2026-11-16·11-25 도구 사이 안내가 영어였다
"$PY" - "$TMP/english.jsonl" <<'PYEOF'
import json, sys
lines = [{"origin": {"kind": "human"}, "message": {"role": "user", "content": "위키 업데이트 버튼 만들어줘"}},
         {"message": {"role": "assistant", "content": [
             {"type": "text", "text": "Now let me check the network page and wire the update button into the toolbar."},
             {"type": "tool_use", "id": "t1", "name": "Bash", "input": {"command": "ls"}}]}}]
with open(sys.argv[1], "w", encoding="utf-8") as handle:
    handle.write("\n".join(json.dumps(line, ensure_ascii=False) for line in lines) + "\n")
PYEOF
say "위키 업데이트 버튼 만들어줘"
out="$(tool Bash '{"command":"ls"}' "$TMP/english.jsonl")"
expect "영어 안내 뒤 도구 호출에 알림을 붙인다" note "$out"
case "$out" in *"한국어"*) ok "알림이 무엇을 고칠지 말한다" ;; *) bad "알림 글이 없다: $out" ;; esac
expect "같은 안내 글은 한 번만 알린다" silent "$(tool Bash '{"command":"ls"}' "$TMP/english.jsonl")"

# --- 사람이 묻는 창을 끈 모드(자동 작업)에서는 막지도 묻지도 않고 알림만 남긴다
say "README 오타 고쳐줘"
out="$("$PY" -c 'import json;print(json.dumps({"session_id":"s1","tool_name":"Bash","permission_mode":"bypassPermissions","cwd":"/tmp","tool_input":{"command":"git push"}}))' | sh "$REPO/hooks/run.sh" tool-guard)"
case "$out" in *permissionDecision*) bad "묻는 창을 끈 모드에서 묻거나 막았다: $out" ;; *additionalContext*) ok "묻는 창을 끈 모드에서는 알림만 남긴다" ;; *) bad "알림도 없다: $out" ;; esac
out="$(KL_TOOL_GUARD=0 bash_cmd 'git push')"
expect "KL_TOOL_GUARD=0 이면 게이트가 꺼진다" silent "$out"

# --- 깨진 입력에도 0으로 끝난다
for payload in '' 'not json' '[]' '{"tool_name":"Bash","tool_input":"x"}'; do
  printf '%s' "$payload" | sh "$REPO/hooks/run.sh" tool-guard >/dev/null 2>&1
  [ $? -eq 0 ] && ok "모양이 틀린 입력 '$payload' 에도 0으로 끝난다" || bad "입력 '$payload' 에서 0이 아니다"
done

echo
if [ "$fails" -eq 0 ]; then
  echo "all tool-guard checks passed"
  exit 0
fi
echo "$fails check(s) failed"
exit 1
