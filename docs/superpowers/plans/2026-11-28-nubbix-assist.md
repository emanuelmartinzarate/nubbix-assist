# Nubbix Assist Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Chatbot RAG por CLI que responde preguntas sobre el corpus de Nubbix con búsqueda híbrida (Chroma + BM25, RRF), cita los chunks usados y se evalúa por etapas (retrieval y groundedness) para dos estrategias de chunking.

**Architecture:** Dos procesos separados. `ingest/` lee `data/corpus/`, chunkea (`headers` | `fixed`), embebe (`local` | `openai`) y persiste en `data/index/` una colección Chroma por estrategia × embedder, un índice BM25 en JSON por estrategia y una ficha (manifest) por colección. `src/assist/` solo lee esos índices: recupera por vector y BM25, fusiona con RRF, genera con un LLM (Anthropic u OpenAI) y devuelve el contrato JSON. `evals/runner.py` mide retrieval sin LLM y generación con un juez de otro proveedor.

**Tech Stack:** Python 3.12, chromadb, rank-bm25, snowballstemmer, anthropic, openai, runtime local de embeddings (se fija en la Task 4), pydantic v2, pyyaml, python-dotenv, pytest.

**Spec:** `docs/superpowers/specs/2026-11-28-nubbix-assist-design.md`

## Global Constraints

- Entrega 2026-11-30 09:00. El usuario revisa el golden dataset el 28/11 a la noche: las Tasks 1–9 tienen prioridad para llegar a esa revisión.
- Commits chicos y descriptivos directo a `main`, con la línea `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- Estructura exigida: `ingest/`, `src/`, `evals/`, `data/`, `prompts/`. El corpus en `data/corpus/` no se modifica.
- Proveedores LLM: `anthropic` (default de generación) y `openai` (default del juez). Gemini se elimina.
- Embedders: `local` (default) y `openai`. El mismo modelo indexa y consulta.
- Chunking: `headers` (1 chunk por `##`, título de documento y sección adelante, subdivide solo > 1200 caracteres) y `fixed` (ventana de 300 caracteres, overlap 60, por documento, cortes al espacio más cercano, sin encabezado agregado).
- `chunk_id` = `<archivo>_<n>`, `n` correlativo por documento dentro de cada estrategia (ej. `finance_processes.md_0`).
- Retrieval: vectorial y BM25 rankean todos los chunks de la colección; RRF con `k = 60`; `TOP_K = 5`. Distancia coseno en Chroma.
- BM25 persistido en JSON (no pickle); tokenización: minúsculas, sin tildes, stemming español con `snowballstemmer`, igual para chunks y consultas.
- La consulta nunca construye ni modifica índices. Si falta el índice o el embedder no coincide con la ficha: error claro, código de salida 2.
- Contrato de salida: `{user_question, system_answer, chunks_related}`; cada chunk con `chunk_id`, `source`, `section`, `content`, `score` (RRF). `chunks_related` = chunks citados con `[chunk_id]` en la respuesta.
- Rechazo: `"No encontré esta información en la documentación oficial de Nubbix."` con `chunks_related: []`; el texto vive en el YAML del prompt.
- Temperatura 0. Tope de evals `EVAL_MAX_COST_USD=1.0`. Presupuesto total ~USD 10.
- Prompts de generación y juez en `prompts/*.yaml`. Idioma: español rioplatense/neutro.
- Sin LangChain, LlamaIndex, Qdrant, pgvector ni Chroma Cloud. Sin framework propio.
- Nada de credenciales en el código. `.gitignore`: `.env`, `.venv/`, `data/index/`, `data/cache/`, cachés de modelos.

## Review Focus

1. **Términos exactos con símbolos** (`#it-ops`, `$45,000 ARS`, `USD 2000`): la búsqueda léxica tiene que encontrarlos aunque el usuario escriba `it-ops`, `45000` o `45.000`. Test en Task 3.
2. **Índice ausente o construido con otro embedder:** la CLI y el runner fallan con un mensaje que dice qué comando de ingesta correr, sin stack trace, y con código 2. Tests en Tasks 5 y 7.
3. **El LLM cita un id inexistente, lo repite o lo escribe con espacios** (`[ hr_policies.md_0 ]`): ids desconocidos disparan reintento; duplicados se deduplican en `chunks_related` conservando el orden de aparición. Test en Task 7.
4. **Pregunta vacía o solo espacios:** error de uso con código 2, sin llamar al LLM ni al embedder. Test en Task 7.
5. **Rechazo con variaciones menores** (sin punto final, mayúsculas, espacios, o rechazo + citas): se reconoce como rechazo y `chunks_related` queda vacío. Test en Task 7.

---

### Task 1: Limpieza del M1 y esqueleto del paquete `assist`

