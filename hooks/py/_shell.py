"""Read a Bash command as the list of commands it runs, not as text.

tool-guard decides from the command a model is about to run: is it a commit, a push, an rm.
Searching the raw text finds those words inside heredoc bodies, commit messages and echo
strings too (answer-check met the same thing on 2026-11-11). So the text inside heredocs is
dropped, the line is split at ; && || | and new lines, and each piece is read with shlex the way
the shell would quote it. This is not a shell parser — it only has to find where a command starts.
"""

import os
import re
import shlex
import tempfile

# 여러 줄 글(heredoc)의 본문은 명령이 아니라 글이다. answer-check 와 같은 모양이다.
HEREDOC_BODY = re.compile(r"<<-?\s*(['\"]?)(\w+)\1[^\n]*\n.*?\n[ \t]*\2[ \t]*(?=\n|$)", re.DOTALL)
# 명령과 명령 사이. 따옴표 안의 ; 는 shlex 가 아니라 이 정규식이 먼저 자르므로, 따옴표 안은 먼저 비운다.
SEPARATOR = re.compile(r"&&|\|\||[;|&\n]")
QUOTED = re.compile(r"\"(?:\\.|[^\"\\])*\"|'[^']*'")
# 명령 앞에 붙어도 실제 명령은 그 뒤에 있는 것들
PREFIX_WORDS = {"sudo", "command", "exec", "time", "nohup", "env", "builtin", "noglob"}
ASSIGNMENT = re.compile(r"^\w+=")
SHELLS = {"sh", "bash", "zsh"}


def _split_outside_quotes(text):
    """; && || | 와 줄바꿈에서 자른다. 따옴표 안의 구분자는 자르지 않는다."""
    placeholders = []

    def hide(match):
        placeholders.append(match.group(0))
        return "\0%d\0" % (len(placeholders) - 1)

    hidden = QUOTED.sub(hide, text)
    pieces = []
    for piece in SEPARATOR.split(hidden):
        pieces.append(re.sub(r"\0(\d+)\0", lambda m: placeholders[int(m.group(1))], piece))
    return pieces


def _words(piece):
    """한 조각을 셸처럼 낱말로 나눈다. 따옴표가 깨졌으면 빈칸으로만 나눈다."""
    try:
        return shlex.split(piece, comments=True)
    except ValueError:
        return piece.split()


VARIABLE = re.compile(r"\$(?:\{(\w+)\}|(\w+))")
# T=$(mktemp -d) 는 낱말로 나누면 '$(mktemp' 와 '-d)' 로 갈라진다. 그래서 조각 글 그대로 먼저 본다.
MKTEMP_ASSIGNMENT = re.compile(r"^\s*(\w+)=[\"']?(?:\$\(|`)\s*mktemp\b[^)`]*[)`][\"']?\s*$")


def expand(word, variables):
    """$이름·${이름} 을 아는 값으로 바꾼다. 모르는 변수는 그대로 둔다(그러면 쓰는 쪽이 '모름' 으로 다룬다)."""
    return VARIABLE.sub(lambda m: variables.get(m.group(1) or m.group(2), m.group(0)), word)


def walk(command, cwd, environment=None):
    """명령을 차례로 따라가며 (낱말들, 그때의 작업 폴더) 를 낸다. 앞에서 정한 변수와 cd 를 뒤 명령에 반영한다.

    2026-12-03 실제 기록 688개 명령을 돌려 보니, 'SP=<임시 폴더>; cd $SP; rm …' 꼴을 작업 폴더 기준으로 읽어
    임시 폴더 안의 rm 81건을 모두 '밖' 으로 셌다. 셸이 하듯 변수와 cd 를 따라가야 대상 경로가 맞는다.
    """
    variables = dict(environment if environment is not None else os.environ)
    found = []
    for piece in _split_outside_quotes(HEREDOC_BODY.sub("\n", command or "")):
        # T=$(mktemp -d) 는 임시 폴더다. 값을 알 수는 없지만 자리는 안다.
        temporary = MKTEMP_ASSIGNMENT.match(piece)
        if temporary:
            variables[temporary.group(1)] = os.path.join(tempfile.gettempdir(), "mktemp")
            continue
        words = _words(piece.strip(" \t({}"))
        assigned = [word for word in words if ASSIGNMENT.match(word)]
        if words and len(assigned) == len(words):
            for word in assigned:
                name, value = word.split("=", 1)
                variables[name] = expand(value, variables)
            continue
        for words_found in commands(piece):
            words_found = [expand(word, variables) for word in words_found]
            if words_found[0] == "cd" and len(words_found) > 1:
                target = os.path.expanduser(words_found[1])
                cwd = os.path.normpath(target if os.path.isabs(target) else os.path.join(cwd or "", target))
                continue
            found.append((words_found, cwd))
    return found


def commands(command, depth=0):
    """명령 글 → 실제로 도는 명령 목록 [[낱말, ...], ...]. sh -c "…" 안의 명령도 꺼낸다."""
    found = []
    for piece in _split_outside_quotes(HEREDOC_BODY.sub("\n", command or "")):
        words = _words(piece.strip(" \t({}"))
        # 앞의 환경 변수 지정과 sudo·env 같은 앞말을 걷어 내야 실제 명령이 첫 낱말이 된다
        while words and (words[0] in PREFIX_WORDS or ASSIGNMENT.match(words[0])):
            words = words[1:]
        if not words:
            continue
        if words[0] in SHELLS and len(words) > 2 and words[1] == "-c" and depth < 2:
            found.extend(commands(words[2], depth + 1))
            continue
        found.append(words)
    return found
