"""Shared pieces of the rule gates: tool-guard (PreToolUse), prompt-rules (UserPromptSubmit) and the
answer rules answer-check runs at Stop.

These gates turn the person's recorded corrections into checks that run every time, instead of
lines in a CLAUDE.md that are read once and drift out of mind. Asked for on 2026-12-03: "CLAUDE.md 는
이제 웬만하면 안 쓰려고 해. 훅으로 강력하게 막고자 하는데…".

Two things live here so the three gates cannot disagree:
  phrases   the word lists in hooks/data/rule-phrases.tsv (one regex per line, same names OR-ed)
  state     a small per-session file that prompt-rules writes when a message arrives. A Bash call
            cannot afford to read the transcript (one real session was 56 MB on 2026-12-03), so
            what the tool gates need from the person's message is put down once, here.
"""

import json
import os
import re

from _checklist import checklist_dir

PLUGIN_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DATA_DIR = os.path.join(PLUGIN_ROOT, "hooks", "data")
PHRASES_FILE = os.path.join(DATA_DIR, "rule-phrases.tsv")
TOOL_GUARD_FILE = os.path.join(DATA_DIR, "tool-guard.tsv")
LANGUAGES_FILE = os.path.join(PLUGIN_ROOT, "skills", "readable-code", "data", "languages.json")
STATE_DIR_ENV = "KL_STATE_DIR"
# 언어 판정 값은 사용자 전역 훅(korean_reply_check.py)이 2026-09-28 대화로 맞춘 값을 그대로 쓴다:
# 한국어 답은 영어 용어·경로가 많아도 25% 위였고, 사용자가 영어라고 지적한 답은 그 아래였다.
MIN_LETTERS = 40
MIN_HANGUL_SHARE = 0.25
# 사람 메시지가 한국어인가: 답과 같은 기준(한글 25% 이상)을 쓴다. 한글은 한 글자가 한 음절이라 영어 낱말
# 몇 개만 섞여도 비율이 반 밑으로 내려간다("CLAUDE.md는 이제 안 쓰려고" 가 47%). 한글이 이만큼은 있어야 판정한다.
MIN_HANGUL_IN_PROMPT = 2
# 도구마다 도는 게이트가 기록을 읽는 양. 끝에서 이만큼만 읽는다(56 MB 기록에서 2 ms, 2026-12-03 잰 값).
# 이번 턴의 마지막 안내 글과 그 뒤의 도구 결과를 보기엔 충분하고, 모자라면 그 판정만 건너뛴다.
TAIL_BYTES = 256 * 1024
# '코드를 답글로' 가 켜진 뒤 몇 번째 메시지까지 이어지나. 그 사이 파일을 바꾸라는 말이 오면 바로 꺼진다.
CODE_REPLY_KEEP_PROMPTS = 5
# 코드 확장자 표에 없는데 코드 파일로 볼 것(파이썬·노트북은 readable-code 가 따로 읽어 표에 없다)
EXTRA_CODE_EXTENSIONS = (".py", ".ipynb", ".pyw")

CODE_BLOCK = re.compile(r"```.*?```", re.S)
INLINE_CODE = re.compile(r"`[^`\n]*`")
URL = re.compile(r"https?://\S+")
PATH = re.compile(r"(?:~|\.{0,2})?/[\w.~/-]+")
HANGUL = re.compile(r"[가-힣]")
LATIN = re.compile(r"[A-Za-z]")

_phrases = None


def phrases():
    """{이름: 정규식}. 이름이 같은 줄은 '또는' 으로 묶는다. 파일이 없으면 빈 사전 — 규칙이 조용해질 뿐이다."""
    global _phrases
    if _phrases is not None:
        return _phrases
    grouped = {}
    try:
        with open(PHRASES_FILE, encoding="utf-8") as handle:
            for line in handle:
                if not line.strip() or line.startswith("#") or "\t" not in line:
                    continue
                name, pattern = line.rstrip("\n").split("\t", 1)
                grouped.setdefault(name.strip(), []).append("(?:%s)" % pattern)
    except OSError:
        grouped = {}
    _phrases = {name: re.compile("|".join(parts), re.IGNORECASE | re.MULTILINE) for name, parts in grouped.items()}
    return _phrases