**Files:**
- Move (git mv): `src/triage/{config.py,metrics.py,pricing.py,pricing.yaml,cache.py,prompts.py}` → `src/assist/`; `src/triage/providers/{__init__.py,base.py,retry.py,anthropic_provider.py}` → `src/assist/providers/`
- Delete: `src/triage/` (resto), `src/main.py`, `prompts/*.yaml`, `evals/*` (todo), `tests/*` salvo `conftest.py`, `test_anthropic_provider.py`, `test_retry.py`, `test_metrics.py`, `test_pricing.py`, `test_config.py`, `test_cache.py`, `test_providers_registry.py`; `Dockerfile`, `docker-compose.yml`, `.dockerignore`, `docs/superpowers/specs/2026-10-22-*`, `docs/superpowers/plans/2026-10-22-*`, `data/metrics.jsonl`
- Modify: `pyproject.toml`, `requirements.txt`, `.gitignore`, `.env.example`, imports `triage.` → `assist.` en lo movido y en los tests conservados
- Create: `src/assist/__init__.py`, `ingest/__init__.py`, `evals/__init__.py`, `prompts/.gitkeep`

**Interfaces:**
- Produces: `assist.config.Settings` y `load_settings(env_file=".env") -> Settings` con estos campos y defaults (env var en mayúsculas con el mismo nombre):
  `llm_provider="anthropic"`, `judge_provider="openai"`, `anthropic_api_key=None`, `anthropic_model="claude-haiku-5-5"`, `openai_api_key=None`, `openai_model` (se fija en Task 2), `embedding_provider="local"`, `local_embedding_model` (se fija en Task 4), `openai_embedding_model` (Task 4), `chunk_strategy="headers"`, `fixed_chunk_size=300`, `fixed_chunk_overlap=60`, `headers_max_chars=1200`, `top_k=5`, `rrf_k=60`, `corpus_dir=Path("data/corpus")`, `index_dir=Path("data/index")`, `answer_prompt="answer_v1"`, `judge_prompt="judge_v1"`, `temperature=0.0`, `max_tokens=800`, `parse_max_retries=2`, `api_max_retries=3`, `request_timeout_s=30.0`, `metrics_path=Path("data/metrics.jsonl")`, `cache_dir=Path("data/cache")`, `cache_enabled=True`, `cache_ttl_s=0`, `eval_max_cost_usd=1.0`, `eval_concurrency=1`.
- Produces: `assist.cache.cache_key(*parts) -> str` (MD5 del JSON de `parts`) y `ResponseCache(cache_dir, enabled, ttl_s).get(key) -> dict | None` / `.set(key, value: dict)` — genérico, sin `TriageResponse`.
- Produces: `assist.prompts.PromptTemplate(id, version, description, system, user_template, refusal_text: str | None = None)`, `load_prompt(version) -> PromptTemplate`, `render(template: str, **values) -> str` (reemplaza `{name}` con `str.replace`, no `format`).

- [ ] **Step 1:** Hacer los `git mv` y `git rm` listados. Quitar de `Settings` todo lo de Gemini, guardrails, moderación y `max_query_chars`; agregar los campos nuevos. Adaptar `cache.py` y `prompts.py` a las interfaces de arriba (sacar ejemplos few-shot, canary, `NON_TRIAGE_VERSIONS`).
- [ ] **Step 2:** `pyproject.toml`: `name = "nubbix-assist"`, package-data `assist = ["pricing.yaml"]`. `requirements.txt`: quitar `google-genai`, `fastapi`, `uvicorn`, `httpx`; agregar `openai`, `chromadb`, `rank-bm25`, `snowballstemmer` (el runtime de embeddings se agrega en Task 4). `.gitignore`: sumar `data/index/` y la carpeta de caché de modelos que use el runtime. `.env.example` con todas las variables de `Settings`, documentadas, sin valores secretos.
- [ ] **Step 3:** Ajustar `tests/test_config.py` y `tests/test_cache.py` a los nuevos campos y a la caché genérica (`set` de un dict y `get` devuelve el mismo dict; `ttl_s` vencido devuelve `None`). Agregar `tests/test_prompts.py::test_render_replaces_placeholders_without_format` (`render("a {x} {y} {z}", x="1", y="{z}")` → `"a 1 {z} {z}"`).
- [ ] **Step 4:** `pip install -r requirements.txt && pytest -q` → todo verde. `grep -rn "triage\|gemini" src tests` → sin resultados.
- [ ] **Step 5:** Commit `chore: limpia el triage del M1 y arma el paquete assist`.

### Task 2: Adaptador de OpenAI y registro de proveedores

**Files:**
- Create: `src/assist/providers/openai_provider.py`, `tests/test_openai_provider.py`
- Modify: `src/assist/providers/__init__.py`, `src/assist/pricing.yaml`, `tests/test_providers_registry.py`

