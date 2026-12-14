<div align="center">

<img src="../../assets/hero.png" alt="kl-skills — Skills y hook gates para Claude Code, instalados juntos. Dos comandos de instalación y el banner que aparece tras reiniciar." width="100%" />

<br />

<img src="https://img.shields.io/badge/Claude%20Code-plugin-D97757?logo=anthropic&logoColor=white" alt="Claude Code plugin" />
<img src="https://img.shields.io/badge/license-MIT-blue.svg" alt="MIT license" />
<img src="https://img.shields.io/badge/macOS%20·%20Linux%20·%20Windows-supported-57606A" alt="macOS, Linux, Windows" />
<a href="https://github.com/chanikyu/kl-skills/wiki/Home-es"><img src="https://img.shields.io/badge/docs-wiki-2F6FEB" alt="Wiki de documentación" /></a>

[English](../../README.md) · [한국어](../ko-KR/README.md) · [日本語](../ja-JP/README.md) · [简体中文](../zh-CN/README.md) · **Español**

[Instalación](#instalación) · [Skills](#skills) · [Hook gates](#hook-gates) · [Wiki](https://github.com/chanikyu/kl-skills/wiki/Home-es)

</div>

<br />

## De un vistazo

Claude Code olvida lo que aprendió cuando termina una conversación, y en una conversación larga se aleja de reglas como «escríbelo sencillo».

kl-skills guarda lo que Claude aprende en una wiki y lo recupera más tarde. Las reglas van en hooks que revisan cada turno.

<img src="../../assets/turn-flow.png" alt="Un turno: empieza la sesión, llega un mensaje, una herramienta va a ejecutarse, se escriben archivos, se ejecuta Bash, termina la respuesta. En cada momento se ejecutan sus hook gates." width="100%" />

| Incluye | Cantidad | Qué hace |
| --- | --: | --- |
| Skills | 11 | Wiki, respuestas claras, reglas de código, recuentos, listas de comprobación, planificación, depuración, investigación |
| Hook gates | 14 | Elegir la skill, listas de comprobación, revisión de respuestas, mantenimiento de la wiki, revisión de textos y código |

<br />

## Instalación

```
/plugin marketplace add chanikyu/kl-skills
/plugin install kl-skills@kl-skills
```

Reinicia la sesión. La primera línea debería decir:

```
KL-SKILLS GATES v<version> — loaded, 14 rules enforced
```

> [!IMPORTANT]
> La mayoría de los gates están escritos en Python. Sin `python3`, se omiten en silencio.

> [!NOTE]
> Los mensajes de los gates y las reglas de escritura están pensados primero para el coreano. En español solo se revisan siglas sin definir y frases demasiado largas.

Requisitos, actualizar, desinstalar y usarlo en Codex: [Instalación](https://github.com/chanikyu/kl-skills/wiki/Installation-es).

<br />

## Skills

<img src="../../assets/parts.png" alt="Tu mensaje llega a Claude Code, que lee las skills, pasa la revisión de los hook gates y guarda lo que aprende en la wiki." width="100%" />

Cada nombre abre su página de la wiki: cuándo se aplica, qué decir y qué hace.

| Skill | Qué hace |
| --- | --- |
| [`llm-wiki-docs`](https://github.com/chanikyu/kl-skills/wiki/llm-wiki-docs-es) | Guarda lo que aprendes en una wiki, una página por tema |
| [`wiki-recall`](https://github.com/chanikyu/kl-skills/wiki/wiki-recall-es) | Busca páginas relacionadas de la wiki y las usa en la respuesta |
| [`graph-doc-memory`](https://github.com/chanikyu/kl-skills/wiki/graph-doc-memory-es) | Dibuja toda la wiki como un grafo en el navegador |
| [`research-to-wiki`](https://github.com/chanikyu/kl-skills/wiki/research-to-wiki-es) | Registra la investigación con el tipo de estudio de cada fuente y cuánto se leyó |
| [`natural-answering`](https://github.com/chanikyu/kl-skills/wiki/natural-answering-es) | Escribe sin saltarse términos, puntos de comparación ni el paso hasta la conclusión |
| [`readable-code`](https://github.com/chanikyu/kl-skills/wiki/readable-code-es) | Los nombres dicen qué contienen; los comentarios, por qué |
| [`no-hardcoding`](https://github.com/chanikyu/kl-skills/wiki/no-hardcoding-es) | Mantiene listas, rutas y umbrales fuera del código |
| [`count-by-command`](https://github.com/chanikyu/kl-skills/wiki/count-by-command-es) | Cuenta con un comando, así la misma pregunta recibe el mismo número |
| [`task-checklist`](https://github.com/chanikyu/kl-skills/wiki/task-checklist-es) | Convierte cada instrucción en una lista de comprobación y solo termina cuando todos los puntos están hechos |
| [`planner`](https://github.com/chanikyu/kl-skills/wiki/planner-es) | Planifica según el campo y el horizonte, y avisa del trabajo que se desvía del plan |
| [`pipeline-debug`](https://github.com/chanikyu/kl-skills/wiki/pipeline-debug-es) | Busca la primera etapa que salió mal, no la línea que falló |

Una skill se carga cuando Claude juzga que la conversación encaja con su descripción, y eso no está garantizado. El gate `skill-match` nombra la skill adecuada en cada mensaje, y siempre puedes nombrarla tú.

<br />

## Hook gates

| Cuándo | Gate | Qué hace |
| --- | --- | --- |
| Empieza la sesión | `session-start` | Muestra el banner |
| Llega un mensaje | `wiki-recall` | Adjunta páginas relacionadas de la wiki |
| Llega un mensaje | `skill-match` | Nombra la skill que corresponde a este mensaje |
| Llega un mensaje | `checklist-start` | Dice dónde escribir la lista de comprobación de esta instrucción |
| Llega un mensaje | `prompt-rules` | Adjunta tus propias reglas que piden las palabras del mensaje y, cuando reprochas la respuesta anterior, vuelve a mostrar tus mensajes anteriores tal cual |
| Una herramienta va a ejecutarse | `tool-guard` | Te pregunta antes de commits, pushes y despliegues que no pediste y antes de comandos irreversibles; rechaza `git add -A`, escribir archivos de código cuando pediste el código en la respuesta y ventanas de pregunta que repiten una pregunta ya respondida |
| Se escribe un archivo | `wiki-index-check` | Avisa de una página de la wiki que falta en el índice |
| Se escribe un archivo | `wiki-graph` | Vuelve a dibujar el grafo de la wiki |
| Se escribe un archivo | `prose-check` | Señala los puntos difíciles de leer en las páginas de la wiki |
| Se escribe un archivo | `code-check` | Señala nombres vagos y docstrings que faltan en el código (Python, TypeScript, Rust, Swift, Go y más), y en Python rutas absolutas que solo sirven en esta máquina y tablas largas de valores |
| Se escribe un archivo | `plan-drift` | Revisa el marco del plan y sus desvíos |
| Se ejecuta Bash | `after-bash` | Detecta ediciones de la wiki y commits hechos en la shell |
| Termina la respuesta | `wiki-sync` | Pone el grafo al día, sin importar cómo se editaron las páginas |
| Termina la respuesta | `answer-check` | Revisa la respuesta y la devuelve una vez si hace falta |
| Termina la respuesta | `checklist-check` | Devuelve la respuesta una vez si queda un punto abierto en la lista |

Cuando un gate devuelve una respuesta, Claude Code muestra `Stop hook feedback:` con el motivo. Más en [Cómo funciona](https://github.com/chanikyu/kl-skills/wiki/How-it-works-es).

<br />

## Novedades

- **0.27** — los recuentos salen de comandos: `answer-check` devuelve una cantidad que no está en ningún comando, archivo o mensaje tuyo (`count-by-command`)
- **0.26** — tus correcciones como hooks: `tool-guard` pregunta antes de commits, pushes y despliegues que no pediste y antes de comandos irreversibles, y rechaza `git add -A` y escribir archivos de código cuando pediste el código en la respuesta; `prompt-rules` adjunta tus reglas cuando un mensaje las pide; `answer-check` devuelve respuestas en inglés a quien escribe en coreano, preguntas de sí o no sin un sí o un no primero y trabajo aplazado sin preguntar
- **0.25** — importes en las respuestas: `answer-check` frena una respuesta que pide seguir adelante con un coste sin decir si ese dinero se cobra de verdad (`data/charge-words.txt`)
- **0.24** — más lenguajes y solo nombres nuevos: `code-check` también lee TypeScript, Rust, Swift, Go y más (`data/languages.json`) y solo señala nombres que no estaban en el último commit; `task-checklist` pregunta primero si algo se entiende de dos maneras y termina cada punto con `→ comprobar:`
- **0.23** — términos del campo: `answer-check` señala palabras que el campo no usa, en respuestas y diapositivas (`data/domain-terms.tsv`)
- **0.22** — `task-checklist` con sus dos gates, `skill-match` y esta wiki de documentación
- **0.21** — las skills de mantenimiento (`plugin-release`, `hook-replay`) salieron del plugin; README en cinco idiomas
- **0.20** — un turno que cambió archivos debe terminar con un informe de trabajo en seis pasos
- **0.19** — `hook-replay`, `plugin-release` y `research-to-wiki`
- **0.18** — bloquea solo cuando de verdad volviste a preguntar; desvíos del plan y búsqueda en la wiki

Historial completo: `git log`.

<br />

## Seguridad

- Los gates y los scripts de las skills no usan la red.
- La wiki, su grafo, tus planes y tus listas de comprobación se quedan en tu equipo.
- Cuando un gate no puede decidir, deja pasar el turno.

## Desarrollo

Publicar cambios, probar hooks con conversaciones reales, el contrato de salida de los hooks y el mapa de archivos: [docs/DEVELOPMENT.md](../DEVELOPMENT.md) (en inglés).

## Licencia

[MIT](../../LICENSE)
