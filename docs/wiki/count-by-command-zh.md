[English](count-by-command.md) · [한국어](count-by-command-ko.md) · [日本語](count-by-command-ja.md) · **中文** · [Español](count-by-command-es.md)

[首页](Home-zh.md) · [安装](Installation-zh.md) · [工作原理](How-it-works-zh.md)

# count-by-command

数量用命令来数，不凭记忆、目测或心算，所以同样的问题得到同样的数字。

## 在 Claude 中使用

什么都不用说。用韩语或英语问“有多少个？”，它会当场用命令重新数。

## 它做什么

1. 第一次说出的数量，要在这一轮用命令数出来，或者打开记录该值的文件照抄。
2. 合计、差值和比例也用命令计算。
3. 你问数量时，即使之前回答过，也重新数一遍。
4. 说出数量时一并说明数了什么、怎么数的：“67 页（docs/wiki 里所有 .md，含侧边栏和页脚）”。
5. 数不出来的数字要标明是估计。

## 文件和脚本

`SKILL.md` 里有一张表，写明什么用哪个命令数，以及常用命令会数错的地方：`wc -l` 会漏掉没有换行的最后一行，`grep -c` 数的是行而不是次数，`wc -c` 数的是字节。量词和例外说法在 `hooks/data/rule-phrases.tsv` 的 `count-*` 行里。

## 背后的钩子检查

消息询问数量时，`prompt-rules` 会提醒用命令来数。`answer-check` 会把回答里的“数字＋量词”拿到这一轮的命令输出、打开的文件、子代理的报告和你的消息里查找，哪里都没有就把回答退回一次。重复之前某一轮数过的同一个值没有问题。估计、上限（“最多 30 行”）、举例、代码和引号里的数字不查。

## 局限

只要输出里有这个数字就会通过，不管它数的是什么。小于 10 的数字只在你询问数量时才查（用 `KL_COUNT_MIN` 调整）。写进文件和幻灯片的数字不查。量词只有韩语和英语。

---

[kl-skills](../../README.md) · MIT 许可证 · 为 [Claude Code](https://claude.com/claude-code) 打造