**Interfaces:**
- Consumes: `LLMProvider`, `LLMParams`, `LLMResult`, errores de `assist.providers.base`.
- Produces: `OpenAIProvider(api_key: str, client: Any | None = None)` con `name = "openai"` y `complete(system, messages, params) -> LLMResult`. `PROVIDERS = ("anthropic", "openai")`, `model_for(name, settings) -> str`, `get_provider(name, settings) -> LLMProvider`.

- [ ] **Step 1:** Verificar en la documentación oficial de OpenAI el ID vigente del modelo chico de chat y su precio, y en la de Anthropic que `claude-haiku-5-5` y su precio siguen vigentes. Cargar ambos en `pricing.yaml` con `source_url` y `retrieved: "2026-11-28"`; fijar el default de `openai_model`. Quitar los modelos Gemini.
- [ ] **Step 2:** Tests con un cliente falso (como `test_anthropic_provider.py`): `test_complete_maps_text_and_usage`, `test_json_schema_sent_as_response_format` (con `params.json_schema` se envía salida estructurada JSON Schema), `test_rate_limit_is_transient`, `test_5xx_is_transient`, `test_timeout_is_transient`, `test_auth_error_is_fatal`, `test_refusal_raises_refusal_error`. En el registro: `test_get_provider_openai_requires_key` (sin `OPENAI_API_KEY` → `ConfigError` que nombra la variable) y `test_unknown_provider_lists_options`.
- [ ] **Step 3:** Correr → FAIL. Implementar con el SDK oficial `openai` (`max_retries=0`, el backoff lo hace `call_with_backoff`), mapeando errores igual que el adaptador de Anthropic.
- [ ] **Step 4:** `pytest tests/test_openai_provider.py tests/test_providers_registry.py -q` → PASS.
- [ ] **Step 5:** Commit `feat(providers): adaptador de OpenAI intercambiable con Anthropic`.

### Task 3: Corpus, chunking y modelos de datos

**Files:**
- Create: `src/assist/models.py`, `src/assist/corpus.py`, `ingest/chunking.py`, `tests/test_corpus.py`, `tests/test_chunking.py`

**Interfaces:**
- Produces (`assist.models`): `@dataclass(frozen=True) Chunk(chunk_id: str, source: str, section: str, strategy: str, chunk_index: int, char_start: int, char_end: int, text: str)`.
- Produces (`assist.corpus`): `@dataclass(frozen=True) Document(source: str, title: str, text: str)`; `load_corpus(corpus_dir: Path) -> list[Document]` (archivos `*.md` ordenados por nombre; `title` = texto del `# ` inicial); `corpus_hash(docs) -> str` (SHA-256 de nombre + contenido, en orden).
- Produces (`ingest.chunking`): `STRATEGIES = ("headers", "fixed")`; `chunk_headers(doc, max_chars=1200) -> list[Chunk]`; `chunk_fixed(doc, size=300, overlap=60) -> list[Chunk]`; `chunk_corpus(docs, strategy: str, settings: Settings) -> list[Chunk]` (estrategia desconocida → `ValueError` que lista las opciones).

- [ ] **Step 1:** Tests sobre el corpus real (`data/corpus/`):
  - `test_load_corpus_reads_three_documents`: fuentes `finance_processes.md`, `hr_policies.md`, `it_manual.md`; títulos sin `# `.
  - `test_corpus_hash_changes_with_content`.
  - `test_headers_one_chunk_per_section`: 18 chunks; ids `hr_policies.md_0..5` etc.; `chunks[0].text` de HR empieza con `"# Políticas de Recursos Humanos - Nubbix\n## Licencias y Vacaciones\n"`; cada `section` es el título `##` sin numerales.
  - `test_headers_splits_only_above_max`: un `Document` sintético con una sección de 2.500 caracteres en líneas → varios chunks, todos empiezan con los encabezados y ninguno pasa de `max_chars` salvo una línea suelta más larga.
  - `test_fixed_window_and_overlap`: todos los chunks ≤ 300 caracteres; el texto de chunks consecutivos se solapa; ningún chunk empieza ni termina a mitad de palabra; concatenando sin el overlap se reconstruye el documento.
  - `test_fixed_reaches_minimum_of_20`: `len(chunk_corpus(docs, "fixed", settings)) >= 20`.
  - `test_fixed_section_is_where_chunk_starts`.
  - `test_chunk_ids_unique_and_numbered_per_document` para ambas estrategias.
- [ ] **Step 2:** Correr → FAIL.
- [ ] **Step 3:** Implementar. `char_start`/`char_end` se refieren al texto del documento original (en `headers`, del cuerpo de la sección).
- [ ] **Step 4:** `pytest tests/test_corpus.py tests/test_chunking.py -q` → PASS.
- [ ] **Step 5:** Commit `feat(ingest): chunking por encabezados y por tamaño fijo`.

### Task 3b: Índice léxico BM25 persistido

**Files:**
- Create: `src/assist/lexical.py`, `tests/test_lexical.py`

