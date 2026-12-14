**English** · [한국어](count-by-command-ko.md) · [日本語](count-by-command-ja.md) · [中文](count-by-command-zh.md) · [Español](count-by-command-es.md)

[Home](Home.md) · [Installation](Installation.md) · [How it works](How-it-works.md)

# count-by-command

Counts with a command, never from memory, by eye or in the head, so the same question gets the same number.

## Use it in Claude

Nothing to say. Ask "how many …?" and the count is made again, with a command.

## What it does

1. A count said for the first time is made with a command in that turn, or read from the file that holds it.
2. Totals, differences and shares are computed with a command too.
3. When you ask for a count, it is counted again, even if an earlier answer had it.
4. A count is stated with what was counted and how: "67 pages (every .md in docs/wiki, sidebar and footer included)".
5. A number that cannot be counted is labelled as an estimate.

## Files and scripts

`SKILL.md` has a table of what to count with which command and where the usual command is off: `wc -l` misses a last line without a line break, `grep -c` counts lines rather than matches, `wc -c` counts bytes. `hooks/data/rule-phrases.tsv` holds the counter words and the exempting phrases (lines named `count-*`).

## Hooks that back it

`prompt-rules` reminds Claude to count with a command when your message asks for a count. `answer-check` looks up every "number + counter word" of the answer in that turn's command output, opened files, subagent reports and your own message, and sends the answer back once when a number is in none of them. Repeating a count that an earlier turn made is fine. Estimates, limits ("at most 30 lines"), examples, code and quotes are not looked up.

## Limits

A number found in the output passes whatever it was counting. Numbers under 10 are looked up only when you asked for a count (`KL_COUNT_MIN` changes that). Numbers written into files and slides are not checked. Counter words are Korean and English.

---

[kl-skills](../../README.md) · MIT licensed · made for [Claude Code](https://claude.com/claude-code)