def found(name, text):
    """text 에서 그 이름의 말투를 찾는다. 찾은 글(없으면 None)."""
    pattern = phrases().get(name)
    hit = pattern.search(text or "") if pattern else None
    return hit.group(0) if hit else None


def tool_guard_rows():
    """[(종류, 이름, 명령 정규식, 네 번째 칸)] — hooks/data/tool-guard.tsv."""
    rows = []
    try:
        with open(TOOL_GUARD_FILE, encoding="utf-8") as handle:
            for line in handle:
                cells = line.rstrip("\n").split("\t")
                if line.startswith("#") or len(cells) < 4:
                    continue
                rows.append((cells[0], cells[1], re.compile(cells[2], re.IGNORECASE), cells[3]))
    except OSError:
        return []
    return rows


def code_extensions():
    """코드 파일 확장자 집합. readable-code 의 언어 표가 정본이다."""
    extensions = set(EXTRA_CODE_EXTENSIONS)
    try:
        with open(LANGUAGES_FILE, encoding="utf-8") as handle:
            for language in json.load(handle).get("languages", []):
                extensions.update(ext.lower() for ext in language.get("extensions", []))
    except (OSError, ValueError, AttributeError):
        pass
    return extensions


def prose(text):
    """언어를 셀 글만 남긴다: 코드 블록·인라인 코드·주소·경로는 뺀다."""
    return PATH.sub("", URL.sub("", INLINE_CODE.sub("", CODE_BLOCK.sub("", text or ""))))


def hangul_share(text):
    """(글자 가운데 한글 비율, 센 글자 수). 글자가 없으면 (1.0, 0) — 판정하지 않는다는 뜻이다."""
    cleaned = prose(text)
    hangul, latin = len(HANGUL.findall(cleaned)), len(LATIN.findall(cleaned))
    total = hangul + latin
    return (hangul / total if total else 1.0), total


def writes_korean(text):
    """이 사람 메시지가 한국어인가. 판정할 글자가 모자라면 None."""
    cleaned = prose(text)
    hangul = len(HANGUL.findall(cleaned))
    if hangul < MIN_HANGUL_IN_PROMPT:
        return None if not LATIN.search(cleaned) else False
    share, _ = hangul_share(text)
    return share >= MIN_HANGUL_SHARE


def not_in_korean(text):
    """한국어 사용자에게 보낸 이 글이 한국어가 아닌가. (그렇다면 True, 한글 비율)."""
    share, letters = hangul_share(text)
    return letters >= MIN_LETTERS and share < MIN_HANGUL_SHARE, share


def code_reply_switch(prompt):
    """이 메시지가 '코드를 답글로' 를 켜나(on)·끄나(off)·그대로 두나(None). 파일을 바꾸라는 말이 먼저다."""
    if found("file-request", prompt):
        return "off"
    if found("code-request", prompt):
        return "on"
    return None


def state_path(session_id):
    """세션 상태 파일 경로. 세션 id 가 없으면 None."""
    safe_id = re.sub(r"[^A-Za-z0-9_-]", "", str(session_id or ""))
    if not safe_id:
        return None
    root = os.environ.get(STATE_DIR_ENV) or os.path.join(os.path.dirname(checklist_dir()), "kl-skills", "turns")
    return os.path.join(root, safe_id + ".json")


def read_state(session_id):
    """세션 상태(사전). 없거나 깨졌으면 빈 사전."""
    path = state_path(session_id)
    try:
        with open(path, encoding="utf-8") as handle:
            state = json.load(handle)
        return state if isinstance(state, dict) else {}
    except (OSError, ValueError, TypeError):
        return {}


def write_state(session_id, state):
    """세션 상태를 통째로 바꿔 쓴다. 쓰다 끊겨도 반쪽 파일이 남지 않게 옆에 쓰고 이름을 바꾼다."""
    path = state_path(session_id)
    if not path:
        return
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        partial_path = "%s.%d.tmp" % (path, os.getpid())
        with open(partial_path, "w", encoding="utf-8") as handle:
            json.dump(state, handle, ensure_ascii=False)
        os.replace(partial_path, path)
    except OSError:
        pass