**Interfaces:**
- Produces: `tokenize(text: str) -> list[str]`; `class LexicalIndex` con `LexicalIndex.build(chunks: list[Chunk]) -> LexicalIndex`, `.save(path: Path) -> None` (JSON con `chunk_ids`, `tokens`, `params: {"k1", "b", "tokenizer": "lower+unaccent+snowball_es"}`), `LexicalIndex.load(path: Path) -> LexicalIndex` (arma `BM25Okapi` desde los tokens guardados, sin leer el corpus), `.search(query: str) -> list[tuple[str, float]]` (todos los chunks, de mayor a menor score).

- [ ] **Step 1:** Tests:
  - `test_tokenize_normalizes_case_accents_and_stems`: `tokenize("Vacaciones")` == `tokenize("vacaciónes")`; `tokenize("reintegros")` == `tokenize("reintegro")`.
  - `test_tokenize_keeps_exact_terms` (Review Focus 1): `tokenize("#it-ops")` contiene los mismos tokens que `tokenize("it-ops")`; `tokenize("$45,000 ARS")`, `tokenize("45000")` y `tokenize("45.000")` comparten el token del número (normalizar separadores de miles en números).
  - `test_search_exact_term_ranks_right_chunk_first`: con los chunks `headers` reales, `search("canal #it-ops")[0][0]` es el chunk de "Equipos de Trabajo y Hardware" de `it_manual.md`; `search("ExpenseHub")` tiene arriba un chunk de `finance_processes.md`.
  - `test_save_load_roundtrip_same_ranking` (en `tmp_path`).
  - `test_search_ranks_all_chunks`.
- [ ] **Step 2:** Correr → FAIL. **Step 3:** Implementar con `rank_bm25.BM25Okapi` y `snowballstemmer.stemmer("spanish")`. **Step 4:** PASS.
- [ ] **Step 5:** Commit `feat(retrieval): índice BM25 persistido con tokenización en español`.

### Task 4: Embedders local y OpenAI

**Files:**
- Create: `src/assist/embeddings.py`, `tests/test_embeddings.py`
- Modify: `requirements.txt`, `src/assist/config.py` (defaults de modelos), `src/assist/pricing.yaml` (precio del embedding de OpenAI)

**Interfaces:**
- Produces: `class Embedder(Protocol)`: `name: str` (`"local"` | `"openai"`), `model: str`, `dims: int`, `embed_documents(texts: list[str]) -> list[list[float]]`, `embed_query(text: str) -> list[float]`, `last_usage_tokens: int` (0 en local). `EMBEDDERS = ("local", "openai")`; `get_embedder(name: str, settings: Settings) -> Embedder` (`openai` sin key → `ConfigError`).

- [ ] **Step 1:** Elegir el modelo local verificando en la documentación oficial: multilingüe, CPU, sin key, descarga ≤ ~500 MB. Primera opción `intfloat/multilingual-e5-small` (384 dims, requiere prefijos `"query: "` y `"passage: "`), con un runtime ONNX liviano (por ejemplo `fastembed`) si lo soporta; si no, `sentence-transformers` en CPU. Verificar también el ID vigente de embeddings de OpenAI (`text-embedding-3-small` o su reemplazo) y su precio. Fijar defaults en `Settings` y `pricing.yaml`; agregar el runtime a `requirements.txt`. Anotar la elección y el porqué en el mensaje de commit (va al README en la Task 12).
- [ ] **Step 2:** Tests: `test_local_embedder_dims_and_determinism` (dos llamadas con el mismo texto dan el mismo vector; largo == `dims`; marcado `@pytest.mark.slow` porque descarga el modelo), `test_local_similarity_sanity` (coseno entre "estipendio de conectividad home office" y "plata por mes para internet en casa" mayor que contra "backups cada 6 horas"; `slow`), `test_local_applies_e5_prefixes` (con el modelo falseado, verifica los prefijos — solo si el modelo es e5), `test_openai_embedder_uses_client_and_counts_tokens` (cliente falso), `test_get_embedder_openai_requires_key`.
- [ ] **Step 3:** Correr → FAIL. **Step 4:** Implementar; vectores normalizados L2. **Step 5:** `pytest tests/test_embeddings.py -q` → PASS (incluidos los `slow`, una vez).
- [ ] **Step 6:** Commit `feat(embeddings): embedder local por defecto y OpenAI configurable`.

### Task 5: Comando de ingesta, Chroma y ficha del índice

**Files:**
- Create: `src/assist/index_store.py`, `ingest/ingest.py`, `tests/test_index_store.py`, `tests/test_ingest.py`

