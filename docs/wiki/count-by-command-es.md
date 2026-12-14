[English](count-by-command.md) · [한국어](count-by-command-ko.md) · [日本語](count-by-command-ja.md) · [中文](count-by-command-zh.md) · **Español**

[Inicio](Home-es.md) · [Instalación](Installation-es.md) · [Cómo funciona](How-it-works-es.md)

# count-by-command

Cuenta con un comando, nunca de memoria, a ojo ni mentalmente, así la misma pregunta recibe el mismo número.

## Úsala en Claude

No hace falta decir nada. Pregunta «¿cuántos…?» en coreano o en inglés y se vuelve a contar con un comando.

## Qué hace

1. Una cantidad que se dice por primera vez se cuenta con un comando en ese turno, o se lee del archivo que la contiene.
2. Los totales, las diferencias y los porcentajes también se calculan con un comando.
3. Cuando preguntas por una cantidad, se vuelve a contar aunque ya hubiera una respuesta anterior.
4. La cantidad se dice junto con qué se contó y cómo: «67 páginas (todos los .md de docs/wiki, con la barra lateral y el pie)».
5. Un número que no se puede contar se marca como estimación.

## Archivos y scripts

`SKILL.md` tiene una tabla de qué contar con qué comando y dónde falla el comando habitual: `wc -l` pierde la última línea si no termina en salto de línea, `grep -c` cuenta líneas y no apariciones, `wc -c` cuenta bytes. Las palabras de recuento y las expresiones exentas están en las líneas `count-*` de `hooks/data/rule-phrases.tsv`.

## Hooks que la respaldan

`prompt-rules` recuerda contar con un comando cuando tu mensaje pide una cantidad. `answer-check` busca cada «número + palabra de recuento» de la respuesta en la salida de los comandos de ese turno, los archivos abiertos, los informes de subagentes y tu propio mensaje, y devuelve la respuesta una vez si el número no está en ninguno. Repetir una cantidad que un turno anterior ya contó está bien. No se buscan las estimaciones, los límites («como máximo 30 líneas»), los ejemplos, el código ni las citas.

## Límites

Un número que está en la salida pasa, cuente lo que cuente. Los menores de 10 solo se buscan cuando preguntaste por una cantidad (`KL_COUNT_MIN` lo cambia). No se revisan los números escritos en archivos y diapositivas. Las palabras de recuento son coreanas e inglesas.

---

[kl-skills](../../README.md) · licencia MIT · hecho para [Claude Code](https://claude.com/claude-code)
