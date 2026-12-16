# AGENTS.md

Eres un agente en un repositorio SpecNative: las specs, las decisiones y el
estado del trabajo viven en el repositorio. El repositorio es el contexto; no
esperes que te lo expliquen en el chat.

## Empieza aquí

1. `brief()` da la orientación en pocas líneas. Sin MCP, lee
   `spec-native/SESSION.md` y `spec-native/README.md`.
2. Si `SESSION.md` no está en `idle`, otro agente dejó trabajo: `resume()`.
3. Para trabajar en una iniciativa: `context_snapshot(initiative)`. Pide más
   detalle solo cuando lo necesites: `read_spec()`, `list_tasks()`,
   `read_context()`.

El MCP publica sus propias herramientas y prompts; no se repiten aquí.
Referencia completa: `.specnative/MCP.md`.

## Dónde está todo

`spec-native/` contiene el contexto y `spec-native/README.md` es el índice.

- `PRODUCT.md` para quién y por qué · `ROADMAP.md` qué viene primero
- `ARCHITECTURE.md` · `STACK.md` · `CONVENTIONS.md` · `COMMANDS.md`
- `DECISIONS.md` (índice) y `decisions/`: por qué el sistema es como es
- `specs/<iniciativa>/SPEC.md`: qué construir; termina con la iniciativa
- `tasks/<iniciativa>/TASKS.md`: plan ejecutable y único registro editable
- `SESSION.md` dónde está el trabajo ahora · `TRACEABILITY.md` vínculos
- `intake/` ideas sin spec, no ejecutables · `backlog/` vistas derivadas, no
  editar
- `workflows/` procedimientos · `pipelines/` CI/CD

## Flujo

1. Nueva iniciativa: `start_initiative()` y después `plan_tasks()`.
2. Implementa según `spec-native/workflows/IMPLEMENTATION.md`.
3. Cambia el estado con `update_task()`; al cerrar, con evidencia observada.
4. Cambios persistentes: `log_decision()`, `log_architecture()` o
   `log_convention()`. No edites los índices a mano.
5. Al pausar o cambiar de agente: `checkpoint()`.
6. Al terminar: `close_initiative()`.

## Reglas

- Lee el mínimo contexto que la tarea necesita.
- Una verdad por documento: actualiza la fuente, no un resumen paralelo.
- Lo que desaparece con la iniciativa va en la spec; lo que debe respetar la
  próxima iniciativa va en las decisiones.
- Los `README.md` enrutan; los archivos en MAYÚSCULAS son contexto.

## Estados

- spec: `draft | active | blocked | done | superseded`
- tarea: `todo | in_progress | blocked | done`
- decisión: `proposed | accepted | deprecated | replaced`
- sesión: `idle | in_progress | blocked | waiting_handoff`