**Interfaces:**
- Consumes: `load_corpus`, `corpus_hash`, `chunk_corpus`, `LexicalIndex`, `get_embedder`.
- Produces (`assist.index_store`): `collection_name(strategy, embedder_name) -> str` (`f"{strategy}__{embedder_name}"`); `@dataclass Manifest(collection, strategy, strategy_params: dict, embedder, embedding_model, dims, distance="cosine", corpus_sha256, chunk_count, created_at)`; `write_index(chunks, embedder, strategy, strategy_params, corpus_sha256, index_dir) -> Manifest`; `open_index(strategy, embedder_name, index_dir, embedder_model: str) -> Index`; `Index` con `.manifest`, `.chunks: dict[str, Chunk]`, `.lexical: LexicalIndex`, `.vector_search(query_vec, n) -> list[tuple[str, float]]` (similitud = 1 − distancia coseno). Errores: `IndexNotFoundError`, `IndexMismatchError` (mensajes con el comando de ingesta a correr).
- Layout: `data/index/chroma/` (PersistentClient), `data/index/bm25/<strategy>.json`, `data/index/manifests/<collection>.json`.
- CLI: `python -m ingest.ingest --strategy {headers,fixed} [--embedder {local,openai}] [--index-dir PATH]` imprime cantidad de chunks, colección y ruta de la ficha; código 2 ante error de configuración.

- [ ] **Step 1:** Tests con un embedder falso determinístico (vector por hash de palabras, en `conftest.py`) y `tmp_path`:
  - `test_write_and_open_roundtrip`: misma cantidad de chunks, metadatos (`source`, `section`, `strategy`, `chunk_index`, `char_start`, `char_end`) intactos, `vector_search` devuelve ids de la colección.
  - `test_reingest_replaces_collection` (idempotente: re-correr no duplica).
  - `test_open_missing_index_raises_not_found_with_command` (Review Focus 2).
  - `test_open_with_other_model_raises_mismatch` (Review Focus 2).
  - `test_manifest_records_params_and_hash`.
  - `test_ingest_cli_builds_index` (invoca `main(["--strategy", "headers", "--index-dir", tmp])` con el embedder falso inyectado vía monkeypatch de `get_embedder`) → código 0 y archivos creados.
- [ ] **Step 2:** FAIL. **Step 3:** Implementar; Chroma con `metadata={"hnsw:space": "cosine"}` y embeddings pasados explícitamente (sin función de embedding de Chroma). **Step 4:** PASS.
- [ ] **Step 5:** Correr de verdad `python -m ingest.ingest --strategy headers` → 18 chunks. Commit `feat(ingest): comando de ingesta con Chroma, BM25 y ficha del índice`.

### Task 6: Retrieval híbrido con RRF

**Files:**
- Create: `src/assist/retrieval.py`, `tests/test_retrieval.py`
- Modify: `src/assist/models.py`

**Interfaces:**
- Produces (`assist.models`): `@dataclass(frozen=True) RetrievedChunk(chunk: Chunk, score: float, vector_rank: int | None, lexical_rank: int | None)` (rangos 1-based).
- Produces: `MODES = ("vector", "bm25", "hybrid")`; `rrf_fuse(rankings: list[list[str]], k: int = 60) -> list[tuple[str, float]]`; `retrieve(query: str, index: Index, embedder: Embedder, mode: str = "hybrid", top_k: int = 5, rrf_k: int = 60) -> list[RetrievedChunk]`. En `vector` y `bm25`, `score` es el score de ese ranking; en `hybrid`, el RRF.

- [ ] **Step 1:** Tests: `test_rrf_sums_reciprocal_ranks` (`rrf_fuse([["a","b"],["b","c"]], k=60)`: `b` = 1/62 + 1/61, primero; `a` = 1/61; `c` = 1/62), `test_rrf_ties_are_stable` (empate → orden de primera aparición), `test_retrieve_hybrid_returns_top_k_with_both_ranks`, `test_retrieve_vector_mode_has_no_lexical_rank`, `test_hybrid_rescues_exact_term` (con el índice falso de la Task 5: una consulta con un término exacto que el embedder falso no captura igual aparece en el top 5 híbrido gracias a BM25).
- [ ] **Step 2:** FAIL. **Step 3:** Implementar. **Step 4:** PASS.
- [ ] **Step 5:** Commit `feat(retrieval): búsqueda híbrida vectorial + BM25 con RRF (k=60)`.

### Task 7: Generación con citas, rechazo y CLI

**Files:**
- Create: `prompts/answer_v1.yaml`, `src/assist/generation.py`, `src/assist/cli.py`, `src/main.py`, `tests/test_generation.py`, `tests/test_cli.py`
- Modify: `src/assist/models.py`

