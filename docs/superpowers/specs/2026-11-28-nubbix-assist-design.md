# Diseño — Nubbix Assist, asistente RAG de conocimiento interno (Proyecto Integrador M2)

Fecha: 2026-11-28
Documentos fuente (raíz del repo): `Contexto y Objetivos.md`, `Entregables del proyecto y requisitos de entrega.md`, `Evaluación.md`, `Guía para el desarrollo del proyecto integrador.md`, `Ejemplos ilustrativos de preguntas.md`. Ante cualquier contradicción, mandan esos documentos.

Convención: lo que no está marcado lo decidió el usuario. *Decisión de Claude* marca lo que propuso Claude sin confirmación explícita; el usuario lo revisa en este documento.

## 1. Intención y por qué

Nubbix (SaaS de gestión para pymes LATAM, 350 empleados) tiene sus políticas de HR, IT y Finance dispersas, y People e IT pierden horas respondiendo lo mismo. **Nubbix Assist** es un chatbot que responde preguntas de empleados usando solo la documentación oficial (`data/corpus/`, 3 documentos Markdown) y cita siempre los chunks que usó.

El proyecto se aprueba demostrando con números que el retrieval recupera lo correcto, que las respuestas se sostienen en lo citado, y que la elección de chunking salió de métricas y no de intuición. El razonamiento de ingeniería documentado pesa tanto como el código.

Forma de trabajo: Claude escribe el código; el usuario (perfil AI engineer + arquitecto de soluciones + platform engineer) revisa y decide. Prioridad entre roles (decisión del usuario): **lo de AI engineer va en primer plano**; arquitectura y plataforma tienen que verse, sin sobrecomplicar. La "historia de portfolio" del repo se retoma al final, no condiciona ahora.

## 2. Objetivos, no-objetivos y anti-objetivos

**Objetivos (obligatorio + bonus, en el alcance)**
- Ingesta reproducible por comando, separada de la consulta: corpus → chunking (estrategia por parámetro) → embeddings → índice vectorial (Chroma) + índice léxico (BM25), ambos persistidos.
- Consulta por CLI con búsqueda híbrida (BM25 + vectorial, fusión RRF), generación con LLM usando solo los chunks recuperados, salida JSON `{user_question, system_answer, chunks_related}` con citas rastreables.
- Dos estrategias de chunking comparadas con métricas de retrieval sobre el mismo dataset y el mismo `top_k`, con decisión documentada.
- Golden dataset de 32 preguntas con chunks esperados etiquetados por estrategia.
- Runner de evals por comando: retrieval (precision, recall, hit rate, MRR) y generación (groundedness con LLM-as-judge) por separado, para cada estrategia.
- Bonus: rechazo honesto, medido.
- Comparación de modelos de embeddings (local vs. OpenAI) en retrieval.
- README completo (ver §9).

**Si sobra tiempo, en este orden**
1. GitHub Actions corriendo los evals de retrieval (sin LLM, embeddings locales, sin secretos) como control de regresión.
2. Docker / docker compose adaptado del M1.
3. Métricas de retrieval desglosadas por tipo de pregunta en el README (el runner las calcula igual; lo opcional es la sección).

**No-objetivos (se documentan como trabajo futuro)**
- API FastAPI (la consigna acepta CLI).
- Guardrails del M1 (input guard, moderación, output guard).
- Extra credits: re-ranking con cross-encoder, query rewriting / multi-query, UI.
- Sección "qué cambiaría a escala real" desarrollada (se deja como lista corta en limitaciones si hay tiempo).
- Gemini: sale del proyecto.
- Frameworks RAG (LangChain, LlamaIndex) y vector DBs con servidor (Qdrant, pgvector), y Chroma Cloud.

**Anti-objetivos (fracaso aunque "funcione")**
- Construir cualquier índice durante la consulta (incluido el léxico). La consulta solo lee.
- Credenciales en el código o en el historial de git.
- Comparar estrategias con datasets, `top_k` o fórmulas distintas.
- Golden dataset con preguntas que repiten las palabras del documento, o etiquetado sin revisión del usuario.
- Citas a chunks que no sostienen la respuesta, o a chunks que no fueron recuperados.
- Números del README que no coinciden con lo que reporta el runner.
- Un "framework propio": registros de plugins, capas genéricas, DI elaborada.
- README que obliga a preguntarle algo al autor.

## 3. Restricciones

