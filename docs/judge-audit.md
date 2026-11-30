# Auditoría manual del juez de groundedness (2026-11-30)

Un juez LLM también se equivoca. Después de la primera corrida completa con `judge_v1`
(`evals/results/20261130-030554_generation.json`) se revisaron a mano, contra el texto de los
chunks citados, **todas** las afirmaciones que el juez marcó como no sostenidas: 17 respuestas
(4 de `headers`, 13 de `fixed`).

## Qué se encontró

| Patrón | Casos | ¿Quién se equivoca? |
|---|---|---|
| **Falso negativo del juez**: la afirmación está en el chunk citado (paráfrasis fiel o aplicación directa de una regla, por ejemplo "USD 3000 requiere CFO" a partir de "toda compra superior a USD 2000…") | headers q02; fixed q09, q21 | el juez |
| **Rechazo parcial contado como afirmación**: frases como "no encontré esta información…" o "la documentación no especifica…" se juzgaban como datos sin respaldo | headers q17, q20; fixed q13, q17, q20 | el juez |
| **Dato partido entre chunks consecutivos (`fixed`)**: el dato es verdadero en el corpus, pero el chunk citado solo tiene una parte; el resto está en el chunk vecino, que se recuperó pero no se citó | fixed q02, q11, q14, q15, q16, q18 | el sistema (cita incompleta) |
| **Dato inventado por un corte (`fixed`)**: el chunk termina en "dentro de las 48 horas de" y el modelo completa "de la ausencia"; el corpus dice "de la reincorporación" (el chunk siguiente no se recuperó) | fixed q06 | el sistema (alucinación) |
| **Generalización o agregado menor** del generador: omite la condición "en caso de robo fuera del domicilio", o agrega "directo" a "Manager" | headers q17, q24; fixed q24 | el sistema |

## Qué se cambió

`prompts/judge_v2.yaml` (default desde entonces) corrige solo los dos errores del juez:

1. excluye de la lista de afirmaciones las frases de rechazo parcial;
2. acepta como sostenida la aplicación directa de una regla del fragmento al caso de la pregunta.

Los demás criterios no cambian: los casos de `fixed` y del generador siguen marcándose como no
sostenidos, que es lo correcto. `judge_v1` se conserva para comparar.

## Efecto (mismas respuestas, solo cambia el juez)

| Estrategia | judge_v1 groundedness / totalmente sostenidas | judge_v2 |
|---|---|---|
| headers | 0,944 / 84,6% | 0,992 / 96,2% |
| fixed | 0,775 / 48,0% | 0,847 / 68,0% |

Fuentes: `20261130-030554_generation.json` (v1) y `20261130-031027_generation.json` (v2 sobre las
mismas respuestas, leídas de la caché).

## Lo que el juez v2 todavía marca de más

En la corrida final (`20261130-031606_generation.json`) quedan casos en `headers` donde el juez
penaliza datos que vienen de la **pregunta** ("la certificación cuesta USD 800") o inferencias
razonables ("el aeropuerto queda fuera del domicilio"). Se dejan así: es preferible un juez algo
estricto a uno laxo, y se documenta como limitación.
