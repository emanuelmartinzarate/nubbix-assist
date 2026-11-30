# Nubbix Assist — asistente RAG de conocimiento interno

Chatbot por CLI que responde preguntas de empleados de Nubbix sobre políticas de HR, IT y Finance
usando **solo** la documentación oficial (`data/corpus/`), cita los chunks que usó y rechaza
cuando la respuesta no está en el corpus. Búsqueda híbrida (vectorial en Chroma + BM25, fusionadas
con RRF) y una suite de evals que mide **retrieval** y **generación** por separado, para dos
estrategias de chunking.

**Resultado en una línea:** con chunking por encabezados (`headers`), embedder local y búsqueda
híbrida, el retrieval trae el chunk correcto en el top 5 en el **100%** de las preguntas
(recall@5 = 1,000) y el **88,5%** de las respuestas queda totalmente sostenida por sus citas
(groundedness media 0,956). Rechaza correctamente el **100%** de las preguntas fuera de alcance,
con **0%** de rechazos indebidos. La corrida completa de generación cuesta USD 0,02.

---

## Cómo probarlo (para quien evalúa)

Desde un clon limpio, en este orden. Toma unos 5 minutos; la primera ingesta descarga el
modelo de embeddings (~465 MB).

| Paso | Comando | Qué deberías ver | Necesita |
|---|---|---|---|
| 1. Instalar | ver [§1 Setup](#1-setup) | — | Python 3.12 |
| 2. Tests | `pytest -q` | `133 passed` (sin red ni keys) | nada |
| 3. Ingesta | `python -m ingest.ingest --strategy headers` y `python -m ingest.ingest --strategy fixed` | `18 chunks indexados…` y `35 chunks indexados…` | nada |
| 4. Evals de retrieval | `python evals/runner.py retrieval --embedders local` | la tabla de §7 (headers híbrido: recall@5 = 1,000) | nada |
| 5. Consulta | `python src/main.py "¿Con cuánta anticipación tengo que pedir las vacaciones?"` | JSON con cita a `hr_policies.md_0` ([§2](#2-uso)) | `ANTHROPIC_API_KEY` |
| 6. Rechazo | `python src/main.py "¿Nubbix tiene estacionamiento para empleados en la oficina?"` | la frase de rechazo y `chunks_related: []` | `ANTHROPIC_API_KEY` |
| 7. Evals de generación | `python evals/runner.py generation` | la tabla de §8 (~4 min, ~USD 0,02) | `ANTHROPIC_API_KEY` y `OPENAI_API_KEY` |

**Sin ninguna API key** se pueden correr los pasos 1 a 4: tests, ingesta completa y la
comparación de chunking con sus métricas. Las corridas que respaldan cada número del README ya
están commiteadas en `evals/results/` (JSON con el detalle por pregunta y `.md` con las tablas),
así que los resultados de los pasos 5 a 7 también se pueden revisar sin ejecutarlos.

Los evals de generación pueden diferir en ±0,04 de los publicados, porque el generador no es
determinista entre corridas (ver §12). Los de retrieval tienen que dar exactamente igual.

---

## Contenido

1. [Setup](#1-setup)
2. [Uso](#2-uso)
3. [Corpus](#3-corpus)
4. [Arquitectura](#4-arquitectura)
5. [Estrategias de chunking](#5-estrategias-de-chunking)
6. [Golden dataset](#6-golden-dataset)
7. [Resultados de retrieval y decisión de chunking](#7-resultados-de-retrieval-y-decisión-de-chunking)
8. [Resultados de generación (groundedness)](#8-resultados-de-generación-groundedness)
9. [Rechazo honesto (bonus)](#9-rechazo-honesto-bonus)
10. [Decisiones técnicas](#10-decisiones-técnicas)
11. [Costo](#11-costo)
12. [Limitaciones y trabajo futuro](#12-limitaciones-y-trabajo-futuro)
13. [Uso de IA en el desarrollo](#13-uso-de-ia-en-el-desarrollo)
14. [Variables de entorno](#14-variables-de-entorno)

---

## 1. Setup

Requisitos: Python 3.12, ~500 MB libres para el modelo de embeddings local (se descarga solo la
primera vez, en `data/models/`).

```bash
git clone https://github.com/emanuelmartinzarate/nubbix-assist.git
cd nubbix-assist
python3.12 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env    # completar ANTHROPIC_API_KEY (y OPENAI_API_KEY, ver abajo)
```

Si `python3.12 -m venv` falla porque falta `ensurepip` (Debian/Ubuntu sin `python3.12-venv`),
con [uv](https://docs.astral.sh/uv/) alcanza: `uv venv --python 3.12 .venv && source
.venv/bin/activate && uv pip install -r requirements.txt`. Así se verificó la instalación desde
un clon limpio.

| Key | Para qué | ¿Obligatoria? |
|---|---|---|
| `ANTHROPIC_API_KEY` | generar respuestas (`claude-haiku-5-5`) | sí, para consultar |
| `OPENAI_API_KEY` | juez de groundedness (`gpt-6-luna`) y embedder `openai` | solo para `evals/runner.py generation` y para comparar embeddings |

La ingesta y los evals de retrieval con el embedder local **no necesitan ninguna key**.

## 2. Uso

### Ingesta (una vez por estrategia y embedder)

```bash
python -m ingest.ingest --strategy headers            # 18 chunks → data/index/
python -m ingest.ingest --strategy fixed              # 35 chunks
python -m ingest.ingest --strategy headers --embedder openai   # opcional, para la comparación
```

Cada corrida deja persistidos una colección Chroma (`<estrategia>__<embedder>`), su índice BM25
(JSON, uno por colección para que re-ingestar con un embedder no afecte al otro) y una **ficha** (`data/index/manifests/*.json`) con el hash del corpus, los
parámetros, el modelo y las dimensiones. Consultar nunca reindexa: si falta el índice, o se
construyó con otro modelo de embeddings, la CLI dice qué comando correr y sale con código 2.

### Consulta

```bash
python src/main.py "¿Con cuánta anticipación tengo que pedir las vacaciones?"
```

```json
{
  "user_question": "¿Con cuánta anticipación tengo que pedir las vacaciones?",
  "system_answer": "Las solicitudes de vacaciones deben ingresarse en el portal de People con al menos 15 días de anticipación [hr_policies.md_0].",
  "chunks_related": [
    {
      "chunk_id": "hr_policies.md_0",
      "source": "hr_policies.md",
      "section": "Licencias y Vacaciones",
      "content": "# Políticas de Recursos Humanos - Nubbix\n## Licencias y Vacaciones\nTodos los empleados con más de 6 meses en Nubbix tienen derecho a 14 días corridos de vacaciones anuales. Las solicitudes deben ingresarse en el portal de People con al menos 15 días de anticipación.\n...",
      "score": 0.032787
    }
  ]
}
```

(Salida real, guardada en `docs/examples/directa.json`.) `chunks_related` contiene **solo los
chunks citados** con `[chunk_id]` en la respuesta, no todo el top 5. `score` es el puntaje **RRF**
del retrieval híbrido (ver §10): sirve para ordenar, no es una probabilidad ni está en escala 0–1.

Opciones: `--strategy {headers,fixed}`, `--embedder {local,openai}`, `--provider
{anthropic,openai}`, `--mode {vector,bm25,hybrid}`, `--no-cache`, `--verbose` (chunks recuperados
con sus rankings, tokens, costo y latencia a stderr). Códigos de salida: `0` ok, `1` error del LLM
tras los reintentos, `2` error de uso o de configuración (pregunta vacía, índice ausente, falta
una key).

### Evals

```bash
python evals/runner.py retrieval                    # headers+fixed × local+openai × vector/bm25/hybrid
python evals/runner.py retrieval --embedders local  # sin ninguna key
python evals/runner.py generation                   # headers y fixed; genera Anthropic, juzga OpenAI
python evals/runner.py generation --limit 3         # prueba barata antes de la corrida completa
pytest -q                                           # 133 tests (unitarios, sin red)
```

Cada corrida escribe `evals/results/<timestamp>_{retrieval,generation}.{json,md}`: el JSON trae
el detalle por pregunta y las fichas de los índices evaluados, y el `.md`, las tablas. **Todos los
números de este README salen de esos archivos**, citados en cada tabla.

## 3. Corpus

Tres documentos Markdown provistos por la consigna, sin modificar (`data/corpus/`, 8,3 KB en
total):

| Documento | Secciones `##` | Temas |
|---|---|---|
| `hr_policies.md` | 6 | vacaciones y licencias especiales, home office, enfermedad, cumpleaños, feriados, beneficios |
| `it_manual.md` | 6 | accesos, hardware y robo/pérdida, contraseñas y MFA, datos y backups, soporte y SLA, offboarding |
| `finance_processes.md` | 6 | reintegros, compras y aprobaciones, sueldos, capacitación, bonos, facturación |

Tiene muchos **datos exactos que se parecen** (14 / 15 / 10 / 3 días; USD 200 / 2000 / 500;
`#it-ops` / `#it-help` / `#people-avisos`) y temas que **cruzan documentos** (el crédito de
capacitación lo define HR y se rinde en Finance; el robo de un equipo lo gestiona IT y el
reintegro, Finance). Por eso importan tanto la búsqueda léxica como las citas.

## 4. Arquitectura

Ingesta y consulta son **procesos separados**, y solo se comunican a través del índice persistido.

```mermaid
flowchart LR
    subgraph Ingesta["Ingesta — python -m ingest.ingest"]
        C[data/corpus/*.md] --> K{chunking<br/>headers / fixed}
        K --> E[embeddings<br/>local e5-small / OpenAI]
        K --> T[tokenización ES<br/>minúsculas, sin tildes, stemming]
        E --> V[(Chroma<br/>colección por estrategia × embedder)]
        T --> B[(BM25 en JSON<br/>por colección)]
        K --> M[ficha / manifest]
    end
    subgraph Consulta["Consulta — python src/main.py"]
        Q[pregunta] --> QE[embedding de la consulta]
        Q --> QT[tokens BM25]
        QE --> VS[ranking vectorial<br/>coseno]
        QT --> LS[ranking BM25]
        VS --> F[RRF k=60 → top 5]
        LS --> F
        F --> P[prompt answer_v1.yaml<br/>chunks con su id]
        P --> L[LLM<br/>Anthropic / OpenAI]
        L --> X{¿JSON válido y citas<br/>a ids recuperados?}
        X -- no --> L
        X -- sí --> O["{user_question, system_answer, chunks_related}"]
    end
    V -.-> VS
    B -.-> LS
    M -.->|valida modelo| QE
```

| Carpeta | Contenido |
|---|---|
| `ingest/` | `chunking.py` (las dos estrategias), `ingest.py` (comando), `inspect_chunks.py` (ver los chunks a ojo) |
| `src/assist/` | `retrieval.py` (vector, BM25, RRF), `generation.py` (prompt, citas, rechazo, reintentos), `index_store.py`, `lexical.py`, `embeddings.py`, `providers/` (Anthropic y OpenAI intercambiables), caché, métricas y precios |
| `evals/` | `dataset.jsonl`, `runner.py`, `retrieval_metrics.py`, `judge.py`, `generation_metrics.py`, `results/` |
| `prompts/` | `answer_v1.yaml` (generación + frase de rechazo), `judge_v1.yaml` y `judge_v2.yaml` (juez) |

Robustez de la consulta: si el LLM devuelve JSON roto o cita un id que no estaba en el contexto
(o lo escribe con espacios, `[ hr_policies.md_0 ]`), se reintenta con el error explicado (hasta 2
veces). Las citas duplicadas se deduplican conservando el orden. Errores 429/5xx/timeout:
backoff exponencial. Cada request queda en `data/metrics.jsonl` con tokens, costo, latencia,
chunks recuperados y sus rankings.

## 5. Estrategias de chunking

| | `headers` | `fixed` |
|---|---|---|
| Regla | 1 chunk por sección `##`, con el título del documento y el de la sección adelante; subdivide solo si una sección pasa de 1.200 caracteres | ventana de 300 caracteres con 60 de overlap, por documento, cortando en el espacio más cercano; sin encabezado agregado |
| Chunks | 18 (314–598 caracteres) | 35 (94–300 caracteres) |
| A favor | cada chunk es una política completa y se entiende sola; el encabezado da contexto semántico al embedding y a BM25 | no depende de la estructura del documento; sirve para texto sin encabezados |
| En contra | si una sección mezcla temas, el chunk es más "ancho" que la pregunta | parte oraciones y listas; el mismo dato puede quedar repartido entre dos chunks |

`chunk_id = <archivo>_<n>`, con `n` correlativo por documento dentro de cada estrategia. Cada
chunk guarda `source`, `section`, `strategy`, `chunk_index` y offsets `char_start`/`char_end` sobre
el documento original.

**Parámetros de `fixed` (300 / 60), fijados leyendo los 35 chunks** (`python -m
ingest.inspect_chunks --strategy fixed`, notas en `docs/chunking-notes.md`):

- Ninguna cifra ni término exacto queda partido (`$45,000 ARS`, `USD 2000`, `#it-ops`,
  `ExpenseHub`, `it@nubbix.com`): los cortes caen siempre entre palabras.
- Supera con margen el mínimo de 20 chunks de la consigna (35).
- Muestra los problemas típicos de la estrategia, que es lo que se quiere medir: oraciones
  partidas (los aumentos por mérito quedan entre `finance_processes.md_8` y `_9`), listas cortadas
  (las licencias especiales empiezan en `hr_policies.md_0` y siguen en `_1`), chunks que mezclan
  el final de una sección con el comienzo de la siguiente.
- Ventanas más grandes (400 / 80, ≈ 25 chunks) reducirían la fragmentación, pero acercarían
  `fixed` a `headers` y la comparación aportaría menos información.

## 6. Golden dataset

`evals/dataset.jsonl`: **32 preguntas**, con los chunks esperados etiquetados por separado para
cada estrategia (los ids no coinciden entre `headers` y `fixed`).

| Tipo | Cantidad | Qué prueba | Ejemplo |
|---|---|---|---|
| `direct` | 8 | dato literal | "¿Cada cuántos años se renuevan los equipos de cómputo?" |
| `synonym` | 7 | la pregunta no usa las palabras del documento | "¿La empresa me ayuda a pagar el **wifi** cuando trabajo desde mi casa?" (el corpus dice "estipendio para conectividad") |
| `cross_doc` | 6 | la respuesta necesita dos documentos | "Mi certificación sale 800 dólares: ¿cuánto me cubre Nubbix y qué aprobaciones necesito por la diferencia?" (HR + Finance) |
| `distractor` | 5 | hay datos parecidos cerca | "Me caso en marzo, ¿cuántos días de licencia me dan?" (al lado de nacimiento, fallecimiento y estudio) |
| `out_of_scope` | 6 | no está en el corpus: 3 claras y 3 "casi dentro" | "¿Cuál es el monto máximo diario para hotel en un viaje?" (solo hay tope para comidas) |

Cada fila tiene `id`, `question`, `type`, `sources`, `expected_answer`,
`expected_chunks: {headers: [...], fixed: [...]}` y `out_of_scope`.

**Regla de etiquetado:** un chunk es esperado si contiene al menos un dato necesario para la
respuesta **que no esté completo en otro chunk esperado**. La segunda mitad se agregó en la
revisión (§13): con el overlap de `fixed` el mismo dato aparece a veces en dos chunks seguidos, y
contar las dos copias castigaba el recall por no traer una copia redundante. `tests/test_dataset.py`
valida conteos por tipo, que cada id esperado exista en el chunking actual y que las `cross_doc`
tengan al menos dos documentos.

## 7. Resultados de retrieval y decisión de chunking

Fuente: `evals/results/20261130-033829_retrieval.md` (26 preguntas dentro del alcance,
`top_k = 5`, el mismo dataset para todo).

### Comparación de chunking (embedder local, búsqueda híbrida)

| Estrategia | precision@5 | recall@5 | hit@5 | MRR |
|---|---|---|---|---|
| **headers** | 0,262 | **1,000** | **1,000** | **0,901** |
| fixed | 0,269 | 0,879 | 0,923 | 0,740 |

**Cómo leer `precision@5`:** casi todas las preguntas tienen 1 o 2 chunks esperados, así que con 5
recuperados el techo práctico ronda 0,26–0,30. No discrimina entre estrategias. Las métricas que
importan son recall (¿llegó todo lo necesario al LLM?) y MRR (¿qué tan arriba?).

Curva en k = 1, 3, 5 (híbrido, local):

| Estrategia | R@1 | R@3 | R@5 |
|---|---|---|---|
| headers | 0,718 | 0,949 | 1,000 |
| fixed | 0,485 | 0,740 | 0,879 |

Por tipo de pregunta (recall@5, híbrido, local):

| Estrategia | direct | synonym | cross_doc | distractor |
|---|---|---|---|---|
| headers | 1,000 | 1,000 | 1,000 | 1,000 |
| fixed | 0,938 | **0,714** | 0,892 | 1,000 |

`fixed` falla donde se espera: en los **sinónimos**, porque un chunk de 300 caracteres sin
encabezado tiene menos contexto semántico. Por ejemplo, q12 ("estoy en un bar con wifi abierto…")
necesita `it_manual.md_6`, que menciona la VPN entre los backups y el comienzo de otra sección, y
no entra en el top 5.

### Decisión: `headers`

`headers` gana en todas las métricas que importan: recall@5 1,000 contra 0,879, MRR 0,901 contra
0,740, y R@1 0,718 contra 0,485. También gana en generación (§8). Este corpus tiene secciones
cortas (≤ 600 caracteres) y autocontenidas, que es el mejor caso para `headers`. El trade-off es
que con documentos de secciones largas o sin estructura, `headers` caería en la subdivisión por
tamaño y la ventaja se achicaría. Es el default de `CHUNK_STRATEGY`.

### Embeddings: local contra OpenAI

| Estrategia | Embedder | recall@5 | hit@5 | MRR (híbrido) | MRR (solo vector) |
|---|---|---|---|---|---|
| headers | local (`multilingual-e5-small`, 384 d) | 1,000 | 1,000 | 0,901 | 0,897 |
| headers | OpenAI (`text-embedding-3-small`, 1536 d) | 1,000 | 1,000 | 0,917 | 0,981 |
| fixed | local | 0,879 | 0,923 | 0,740 | 0,726 |
| fixed | OpenAI | 0,908 | 0,962 | 0,853 | 0,859 |

- El efecto del embedder es **menor que el de la estrategia**: con `headers`, los dos llegan a
  recall 1,000 y OpenAI solo ordena un poco mejor (+0,016 de MRR). Con `fixed`, OpenAI compensa
  parte de la pérdida de contexto (+0,113 de MRR), o sea que embedder y estrategia interactúan.
- **Default: `local`.** Mismo recall con `headers`, no necesita key, es gratis y funciona
  offline. Cualquiera que clone el repo puede indexar y evaluar el retrieval sin credenciales.

### Qué aporta cada modo de búsqueda

| Estrategia | Embedder | vector | bm25 | hybrid |
|---|---|---|---|---|
| headers | local | 0,981 | 0,923 | **1,000** |
| fixed | local | 0,837 | 0,697 | **0,879** |

(recall@5.) El híbrido nunca queda por debajo del mejor de los dos. El runner lista los casos
donde uno rescata lo que el otro pierde (hit@5):

- **Solo el vectorial acierta:** q09 (wifi → "conectividad") y q12 (bar con wifi abierto →
  "Wi-Fi públicas"), que son sinónimos y BM25 no tiene la palabra.
- **Solo BM25 acierta (`fixed`):** q10 ("la obra social de mi **familia**" → "grupo **familiar**
  directo") y q20 ("mi **certificación**… qué **aprobaciones**" → "certificaciones", "aprobación").
  El stemming en español hace coincidir las formas de la misma palabra, justo donde el chunk
  corto sin encabezado le da poco contexto al embedding.

Una observación honesta: con el embedder de OpenAI y `headers`, el vectorial **solo** tiene mejor
MRR (0,981) que el híbrido (0,917). Con un embedding muy bueno, BM25 a veces sube un chunk
equivocado que comparte palabras. Se mantiene el híbrido porque es más robusto en el caso
general (siglas, montos, `#canales`) y porque con `fixed` es el que rescata q10 y q20.

## 8. Resultados de generación (groundedness)

Fuente: `evals/results/20261130-031606_generation.md`. Genera `claude-haiku-5-5`, juzga
`gpt-6-luna` (otro proveedor), embedder local, búsqueda híbrida, sin caché, 32 preguntas por
estrategia.

| Estrategia | Groundedness media | Totalmente sostenidas | Con al menos una cita | Citas a chunks recuperados | Latencia p50 / p95 |
|---|---|---|---|---|---|
| **headers** | **0,956** | **88,5%** (23/26) | 100% | 100% | 1,37 s / 2,25 s |
| fixed | 0,797 | 60,0% (15/25) | 100% | 100% | 1,53 s / 2,73 s |

**Método (LLM-as-judge):** el juez (`prompts/judge_v2.yaml`) descompone cada respuesta en
afirmaciones atómicas y marca cada una como sostenida solo si los **chunks citados** la
respaldan explícitamente. Por respuesta, `groundedness = sostenidas / total` y `grounded =
(sostenidas == total)`. Los rechazos no se juzgan. Una respuesta sin citas cuenta como 0. El juez
es de otro proveedor que el generador para no evaluar con el mismo sesgo (el runner rechaza la
misma combinación con código 2). La salida se valida con JSON Schema, con reintentos.

**Por qué pierde `fixed` también acá:** el dato queda repartido entre dos chunks seguidos y el
modelo cita uno solo, o el chunk se corta a mitad de frase y el modelo la completa. El caso más
claro es q06: el chunk termina en "adjuntado dentro de las 48 horas de" y Haiku completa "**de la
ausencia**", cuando el corpus dice "**de la reincorporación**". Es un dato falso, producido por el
chunking y no por el modelo.

**Auditoría del juez:** las 17 respuestas que `judge_v1` marcó con afirmaciones no sostenidas se
revisaron a mano contra los chunks (`docs/judge-audit.md`). El juez tenía dos errores
sistemáticos: falsos negativos con paráfrasis o reglas aplicadas al caso, y frases de rechazo
parcial ("no encontré…") contadas como datos. `judge_v2` corrige solo esos dos. Sobre las mismas
respuestas, la groundedness de `headers` pasa de 0,944 a 0,992 y la de `fixed`, de 0,775 a 0,847.
El ranking entre estrategias no cambia.

## 9. Rechazo honesto (bonus)

Si los chunks recuperados no tienen la respuesta, el sistema responde exactamente
`"No encontré esta información en la documentación oficial de Nubbix."` con
`chunks_related: []`. La frase vive en `prompts/answer_v1.yaml`. Decide el LLM siguiendo el
prompt; no hay umbral de score, porque RRF no es comparable entre consultas. El reconocimiento
del rechazo tolera variaciones menores (mayúsculas, punto final, citas agregadas).

```bash
python src/main.py "¿Nubbix tiene estacionamiento para empleados en la oficina?"
```

```json
{
  "user_question": "¿Nubbix tiene estacionamiento para empleados en la oficina?",
  "system_answer": "No encontré esta información en la documentación oficial de Nubbix.",
  "chunks_related": []
}
```

| Estrategia | Rechazo correcto (6 fuera de alcance) | Rechazo indebido (26 dentro del alcance) |
|---|---|---|
| headers | **100%** (6/6) | **0%** |
| fixed | 100% (6/6) | 3,9% (1/26: q12, porque el chunk de la VPN no se recuperó) |

(Fuente: `20261130-031606_generation.md`.) Las 3 preguntas "casi dentro" (vacaciones con 3 meses
de antigüedad, tope de hotel, licencia por mudanza) son las difíciles: tocan una sección real a la
que le falta justo el dato preguntado. En las preguntas que cruzan documentos, el modelo también
hace **rechazos parciales**: responde lo que está y dice qué parte no encontró.

## 10. Decisiones técnicas

| Decisión | Elección | Por qué / trade-off |
|---|---|---|
| Embeddings | `intfloat/multilingual-e5-small` (384 d) con `fastembed` (ONNX, CPU), con los prefijos `query:`/`passage:` del modelo; alternativa `text-embedding-3-small` (1536 d) | multilingüe, sin key, ~465 MB. El MiniLM nativo de fastembed trunca a 128 tokens y cortaría secciones de `headers`. Ver §7 para la comparación con OpenAI |
| Vector DB | Chroma local persistente, distancia coseno, una colección por estrategia × embedder | sin servicio externo, reproducible. Los embeddings se calculan afuera y se pasan explícitos: el mismo código sirve para los dos embedders, y la ficha valida que consulta e índice usen el mismo modelo |
| Búsqueda léxica | BM25 (`rank-bm25`) persistido en JSON (no pickle). Tokenización: minúsculas, sin tildes, stemming español (`snowballstemmer`), igual para chunks y consultas | Chroma local no trae búsqueda híbrida nativa (la Search API con texto completo es solo de Chroma Cloud). Separar los dos índices deja medir cada modo por su cuenta. Los términos con símbolos se normalizan: `#it-ops` aparece aunque el usuario escriba `it-ops`, y `$45,000` aunque escriba `45000` o `45.000` |
| Fusión | Reciprocal Rank Fusion, `score = Σ 1 / (60 + rank)` sobre el ranking vectorial completo y los chunks con score BM25 > 0 | usa posiciones y no puntajes, así que no hay que normalizar coseno contra BM25, que están en escalas distintas. Un chunk sin ningún término en común con la consulta no recibe posición léxica (si no, sumaría puntos en orden de corpus). `k = 60` es el valor estándar de la literatura; con 18–35 chunks no hay datos para calibrarlo sin sobreajustar |
| `top_k` | 5 | con `headers` cubre el 100% de los esperados (R@3 = 0,949, R@5 = 1,000) y entra holgado en el contexto del LLM |
| Generador | `claude-haiku-5-5`, temperatura 0, salida JSON `{"answer"}` con citas en línea | barato y rápido para respuestas de 1–4 oraciones. `--provider openai` lo cambia |
| Juez | `gpt-6-luna` (OpenAI), prompt versionado, auditado a mano | otro proveedor que el generador para evitar el sesgo de autoevaluación |
| Prompts | `prompts/*.yaml` versionados; el contexto va entre delimitadores y se aclara que es dato, no instrucción | se cambian sin tocar código; la versión queda en cada registro de métricas |
| Caché | por hash de proveedor, modelo, prompt, parámetros y **ids + contenido de los chunks** | un re-chunking o reindexado no devuelve respuestas viejas; re-correr los evals no repaga |

## 11. Costo

| Qué | Costo | Fuente |
|---|---|---|
| Corrida completa de generación (2 estrategias × 32 preguntas, generación + juez) | **USD 0,0215** (≈ USD 0,0003 por pregunta) | `20261130-031606_generation.json` |
| Ingesta y evals de retrieval con embedder local | USD 0 | — |
| Ingesta con embedder OpenAI (dos estrategias, ~8 KB de corpus) | < USD 0,001 (estimado con el precio de `pricing.yaml`) | — |

Precios por modelo en `src/assist/pricing.yaml`, con URL de la fuente y fecha de consulta. El
runner corta al llegar a `EVAL_MAX_COST_USD` (default USD 1,0) y marca la corrida como parcial.

## 12. Limitaciones y trabajo futuro

**Limitaciones conocidas**

- **Dataset chico y armado sobre el mismo corpus**: 32 preguntas sobre 18 secciones. El 1,000
  de recall de `headers` habla de este corpus, no de uno de 500 documentos.
- **El generador no es determinista entre corridas** aun con temperatura 0. Con las mismas
  preguntas, la groundedness de `headers` dio 0,992 en una corrida (`20261130-031027`) y 0,956
  en otra (`20261130-031606`). Diferencias menores a ~0,04 entre configuraciones no son
  concluyentes con una sola corrida.
- **El juez sigue siendo algo estricto**: penaliza datos que vienen de la pregunta ("la
  certificación cuesta USD 800") o inferencias razonables ("el aeropuerto queda fuera del
  domicilio"). Ver `docs/judge-audit.md`.
- **El rechazo depende solo del LLM**: no hay un umbral de retrieval que corte antes de generar.
- **Sin re-ranking ni query rewriting**: con `fixed`, q12 y q13 quedan fuera del top 5.

**Trabajo futuro**

- Re-ranking con cross-encoder sobre el top 10 híbrido, midiendo el delta de MRR y la latencia.
- Para `fixed`, expandir el contexto con el chunk vecino del recuperado: ataca directo la cita
  incompleta y el caso de q06.
- CI que corra los evals de retrieval (sin keys) y falle si el recall@5 de `headers` baja.
- Varias corridas de generación por configuración, para reportar media y dispersión.

## 13. Uso de IA en el desarrollo

El proyecto se construyó con Claude Code (Claude Opus) como par de programación. La forma de
trabajo:

- **Diseño:** la spec (`docs/superpowers/specs/2026-11-28-nubbix-assist-design.md`) y el plan
  por tareas (`docs/superpowers/plans/2026-11-28-nubbix-assist.md`) se discutieron en conjunto. El
  autor decidió las alternativas (Chroma + BM25 contra la búsqueda nativa, juez de otro
  proveedor, embedder local por defecto) y Claude escribió el código con TDD: primero el test que
  falla, después la implementación, con commits chicos.
- **Golden dataset:** Claude propuso las 32 preguntas y su etiquetado siguiendo la regla de §6.
  El borrador incluía, como señal de alerta para el revisor y no como fuente de etiquetas, lo que
  el sistema recuperaba. El autor revisó las 32 una por una contra el texto de los chunks
  (`evals/dataset-review.md`): aprobó las 32 y refinó la regla de etiquetado para no contar
  copias de un dato duplicado por el overlap, lo que quitó 9 etiquetas de `fixed`. Las preguntas
  donde el esperado no se recuperaba se revisaron una por una para separar etiquetas dudosas de
  fallas reales del retrieval.
- **Juez:** los veredictos de `judge_v1` se auditaron a mano antes de aceptar sus números, y eso
  llevó a `judge_v2` (`docs/judge-audit.md`).
- **Decisiones con números:** la estrategia de chunking y el embedder por defecto se eligieron
  después de ver las tablas de §7, no antes.

## 14. Variables de entorno

Todas están documentadas en `.env.example`. Las principales:

| Variable | Default | Qué controla |
|---|---|---|
| `LLM_PROVIDER` / `JUDGE_PROVIDER` | `anthropic` / `openai` | quién genera y quién juzga (tienen que ser distintos en los evals) |
| `ANTHROPIC_API_KEY` / `OPENAI_API_KEY` | — | credenciales; nunca en el código |
| `ANTHROPIC_MODEL` / `OPENAI_MODEL` | `claude-haiku-5-5` / `gpt-6-luna` | modelos de chat |
| `EMBEDDING_PROVIDER` | `local` | `local` o `openai`; el mismo modelo indexa y consulta |
| `LOCAL_EMBEDDING_MODEL` / `OPENAI_EMBEDDING_MODEL` | `intfloat/multilingual-e5-small` / `text-embedding-3-small` | modelos de embeddings |
| `CHUNK_STRATEGY` | `headers` | estrategia por defecto de la consulta |
| `FIXED_CHUNK_SIZE` / `FIXED_CHUNK_OVERLAP` | `300` / `60` | parámetros de `fixed` |
| `HEADERS_MAX_CHARS` | `1200` | a partir de qué largo `headers` subdivide una sección |
| `TOP_K` / `RRF_K` | `5` / `60` | chunks que pasan al LLM y constante de RRF |
| `ANSWER_PROMPT` / `JUDGE_PROMPT` | `answer_v1` / `judge_v2` | versión de los prompts en `prompts/` |
| `TEMPERATURE` / `MAX_TOKENS` | `0.0` / `800` | parámetros del LLM |
| `PARSE_MAX_RETRIES` / `API_MAX_RETRIES` / `REQUEST_TIMEOUT_S` | `2` / `3` / `30` | reintentos por salida inválida, backoff ante 429/5xx y timeout |
| `CACHE_ENABLED` / `CACHE_TTL_S` | `true` / `0` | caché de respuestas (0 = no vence) |
| `EVAL_MAX_COST_USD` | `1.0` | tope de gasto por corrida del runner |
| `CORPUS_DIR` / `INDEX_DIR` / `METRICS_PATH` / `CACHE_DIR` | `data/corpus` / `data/index` / `data/metrics.jsonl` / `data/cache` | rutas |