**Interfaces:**
- Produces (`assist.models`, pydantic, `extra="forbid"`): `RelatedChunk(chunk_id, source, section, content, score: float)`; `AssistResponse(user_question: str, system_answer: str, chunks_related: list[RelatedChunk])`.
- Produces (`assist.generation`): `REFUSAL_PROMPT_FIELD = "refusal_text"`; `extract_citations(answer: str) -> list[str]` (regex sobre `[ ... ]` con espacios opcionales, ids `*.md_<n>`, sin duplicados, en orden de aparición); `is_refusal(answer: str, refusal_text: str) -> bool` (compara normalizando mayúsculas, espacios y puntuación final; también es rechazo si la respuesta empieza con la frase aunque traiga citas); `@dataclass AssistResult(response: AssistResponse, retrieved: list[RetrievedChunk], refused: bool, usage: dict)`; `answer_question(question: str, settings: Settings, *, strategy: str | None = None, embedder_name: str | None = None, provider_name: str | None = None, mode: str = "hybrid", use_cache: bool | None = None) -> AssistResult`. Errores: `EmptyQuestionError`, `GenerationError`.
- `prompts/answer_v1.yaml`: campos `id`, `version: answer_v1`, `description`, `system`, `user_template` con `{question}` y `{context}`, `refusal_text: "No encontré esta información en la documentación oficial de Nubbix."`. El contexto lista cada chunk como `[<chunk_id>] (<source> › <section>)\n<text>`. El LLM devuelve JSON `{"answer": "..."}` (JSON Schema vía `params.json_schema`).
- CLI: `python src/main.py "pregunta" [--strategy] [--embedder] [--provider] [--mode] [--no-cache] [--verbose]`. stdout: solo el JSON de `AssistResponse` (indentado, UTF-8). `--verbose`: los 5 recuperados con `score`, `vector_rank`, `lexical_rank`, tokens, costo y latencia a stderr. Códigos: 0 ok, 1 fallo de generación, 2 uso/configuración/índice.

- [ ] **Step 1:** Tests con `FakeProvider` (de `conftest.py`) e índice falso:
  - `test_extract_citations_dedups_and_tolerates_spaces` (Review Focus 3): `"A [hr_policies.md_0]. B [ hr_policies.md_0 ] y [it_manual.md_3]"` → `["hr_policies.md_0", "it_manual.md_3"]`.
  - `test_chunks_related_are_cited_chunks_in_order`.
  - `test_unknown_citation_triggers_retry_then_succeeds` (1ª respuesta cita `foo.md_9`, 2ª válida → 2 llamadas; el reintento incluye el error en el mensaje).
  - `test_unknown_citation_exhausts_retries_raises_generation_error`.
  - `test_refusal_variants_yield_empty_chunks` (Review Focus 5): `"no encontré esta información en la documentación oficial de nubbix"`, con espacios extra, y la frase + `[hr_policies.md_0]` → `refused=True`, `chunks_related == []`.
  - `test_answer_without_citations_is_returned_not_retried`.
  - `test_empty_question_raises_before_any_call` (Review Focus 4): `"   "` → `EmptyQuestionError`, `FakeProvider.calls == []`, el embedder no se llamó.
  - `test_cache_key_includes_context`: misma pregunta con otro contenido de chunks → miss.
  - `test_metrics_record_written` (tokens, costo, latencias de retrieval y LLM, ids recuperados, estrategia, embedder, modo).
  - CLI: `test_cli_prints_only_contract_json` (stdout parsea a `AssistResponse`; nada más en stdout), `test_cli_missing_index_exit_2_with_message` (Review Focus 2), `test_cli_empty_question_exit_2`.
- [ ] **Step 2:** FAIL. **Step 3:** Implementar reutilizando `call_with_backoff`, `ResponseCache`, `append_metrics`, `estimate_cost`. **Step 4:** PASS.
- [ ] **Step 5:** Prueba real: `python -m ingest.ingest --strategy headers` y `python src/main.py "¿Con cuánta anticipación tengo que pedir las vacaciones?"` → JSON con cita a `hr_policies.md_0`; `python src/main.py "¿Nubbix tiene estacionamiento para empleados?"` → rechazo. Guardar ambas salidas para el README.
- [ ] **Step 6:** Commit `feat(assist): respuesta con citas, rechazo honesto y CLI`.

### Task 8: Fijar los parámetros de `fixed` leyendo los chunks (checkpoint)

**Files:**
- Create: `ingest/inspect_chunks.py` (imprime los chunks de una estrategia con id, sección y largo)
- Modify (solo si hace falta): defaults `fixed_chunk_size` / `fixed_chunk_overlap` en `config.py` y `.env.example`

