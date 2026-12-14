---
name: count-by-command
description: Count with a command, never from memory, by eye or in the head. A language model predicts words, so a count it reads off a list, adds up mentally or recalls from earlier can differ every time; a command gives the same value for the same input. Use this whenever an answer, report or document states how many of something there are - files, lines, rows, words, characters, commits, tests, items, matches, samples - or a total, difference or share built from such counts. Says which command counts what, where the usual commands are off by one or by double, what to check when a command prints 0, and how to state a count so it can be counted again. answer-check sends back a count that came out of no command, file or message. Triggers - how many, count, number of, tally, 몇 개, 몇 건, 개수, 갯수, 건수, 줄 수, 글자 수, 세어 줘, 개수 세기, 값이 달라.
---

# Count by Command

숫자를 **세지 않고 말하면** 물을 때마다 값이 달라진다. 모델은 다음에 올 말을 예측해서 쓰기 때문이다.
긴 목록을 눈으로 훑어 센 값, 머리로 더한 값, 앞에서 본 것을 떠올린 값이 모두 그렇다. 명령은 같은
입력에 늘 같은 값을 낸다. 그래서 개수는 **명령이 낸 값만** 말한다.

2026-12-14 사용자 요청으로 만들었다: "값이 달라져서 잘 세고 있는지 의문이 들어", "숫자는 항상 명령으로
세도록 강제". 그 전에 실제로 있었던 일 하나: 커밋을 "134개"라고 보고했는데 67개였다. 커밋마다 쓴 사람과
올린 사람이 두 줄로 찍힌 출력을 머리로 더해 두 배가 됐다.

## 규칙

1. **처음 말하는 개수는 이번 턴에 명령으로 센다.** 그 값이 적힌 파일이 있으면 열어서 옮긴다
2. **합계·차이·비율도 명령으로 계산한다.** `84 + 9` 같은 쉬운 덧셈도 `python3 -c 'print(84 + 9)'` 로 한다
3. **사용자가 개수를 물으면 앞에서 센 값이라도 다시 센다.** 그 사이 파일이 바뀌었을 수 있다
4. **무엇을 어떤 조건으로 셌는지 같이 말한다.** 아래 "말하는 법"
5. **셀 수 없으면 어림이라고 밝힌다.** "약 90개", "어림: 세지 않음". 어림을 센 값처럼 말하지 않는다

## 무엇을 어떻게 세나

오른쪽 칸은 흔히 쓰는 명령이 **틀린 값을 내는 자리**다.

| 셀 것 | 명령 | 틀리기 쉬운 자리 |
|---|---|---|
| 파일 | `find 폴더 -type f -name '*.md' \| wc -l` | `ls` 는 숨은 파일과 하위 폴더 안을 빠뜨린다 |
| 저장소의 파일 | `git ls-files '*.md' \| wc -l` | `find` 는 빌드 산출물까지 센다 |
| 줄 | `awk 'END{print NR}' 파일` | `wc -l` 은 마지막 줄에 줄바꿈이 없으면 하나 적다 |
| 글자 | `python3 -c 'import sys; print(len(open(sys.argv[1], encoding="utf-8").read()))' 파일` | `wc -c` 는 바이트다. 한글 한 글자가 3바이트다 |
| 어떤 말이 나온 횟수 | `grep -o '말' 파일 \| wc -l` | `grep -c` 는 그 말이 든 **줄** 수다 |
| 표(CSV)의 행 | `python3 -c 'import csv, sys; print(sum(1 for row in csv.reader(open(sys.argv[1], encoding="utf-8", newline="")) if row) - 1)' 표.csv` | `wc -l` 은 머리글, 빈 줄, 칸 속 줄바꿈까지 센다 |
| 서로 다른 값 | `cut -f1 표.tsv \| tail -n +2 \| sort -u \| wc -l` | `uniq` 만 쓰면 떨어져 있는 같은 값을 따로 센다 |
| JSON 목록의 항목 | `python3 -c 'import json, sys; print(len(json.load(open(sys.argv[1], encoding="utf-8"))))' 목록.json` | `grep -c '{'` 는 안쪽 묶음까지 센다 |
| 커밋 | `git rev-list --count HEAD` | `git log` 출력의 줄을 더하면 한 커밋이 여러 줄이다 |

## 명령이 낸 값도 의심할 때

- **0 이 나왔다** — 없는 것인지, 명령이 실패한 것인지 가른다. `2>/dev/null` 은 오류를 숨기고 0 을 남긴다.
  반드시 있는 것 하나를 같은 명령으로 찾아 0 이 아닌지 본다
- **두 값이 다르다** — 셋을 차례로 견준다
  1. 센 **시점**: 로그·대화 기록처럼 지금도 자라는 파일인가
  2. 센 **대상**: 폴더, 하위 폴더, 숨은 파일, 머리글 줄이 같은가
  3. 센 **기준**: 줄인가 횟수인가, 누적인가 새로 생긴 것인가, 중복을 뺐나
- 다른 값을 조용히 갈아 끼우지 않는다. 앞 값과 지금 값, 달라진 까닭을 같이 말한다

## 말하는 법

값 하나에 **대상과 조건**을 붙인다. 그래야 다른 사람이 같은 명령으로 같은 값을 얻는다.

```
나쁨: 위키는 65쪽입니다
좋음: 위키는 67쪽입니다 (docs/wiki 의 .md 전부, 사이드바·꼬리말 포함)
```

## 훅이 하는 일

- `prompt-rules` (메시지를 받을 때): 개수를 묻는 말이면 명령으로 세라고 한 줄 붙인다
- `answer-check` (답이 끝날 때): 답의 "숫자 + 세는 말(개·건·줄·files …)"을 이번 턴의 명령 출력, 연 파일,
  하위 작업자의 보고, 사용자 말에서 찾는다. 없으면 **한 번** 돌려보낸다
  - 앞 턴에서 세어 말한 수를 같은 값으로 다시 말하는 것은 통과한다. 세지 않고 말한 수는 다시 말해도 걸린다
  - 10 미만은 개수를 물었을 때만 본다. 작은 수는 어느 출력에나 우연히 있어서 가리는 힘이 없다.
    기준은 환경 변수 `KL_COUNT_MIN` 으로 바꾼다
  - 코드·백틱·따옴표 안, "약·최대·이하·예를 들어" 가 붙은 수는 보지 않는다
- 세는 말과 예외 말투는 `hooks/data/rule-phrases.tsv` 의 `count-*` 줄이다. 잘못 걸리면 거기에 한 줄을 더한다

## 훅이 못 보는 것

- **출력에 있는 수가 정말 그것의 개수인지는 모른다.** 출력에 67 이 있으면 무엇의 67 이든 통과한다
- "3번", "3가지" 는 차례나 보기와 가려지지 않아 보지 않는다
- 파일·슬라이드에 쓴 숫자는 보지 않는다. 답에 쓴 숫자만 본다

그래서 위 규칙은 훅이 조용해도 지킨다.
