<div align="center">

<img src="../../assets/hero.png" alt="kl-skills — Claude Code 용 스킬과 훅 게이트를 한 번에 설치한다. 설치 명령 두 줄과, 다시 시작하면 뜨는 배너." width="100%" />

<br />

<img src="https://img.shields.io/badge/Claude%20Code-plugin-D97757?logo=anthropic&logoColor=white" alt="Claude Code plugin" />
<img src="https://img.shields.io/badge/license-MIT-blue.svg" alt="MIT license" />
<img src="https://img.shields.io/badge/macOS%20·%20Linux%20·%20Windows-supported-57606A" alt="macOS, Linux, Windows" />
<a href="https://github.com/chanikyu/kl-skills/wiki/Home-ko"><img src="https://img.shields.io/badge/docs-wiki-2F6FEB" alt="문서 위키" /></a>

[English](../../README.md) · **한국어** · [日本語](../ja-JP/README.md) · [简体中文](../zh-CN/README.md) · [Español](../es/README.md)

[설치](#설치) · [스킬](#스킬) · [훅 게이트](#훅-게이트) · [위키](https://github.com/chanikyu/kl-skills/wiki/Home-ko)

</div>

<br />

## 한눈에

Claude Code 는 대화가 끝나면 알게 된 것을 잊고, 긴 대화에서는 "쉽게 써 줘" 같은 규칙에서 멀어진다.

`kl-skills` 는 Claude 가 알게 된 것을 위키에 남겨 다음 대화에서 다시 꺼내 쓴다. 지킬 규칙은 훅에 걸어 턴마다 검사한다.

<img src="../../assets/turn-flow.png" alt="한 턴: 세션 시작, 메시지 받음, 도구 실행 직전, 파일 쓰기, Bash 실행, 답 끝. 순간마다 그때의 훅 게이트가 돈다." width="100%" />

| 들어 있는 것 | 개수 | 하는 일 |
| --- | --: | --- |
| 스킬 | 11개 | 위키, 쉬운 답변, 코드 규칙, 개수 세기, 체크리스트, 기획, 디버깅, 문헌 조사 |
| 훅 게이트 | 14개 | 스킬 연결, 체크리스트, 답 검사, 위키 관리, 글·코드 검사 |

<br />

## 설치

```
/plugin marketplace add chanikyu/kl-skills
/plugin install kl-skills@kl-skills
```

세션을 다시 시작하면 첫 줄에 이것이 뜬다.

```
KL-SKILLS GATES v<버전> — loaded, 14 rules enforced
```

> [!IMPORTANT]
> 게이트 대부분이 Python 이다. `python3` 가 없으면 그 게이트들은 조용히 건너뛴다.

필요한 것, 업데이트, 지우기, 코덱스에서 쓰기: [설치](https://github.com/chanikyu/kl-skills/wiki/Installation-ko).

<br />

## 스킬

<img src="../../assets/parts.png" alt="메시지가 Claude Code 로 가고, Claude Code 는 스킬을 읽고, 훅 게이트의 검사를 받고, 알게 된 것을 위키에 남긴다." width="100%" />

이름을 누르면 그 스킬의 위키 페이지가 열린다. 언제 쓰이는지, 어떻게 말하면 되는지, 무엇을 하는지 적혀 있다.

| 스킬 | 하는 일 |
| --- | --- |
| [`llm-wiki-docs`](https://github.com/chanikyu/kl-skills/wiki/llm-wiki-docs-ko) | 알게 된 것을 한 주제 한 페이지로 위키에 모은다 |
| [`wiki-recall`](https://github.com/chanikyu/kl-skills/wiki/wiki-recall-ko) | 관련 위키 페이지를 찾아 답에 쓴다 |
| [`graph-doc-memory`](https://github.com/chanikyu/kl-skills/wiki/graph-doc-memory-ko) | 위키 전체를 그래프로 그려 브라우저에 띄운다 |
| [`research-to-wiki`](https://github.com/chanikyu/kl-skills/wiki/research-to-wiki-ko) | 출처마다 연구 종류와 읽은 수준을 적어 조사를 남긴다 |
| [`natural-answering`](https://github.com/chanikyu/kl-skills/wiki/natural-answering-ko) | 용어·비교 기준·결론까지의 중간 단계를 생략하지 않게 쓴다 |
| [`readable-code`](https://github.com/chanikyu/kl-skills/wiki/readable-code-ko) | 이름은 담긴 것대로, 주석에는 왜 그렇게 했는지 |
| [`no-hardcoding`](https://github.com/chanikyu/kl-skills/wiki/no-hardcoding-ko) | 목록·경로·임계값을 코드에 박지 않는다 |
| [`count-by-command`](https://github.com/chanikyu/kl-skills/wiki/count-by-command-ko) | 개수는 명령으로 세어, 같은 질문에 같은 값을 답한다 |
| [`task-checklist`](https://github.com/chanikyu/kl-skills/wiki/task-checklist-ko) | 지시를 체크리스트로 쪼개고, 모든 항목이 끝나야 마친다 |
| [`planner`](https://github.com/chanikyu/kl-skills/wiki/planner-ko) | 분야·기간에 맞춰 기획하고, 계획에서 벗어난 일을 알린다 |
| [`pipeline-debug`](https://github.com/chanikyu/kl-skills/wiki/pipeline-debug-ko) | 에러가 난 줄이 아니라 처음 틀어진 단계를 찾는다 |

스킬은 Claude 가 "대화가 설명과 맞다"고 판단할 때 읽힌다. 그래서 늘 읽힌다는 보장은 없다. `skill-match` 게이트가 메시지마다 맞는 스킬 이름을 알려 주고, 사용자가 이름을 직접 말해도 된다.

<br />

## 훅 게이트

| 언제 | 게이트 | 하는 일 |
| --- | --- | --- |
| 세션 시작 | `session-start` | 배너를 띄운다 |
| 메시지 받음 | `wiki-recall` | 관련 위키 페이지를 붙인다 |
| 메시지 받음 | `skill-match` | 이 메시지에 맞는 스킬 이름을 알려 준다 |
| 메시지 받음 | `checklist-start` | 이번 지시의 체크리스트를 쓸 자리를 알려 준다 |
| 메시지 받음 | `prompt-rules` | 메시지의 말에 걸린 내 규칙을 붙이고, 앞 답을 나무라면 앞선 내 메시지를 그대로 다시 보여 준다 |
| 도구 실행 직전 | `tool-guard` | 시키지 않은 커밋·푸시·배포와 되돌리기 어려운 명령은 나에게 묻고, `git add -A`·답글로 달라던 코드의 파일 쓰기·이미 답한 질문을 다시 묻는 질문 창은 막는다 |
| 파일 쓰기 | `wiki-index-check` | 위키 목차에 없는 페이지를 알린다 |
| 파일 쓰기 | `wiki-graph` | 위키 그래프를 다시 그린다 |
| 파일 쓰기 | `prose-check` | 위키 글에서 읽기 어려운 자리를 알린다 |
| 파일 쓰기 | `code-check` | 코드(파이썬·TypeScript·Rust·Swift·Go 등)의 모호한 이름과 빠진 설명문을, 파이썬에서는 이 기계에서만 맞는 절대경로와 긴 값 목록도 알린다 |
| 파일 쓰기 | `plan-drift` | 계획서의 틀과 이탈을 본다 |
| Bash 실행 | `after-bash` | 쉘로 고친 위키와 커밋을 알아챈다 |
| 답 끝 | `wiki-sync` | 어떻게 고쳤든 그래프를 최신으로 맞춘다 |
| 답 끝 | `answer-check` | 답을 검사하고, 필요하면 한 번 돌려보낸다 |
| 답 끝 | `checklist-check` | 체크리스트에 안 끝난 항목이 있으면 한 번 돌려보낸다 |

게이트가 답을 돌려보내면 대화에 `Stop hook feedback:` 과 이유가 뜬다. 자세한 것은 [작동 방식](https://github.com/chanikyu/kl-skills/wiki/How-it-works-ko).

<br />

## 새 소식

- **0.27** — 개수는 명령으로: 명령 출력·파일·사용자 말 어디에도 없는 개수를 답에 쓰면 `answer-check` 가 돌려보낸다(`count-by-command`)
- **0.26** — 지적을 훅으로: `tool-guard` 는 시키지 않은 커밋·푸시·배포와 되돌리기 어려운 명령을 묻고, `git add -A` 와 답글로 달라던 코드의 파일 쓰기를 막는다. `prompt-rules` 는 메시지의 말에 걸린 내 규칙을 붙이고, `answer-check` 는 한국어 사용자에게 쓴 영어 답, 예/아니요 없이 시작한 답, 묻지 않고 미룬 일을 돌려보낸다
- **0.25** — 답 속 금액: 금액을 들고 진행할지 묻는데 실제로 청구되는 돈인지 말이 없으면 `answer-check` 가 막는다(`data/charge-words.txt`)
- **0.24** — 다른 언어와 새 이름만: `code-check` 가 TypeScript·Rust·Swift·Go 등도 읽고(`data/languages.json`) 마지막 커밋에 없던 이름만 짚는다. `task-checklist` 는 뜻이 둘로 읽히면 먼저 묻고 항목마다 `→ 확인:` 을 붙인다
- **0.23** — 분야 용어: 답과 슬라이드에서 분야가 쓰지 않는 말을 `answer-check` 가 잡는다(`data/domain-terms.tsv`)
- **0.22** — `task-checklist` 와 그 게이트 두 개, `skill-match`, 그리고 이 문서 위키
- **0.21** — 관리자용 스킬(`plugin-release`, `hook-replay`)을 플러그인에서 뺐다. README 5개 언어
- **0.20** — 파일을 고친 턴은 작업 보고 6단계로 끝내야 한다
- **0.19** — `hook-replay`, `plugin-release`, `research-to-wiki`
- **0.18** — 정말로 다시 물었을 때만 막는다. 계획 이탈 알림과 위키 자동 검색

전체 기록은 `git log`.

<br />

## 보안

- 게이트와 스킬 스크립트는 네트워크를 쓰지 않는다.
- 위키·그래프·계획서·체크리스트는 사용자 컴퓨터 밖으로 나가지 않는다.
- 게이트는 판단이 안 서면 통과시킨다.

## 개발

배포, 실제 대화로 훅 확인하기, 훅 출력 규약, 파일 구조: [docs/DEVELOPMENT.md](../DEVELOPMENT.md) (영어).

## 라이선스

[MIT](../../LICENSE)