- **Entrega: 2026-11-30 a las 09:00.** Queda ~1,5 días desde la fecha de este documento: el orden de construcción prioriza el flujo mínimo completo y medido (ver §10).
- **Revisión del golden dataset: el usuario la hace el 28/11 a la noche.** Las preguntas y el etiquetado tienen que estar listos para revisar antes de esa noche, lo que obliga a tener ambas estrategias de chunking con sus parámetros fijados primero.
- **Git: commits chicos y descriptivos directo a `main`**, sin ramas ni PRs.
- **Presupuesto: USD 1 por corrida de evals (tope duro `EVAL_MAX_COST_USD`) y ~USD 10 en total.**
- Proveedores LLM: **Anthropic y OpenAI**, intercambiables por configuración (mismo patrón que el M1). Gemini sale.
- Python 3.12, `requirements.txt`, pytest para tests unitarios. El runner de evals es un script, no pytest.
- Repo público `emanuelmartinzarate/nubbix-assist`, autocontenido. `.gitignore` excluye `.env`, índices persistidos, caché y modelos descargados.
- Estructura exigida por la rúbrica: `ingest/`, `src/`, `evals/`, `data/`, `prompts/`.
- Idioma: español rioplatense/neutro LATAM en prompts, documentación y salida.
- El corpus en `data/corpus/` no se modifica.

## 4. Reutilización del M1 (opción A)

Paquete nuevo de Nubbix Assist en `src/` (*decisión de Claude: nombre del paquete `assist`*). Se copian y adaptan del M1:
- `providers/` (`base.py`, `anthropic_provider.py`, `retry.py`, registro) — interfaz `LLMProvider.complete(system, messages, params) -> LLMResult` sin cambios.
- `config.py`, `metrics.py` (`data/metrics.jsonl`), `pricing.py` + `pricing.yaml`, `cache.py`, carga de prompts YAML.
- Patrón del runner (tope de costo, caché, resultados con timestamp en `evals/results/`).

Se agrega un **adaptador de OpenAI** con sus tests. Se elimina todo lo específico del triage: esquema, servicio, guardrails, API, CLI del triage, scoring, datasets y resultados de evals del M1, y sus tests. *Decisión de Claude:* también se borran `docs/superpowers/specs|plans` del M1 (quedan en el repo del M1) y se actualiza `pyproject.toml` (nombre `nubbix-assist`).

## 5. Ingesta

### 5.1 Estrategias de chunking

Corpus medido: 18 secciones `##` (6 por documento), de 260 a 525 caracteres; ~8.200 caracteres en total.

**`headers` — por estructura de encabezados**
- Un chunk por sección `##`. El texto del chunk lleva adelante el título del documento y el de la sección, para que se entienda solo.
- Resultado esperado: 18 chunks.
- *Decisión de Claude:* si una sección superara un máximo (1.200 caracteres), se subdivide por líneas repitiendo el encabezado. Con el corpus actual no se activa; existe para que la estrategia no dependa del tamaño de este corpus.

**`fixed` — tamaño fijo con overlap**
- Ventana deslizante sobre el texto completo de cada documento, sin mirar la estructura (puede cortar listas, oraciones y cruzar secciones). Los chunks no llevan encabezado agregado: es la estrategia de referencia "ingenua".
- *Decisión de Claude:* valores iniciales 300 caracteres con 60 de overlap (≈35 chunks, cumple el mínimo de 20 de la consigna). Se ajustan **una sola vez**, leyendo los chunks a ojo antes de etiquetar el dataset; después quedan fijos y documentados con su porqué. Cortes en caracteres, ajustados al espacio en blanco más cercano para no partir palabras.
- Metadata `section`: la sección donde empieza el chunk.

La estrategia se elige por parámetro en el comando de ingesta. Mínimo de 20 chunks: lo cumple `fixed` (la consigna pide al menos una de las dos).

### 5.2 Identificadores y metadatos

- `chunk_id` con el formato del ejemplo de la consigna: `<archivo>_<n>`, ej. `finance_processes.md_0`, con `n` correlativo por documento dentro de cada estrategia. Las estrategias viven en colecciones separadas, así que el id es único dentro de cada una.
- Metadatos por chunk: `source` (archivo), `section`, `strategy`, `chunk_index`, `char_start`, `char_end`.

### 5.3 Embeddings

- Interfaz chica `Embedder` con dos implementaciones, seleccionable por `EMBEDDING_PROVIDER` / `--embedder`:
  - **`local` (default):** modelo multilingüe que corra en CPU sin key, de la familia `multilingual-e5` o `paraphrase-multilingual-MiniLM`. Se prefiere un runtime liviano (ONNX) a PyTorch si soporta el modelo elegido.
  - **`openai`:** `text-embedding-3-small` o el vigente equivalente.
- El mismo modelo indexa y consulta; la consulta verifica contra la ficha del índice y falla con un mensaje claro si no coinciden.
- Métrica de distancia en Chroma: coseno.

### 5.4 Índices persistidos