- [ ] **Step 1:** `python -m ingest.inspect_chunks --strategy fixed` y `--strategy headers`. Leer todos los chunks buscando: listas cortadas, chunks sin sentido solos, cortes a mitad de una cifra o de un nombre (ExpenseHub, #it-ops).
- [ ] **Step 2:** Si 300/60 rompe cifras o deja chunks inútiles, ajustar **una sola vez** y mantener ≥ 20 chunks. Mostrarle al usuario 3–4 ejemplos y la decisión antes de seguir. Registrar parámetros y porqué en `docs/chunking-notes.md` (va al README en la Task 12).
- [ ] **Step 3:** `pytest -q` → PASS. `python -m ingest.ingest --strategy fixed` → ≥ 20 chunks.
- [ ] **Step 4:** Commit `docs(chunking): parámetros de fixed fijados tras inspección`.

### Task 9: Golden dataset (propuesta de Claude, revisión del usuario)

**Files:**
- Create: `evals/dataset.jsonl`, `tests/test_dataset.py`

**Interfaces:**
- Produces: una fila JSON por pregunta: `{"id": "q01", "question": str, "type": "direct"|"synonym"|"cross_doc"|"distractor"|"out_of_scope", "sources": [str], "expected_answer": str, "expected_chunks": {"headers": [str], "fixed": [str]}, "out_of_scope": bool}`.

- [ ] **Step 1:** Test `tests/test_dataset.py`: 32 filas; ids únicos; conteo por tipo 8/7/6/5/6; `out_of_scope` ⇔ `type == "out_of_scope"` ⇔ `expected_chunks` vacíos; dentro del alcance, al menos un chunk esperado en cada estrategia; cada id esperado existe en `chunk_corpus(load_corpus(...), strategy, settings)` con los parámetros actuales; las `cross_doc` tienen ≥ 2 `sources` distintas; cobertura de los tres documentos.
- [ ] **Step 2:** Escribir las 32 preguntas siguiendo §7 del spec y la regla de etiquetado (chunk esperado = contiene al menos un dato necesario). Las `synonym` no repiten las palabras clave del documento; las 3 `out_of_scope` "casi dentro" tocan un tema existente con un dato ausente. No copiar los ejemplos ilustrativos tal cual.
- [ ] **Step 3:** `pytest tests/test_dataset.py -q` → PASS.
- [ ] **Step 4:** **Checkpoint con el usuario:** presentarle una tabla con pregunta, tipo, respuesta esperada y chunks esperados por estrategia (con el texto de cada chunk a mano). El usuario aprueba, corrige o descarta cada una. Aplicar los cambios; si descarta alguna, reemplazarla para mantener los conteos o ajustar el test con su acuerdo.
- [ ] **Step 5:** Commit `feat(evals): golden dataset de 32 preguntas revisado`.

### Task 10: Runner — evals de retrieval

**Files:**
- Create: `evals/retrieval_metrics.py`, `evals/runner.py`, `tests/test_retrieval_metrics.py`, `tests/test_runner.py`

**Interfaces:**
- Produces (`evals.retrieval_metrics`): `precision_at_k(retrieved: list[str], expected: set[str], k) -> float`, `recall_at_k(...) -> float`, `hit_at_k(...) -> float` (0/1), `reciprocal_rank(retrieved, expected) -> float`, `summarize(rows: list[dict], ks=(1, 3, 5)) -> dict` (promedios globales y por `type`).
- CLI: `python evals/runner.py retrieval [--strategies headers fixed] [--embedders local openai] [--modes vector bm25 hybrid] [--k 5]`. Excluye `out_of_scope`. Abre índices con `open_index` (si falta alguno: mensaje con el comando de ingesta y código 2). Escribe `evals/results/<YYYYmmdd-HHMMSS>_retrieval.json` (filas por pregunta, resúmenes y las fichas de los índices usados) y `.md` (tablas: estrategia × modo con P/R/Hit/MRR @5; curva @1/@3/@5; estrategia × embedder en `hybrid`; desglose por tipo; lista de preguntas donde `bm25` acierta y `vector` no, y al revés).

- [ ] **Step 1:** Tests de métricas: `precision_at_k(["a","b","c","d","e"], {"a"}, 5) == 0.2`; `recall_at_k(["a","x"], {"a","b"}, 5) == 0.5`; `reciprocal_rank(["x","a"], {"a"}) == 0.5`; `reciprocal_rank(["x"], {"a"}) == 0.0`; `k` mayor que la lista no rompe; `summarize` agrupa por `type`. Runner: `test_runner_retrieval_writes_json_and_md` con índice y embedder falsos y un dataset de 3 filas en `tmp_path`; `test_runner_missing_index_exit_2`.
- [ ] **Step 2:** FAIL. **Step 3:** Implementar. **Step 4:** PASS.
- [ ] **Step 5:** Ingestar `headers` y `fixed` con `local`; correr `python evals/runner.py retrieval --embedders local`. Mostrar la tabla al usuario.
- [ ] **Step 6:** Commit `feat(evals): runner de retrieval con precision, recall, hit rate y MRR`.

### Task 11: Runner — generación, groundedness y rechazo

**Files:**
- Create: `prompts/judge_v1.yaml`, `evals/judge.py`, `evals/generation_metrics.py`, `tests/test_judge.py`, `tests/test_generation_metrics.py`
- Modify: `evals/runner.py`, `tests/test_runner.py`

**Interfaces:**
- Produces (`evals.judge`): `@dataclass Verdict(claims: list[dict], score: float, grounded: bool)` (`claims`: `{"claim": str, "supported": bool}`); `judge_groundedness(answer: str, cited: list[RelatedChunk], provider, settings) -> tuple[Verdict, dict]` (el dict es el uso: tokens, costo). Respuesta sin citas → `Verdict([], 0.0, False)` sin llamar al juez. Salida del juez validada con JSON Schema y reintento (`parse_max_retries`).
- Produces (`evals.generation_metrics`): `summarize_generation(rows) -> dict` con `groundedness_mean`, `grounded_rate`, `answers_with_citation_rate`, `citations_in_retrieved_rate`, `correct_refusal_rate` (sobre `out_of_scope`), `false_refusal_rate` (sobre el resto), costo total y latencia p50/p95.
- CLI: `python evals/runner.py generation [--strategies headers fixed] [--embedder local] [--provider anthropic] [--judge openai] [--limit N] [--no-cache] [--max-cost 1.0]`. Juez == generador → error de uso (código 2). Usa `CostBudget` (del M1, recreado en `evals/generation_metrics.py`): al pasar el tope, corta y reporta lo completado marcándolo como parcial. Resultados en `evals/results/<ts>_generation.{json,md}`.
- `prompts/judge_v1.yaml`: pide descomponer la respuesta en afirmaciones atómicas y marcar cada una como sostenida solo si los chunks citados la respaldan explícitamente; salida `{"claims": [{"claim", "supported"}]}`.

- [ ] **Step 1:** Tests con `FakeProvider`: `test_judge_scores_fraction_of_supported_claims` (3 afirmaciones, 2 sostenidas → 0.667, `grounded=False`), `test_judge_all_supported_is_grounded`, `test_answer_without_citations_skips_judge`, `test_judge_invalid_json_retries`, `test_refusals_excluded_from_groundedness`, `test_correct_and_false_refusal_rates`, `test_runner_rejects_same_judge_and_generator`, `test_cost_budget_stops_and_marks_partial`.
- [ ] **Step 2:** FAIL. **Step 3:** Implementar. **Step 4:** PASS.
- [ ] **Step 5:** Correr `python evals/runner.py generation --limit 3` para verificar costo por pregunta; después la corrida completa de las dos estrategias. Mostrar resultados y costo al usuario.
- [ ] **Step 6:** Commit `feat(evals): groundedness con juez de otro proveedor y métricas de rechazo`.

### Task 12: Comparación de embeddings, corridas finales y README

**Files:**
- Modify: `README.md` (reescritura completa), `.env.example`
- Create: resultados en `evals/results/`

- [ ] **Step 1:** `python -m ingest.ingest --strategy headers --embedder openai` y `--strategy fixed --embedder openai`; `python evals/runner.py retrieval` (matriz completa).
- [ ] **Step 2:** **Decisión con el usuario:** con las tablas, elegir estrategia (y embedder) ganadores, con trade-offs. Actualizar los defaults de `Settings` y `.env.example` si cambian.
- [ ] **Step 3:** README según §9 del spec, con números copiados de los archivos de `evals/results/` (citar el nombre de cada archivo). Incluir el ejemplo real de la Task 7, el diagrama de ingesta y consulta, la explicación de Chroma + BM25 (Search API solo en Cloud), qué significa `score` (RRF), limitaciones y la sección de uso de IA (cómo se armó el dataset y la revisión del usuario). Integrar `docs/chunking-notes.md`.
- [ ] **Step 4:** Verificar que cada número del README coincide con su archivo de resultados.
- [ ] **Step 5:** Prueba desde un clon limpio en un directorio temporal: `git clone`, venv, `pip install -r requirements.txt`, `.env` desde `.env.example` con las keys, ingesta de las dos estrategias, una consulta, `python evals/runner.py retrieval --embedders local`, `pytest -q`. Corregir lo que falle.
- [ ] **Step 6:** Commit `docs(readme): Nubbix Assist con comparación de chunking y resultados de evals`, y `git push`.

### Task 13 (si sobra tiempo, en orden)

- [ ] **CI:** `.github/workflows/retrieval-evals.yml`: en push/PR a `main`, Python 3.12, `pip install -r requirements.txt`, caché del modelo local, `pytest -q -m "not slow"`, ingesta `headers` y `fixed` con `local`, `python evals/runner.py retrieval --embedders local` y un chequeo que falle si `recall@5` de la estrategia elegida en `hybrid` cae por debajo de un umbral (el valor medido menos 0,05). Sin secretos. Commit `ci: evals de retrieval como control de regresión`.
- [ ] **Docker:** `Dockerfile` + `docker-compose.yml` con servicios `ingest`, `ask` y `evals` sobre una imagen, volumen `./data`. Commit `build: docker compose para ingesta, consulta y evals`.
- [ ] **README:** sección de métricas por tipo de pregunta con la tabla del runner.
