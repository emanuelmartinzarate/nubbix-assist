# Notas de chunking (inspección a ojo, 2026-11-28)

Herramienta: `python -m ingest.inspect_chunks --strategy {headers,fixed}`.

## headers — 18 chunks (314–598 caracteres)

Un chunk por sección `##`, con el título del documento y el de la sección adelante. Cada chunk
es una política completa y se entiende sola. No se activa la subdivisión (máximo 1.200
caracteres): ninguna sección del corpus pasa de ~530 caracteres de cuerpo.

## fixed — 35 chunks (94–300 caracteres), parámetros 300 / 60

Se inspeccionaron los 35 chunks con 300 caracteres de ventana y 60 de overlap, cortando en el
espacio en blanco más cercano. Se mantienen esos valores:

- **Ninguna cifra ni término exacto queda partido** (`$45,000 ARS`, `USD 2000`, `#it-ops`,
  `ExpenseHub`, `it@nubbix.com`), porque los cortes caen siempre entre palabras.
- **Cumple el mínimo de 20 chunks de la consigna** con margen (35).
- **Muestra los problemas típicos de la estrategia, que es lo que se quiere medir:**
  - oraciones partidas: "Los aumentos por mérito se revisan una vez al año…" queda con el
    sujeto en `finance_processes.md_8` y el resto en `finance_processes.md_9`;
  - listas cortadas: las licencias especiales de HR empiezan en `hr_policies.md_0` y siguen en
    `hr_policies.md_1`;
  - chunks que mezclan el final de una sección con el comienzo de otra
    (`finance_processes.md_2`, `it_manual.md_6`);
  - chunks sin encabezado de sección (la mayoría).
- Los chunks finales cortos (`finance_processes.md_11`, 94 caracteres; `hr_policies.md_11`, 108)
  tienen información real: el segundo es el que dice que la rendición del crédito de
  capacitación se gestiona con Finance, clave para una pregunta que cruza documentos.
- El overlap de 60 caracteres (≈ una cláusula) hace que la mayoría de las oraciones aparezca
  entera en al menos un chunk, sin duplicar secciones enteras.

Ventanas más grandes (por ejemplo 400 / 80, ≈ 25 chunks) reducirían la fragmentación, pero
acercarían `fixed` a `headers` y la comparación aportaría menos información, que es lo que la
guía pide evitar.