- **Vectorial:** Chroma `PersistentClient`, una colección por combinación estrategia × embedder (ej. `headers__local`, `fixed__openai`).
- **Léxico:** BM25 con `rank_bm25`. La ingesta guarda en JSON (no pickle) los tokens por chunk, ids y parámetros; la consulta lo carga y construye el objeto `BM25Okapi` desde esos tokens sin re-tokenizar el corpus. Un archivo por estrategia (el léxico no depende del embedder).
- Tokenización léxica: minúsculas, sin tildes, stemming en español con `snowballstemmer`. La misma función se aplica a chunks y a consultas.
- **Ficha del índice (manifest JSON)** por colección: hash SHA-256 del corpus, estrategia y parámetros, embedder, modelo y dimensiones, métrica de distancia, cantidad de chunks, fecha. La consulta la lee; los resultados de evals la registran.
- Ubicación: `data/index/` (gitignored).
- La ingesta es idempotente: re-correrla reemplaza la colección y el archivo léxico de esa combinación.

Por qué Chroma + `rank_bm25` y no la búsqueda híbrida nativa de Chroma: se verificó en la documentación oficial que la Search API (BM25, vectores dispersos, RRF) es solo de Chroma Cloud; Chroma local solo tiene filtros de texto sin ranking. Chroma Cloud exigiría cuenta y key a quien clone el repo y al CI. La consigna exige la vector DB para lo vectorial y que la búsqueda híbrida funcione, no que lo léxico viva en la vector DB; el README lo explica.

## 6. Consulta

- **Retrieval:** búsqueda vectorial y BM25 por separado, cada una rankea todos los chunks de la colección (el corpus es chico); fusión **RRF con k = 60** sobre las posiciones; se toman los **top 5** (`TOP_K=5`).
- **Generación:** default **Anthropic (Haiku)**, OpenAI por configuración. Prompt en `prompts/*.yaml`: responder solo con los chunks provistos, citar cada afirmación con `[chunk_id]` en línea (como el ejemplo de la consigna), y devolver la frase de rechazo fija si la respuesta no está en los chunks. Temperatura 0.
- **`chunks_related`:** *decisión de Claude:* contiene los chunks **citados** en la respuesta (los "usados para responder"), no los 5 recuperados. Las citas se extraen de `[chunk_id]` en `system_answer`; una cita a un id que no está entre los recuperados es un error de salida y dispara el reintento de parsing del M1. Los 5 recuperados con sus rankings quedan en `--verbose` (stderr) y en `metrics.jsonl`.
- **Cada chunk de `chunks_related`:** `chunk_id`, `source`, `section`, `content`, `score` (score RRF, documentado en el README porque no está en escala 0–1).
- **Rechazo honesto:** *decisión de Claude:* frase fija `"No encontré esta información en la documentación oficial de Nubbix."` con `chunks_related: []`. La frase vive en el YAML del prompt y el runner la lee de ahí.
- **CLI:** imprime solo el JSON del contrato por stdout; diagnóstico y errores a stderr y a métricas. Flags: `--strategy`, `--embedder`, `--provider`, `--verbose`.
- Métricas por request (reutiliza el M1): tokens, latencia, costo, más tiempos de retrieval y embedding.

## 7. Golden dataset

- `evals/dataset.jsonl`, **32 preguntas**, repartidas entre HR, IT y Finance:

| Tipo (`type`) | Cantidad |
|---|---|
| `direct` | 8 |
| `synonym` | 7 (varias de todo el dataset nombran términos exactos: ExpenseHub, #it-ops, montos) |
| `cross_doc` | 6 |
| `distractor` | 5 |
| `out_of_scope` | 6 (3 claramente ajenas, 3 "casi dentro": el tema existe, el dato no) |

- Campos por pregunta (*decisión de Claude* sobre los nombres): `id`, `question`, `type`, `sources` (documentos involucrados), `expected_answer` (referencia para revisión humana; no se puntúa automáticamente), `expected_chunks: {"headers": [...], "fixed": [...]}`, `out_of_scope` (bool).
- **Regla de etiquetado:** un chunk es esperado si contiene al menos un dato necesario para la respuesta. Si en `fixed` la respuesta quedó partida en dos chunks, los dos son esperados. Las fuera de alcance no tienen chunks esperados.
- Los chunks esperados dependen solo de la estrategia, no del embedder: un etiquetado por estrategia sirve para los dos modelos.
- **Proceso:** Claude propone preguntas, respuesta esperada y etiquetado; **el usuario revisa cada pregunta contra el corpus** y aprueba, corrige o descarta. El etiquetado se hace después de fijar los parámetros de `fixed`. Se documenta en la sección de uso de IA del README.

## 8. Evals (`evals/runner.py`)

**Retrieval (sin LLM)**
- Métricas: precision@k, recall@k, hit rate@k, MRR. **k oficial = 5**; además curva en k = 1, 3, 5.
- Se excluyen las preguntas `out_of_scope` (no tienen chunks esperados).
- Matriz: estrategias (`headers`, `fixed`) × embedders (`local`, `openai`). Primero se decide el chunking con el embedder `local`; la tabla 2×2 muestra además el efecto del embedder y si interactúa con la estrategia.
- Modos de búsqueda: `vector`, `bm25`, `hybrid`, para mostrar qué aporta cada uno (la guía pide casos concretos donde uno rescata lo que el otro pierde; el runner lista esas preguntas).
- Métricas también desglosadas por `type`.

**Generación (con LLM)**
- Se corre sobre las **dos estrategias** con el embedder default y el modo `hybrid` (la consigna pide generación por estrategia).
- **Groundedness**, juez de **otro proveedor** que el generador (default: juzga OpenAI, modelo chico). Prompt del juez en YAML. *Decisión de Claude* sobre el método: el juez descompone la respuesta en afirmaciones y marca cada una como sostenida o no por los chunks citados. Por respuesta: `groundedness = sostenidas / total` y `grounded = (sostenidas == total)`. Se reportan el promedio y el % de respuestas totalmente sostenidas.
- **Validez de citas** (determinística, sin LLM): % de respuestas con al menos una cita, % de citas a chunks recuperados (debería ser 100% por el reintento).
- Las respuestas de rechazo no entran en groundedness.

**Rechazo honesto (bonus)**
- En `out_of_scope`: % de rechazos correctos (respuesta == frase fija y sin chunks).
- En preguntas dentro del alcance: % de rechazos indebidos.

**Costo**
- Tope `EVAL_MAX_COST_USD=1.0` por invocación; caché del M1 para no repagar lo que no cambió. Estimación: ~USD 0,30–0,50 por corrida completa de generación.
- Los resultados se guardan con timestamp en `evals/results/` junto con la ficha del índice evaluado. Los números del README salen de esos archivos.

## 9. README

Setup y uso (comandos de ingesta, consulta y evals, con un ejemplo de respuesta JSON real), descripción del corpus, arquitectura (diagrama con ingesta y consulta separadas), las dos estrategias con sus parámetros y porqués, tabla comparativa de chunking y decisión con trade-offs, comparación de embeddings, modos de búsqueda, resultados de generación y rechazo honesto con un ejemplo, decisiones técnicas (embeddings y dimensiones, Chroma + BM25 y por qué no la híbrida nativa, RRF y k, juez de otro proveedor, `top_k`), costo, limitaciones conocidas, trabajo futuro, uso de IA en el desarrollo (incluido cómo se armó el dataset), variables de entorno.

## 10. Orden de construcción

1. Limpieza del M1 y esqueleto (`ingest/`, `src/assist/`, `evals/`, `prompts/`), proveedores Anthropic + OpenAI.
2. Ingesta `headers` con embedder local, Chroma y BM25 persistidos, ficha.
3. Consulta mínima: vectorial → generación con citas → JSON. Después BM25 + RRF.
4. Estrategia `fixed`; leer los chunks a ojo y fijar sus parámetros.
5. Golden dataset: propuesta de Claude → revisión del usuario.
6. Runner: retrieval (matriz y curva) → generación y groundedness → rechazo.
7. Embedder OpenAI y su columna en la matriz.
8. Corridas finales, README con números reales, prueba desde un clon limpio.
9. Si sobra tiempo: CI → Docker → desglose por tipo en el README.

## 11. Decisiones menores de Claude (revisión del builder)

- **Quién decide el rechazo:** solo el LLM, siguiendo el prompt. No hay umbral de score de retrieval (RRF no es comparable entre consultas); se documenta como posible mejora.
- **Respuesta sin citas** (y que no es rechazo): cuenta como no sostenida (`grounded = false`, `groundedness = 0`) y suma en la métrica de validez de citas.
- **Estrategia y embedder por defecto de la CLI:** `headers` + `local` hasta que los evals decidan; después el default pasa a la ganadora y el README lo dice.
- **Docker del M1:** se borra en la limpieza (referencia al paquete `triage` y quedaría roto); vuelve solo si se llega al punto 9.2.
- **Caché de LLM:** la clave incluye prompt, modelo, parámetros y los ids y contenido de los chunks del contexto, para que un cambio de índice no devuelva respuestas viejas.

## 12. Lo que queda al builder

- Modelo local concreto y runtime (verificando soporte, tamaño y calidad), e ID vigente del modelo de embeddings de OpenAI.
- IDs y precios vigentes de los modelos LLM de Anthropic y OpenAI, verificados en la documentación oficial y cargados en `pricing.yaml` con fuente y fecha.
- Nombres de módulos y archivos dentro de `src/assist/`, `ingest/` y `evals/`, respetando la estructura exigida.
- Texto de los prompts de generación y juez.
- Reintentos, timeouts y manejo de errores, siguiendo los patrones del M1.
