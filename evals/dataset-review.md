# Revisión del golden dataset (32 preguntas)

Para cada pregunta: ¿la pregunta es buena para su tipo?, ¿la respuesta esperada es correcta según el corpus?, ¿los chunks esperados son los que contienen los datos necesarios? Marcá ✅, corregí o descartá.

Regla de etiquetado: un chunk es esperado si contiene al menos un dato necesario para la respuesta. La columna *recuperó (hybrid, top 5)* es lo que devolvió el sistema hoy (embedder local); ✓ = esperado recuperado, ✗ = esperado no recuperado. No se usó para etiquetar: sirve para detectar etiquetas dudosas.

Textos de todos los chunks al final del documento.

## Resultado de la revisión (2026-11-30, usuario + Claude)

- **32/32 aprobadas.** Respuestas esperadas verificadas contra el corpus completo; ninguna descartada.
- **Regla de etiquetado refinada:** un chunk es esperado si contiene al menos un dato necesario **que no esté completo en otro chunk esperado**. Con `fixed` (overlap de 60 caracteres) el mismo dato aparece a veces en dos chunks consecutivos; contar las dos copias penalizaba el recall por no traer una copia redundante. Si dos chunks traen el mismo dato, queda el que lo trae más completo (o el primero si empatan).
- **Etiquetas `fixed` quitadas por esa regla (9):** q02 `finance_processes.md_1`, q07 `it_manual.md_7`, q11 `it_manual.md_3`, q13 `finance_processes.md_8`, q16 `hr_policies.md_11`, q18 `hr_policies.md_3`, q19 `hr_policies.md_3`, q23 `hr_policies.md_2`, q25 `it_manual.md_1`. `headers` no cambió.
- **Esperados no recuperados que son fallas reales del retrieval** (se mantienen): q06 `hr_policies.md_6` ("de la reincorporación"), q12 `it_manual.md_6` (único chunk con la VPN en Wi-Fi pública), q13 `finance_processes.md_7`, q20.
- **q17** mantiene la respuesta que encadena "reintegro con Finance" (IT) con el proceso general de reintegros (Finance): es el razonamiento entre documentos que la pregunta mide.
- **q10** mantiene "obra social" como sinónimo coloquial de "medicina prepaga".

Las tablas de abajo son las del borrador (antes de quitar las 9 etiquetas).

## q01 · direct · hr_policies.md
**Pregunta:** ¿Cuántos días de vacaciones anuales me corresponden si tengo más de 6 meses en Nubbix?  
**Respuesta esperada:** 14 días corridos por año.

| Estrategia | Esperados | Recuperó (hybrid, top 5) |
|---|---|---|
| headers | hr_policies.md_0 ✓ | hr_policies.md_0, hr_policies.md_1, hr_policies.md_4, finance_processes.md_0, hr_policies.md_2 |
| fixed | hr_policies.md_0 ✓ | hr_policies.md_0, hr_policies.md_8, hr_policies.md_3, it_manual.md_9, finance_processes.md_1 |

## q02 · direct · finance_processes.md
**Pregunta:** ¿Qué tipo de comprobante necesito para que me reintegren un gasto?  
**Respuesta esperada:** Facturas A o B a nombre de Nubbix S.A.

| Estrategia | Esperados | Recuperó (hybrid, top 5) |
|---|---|---|
| headers | finance_processes.md_0 ✓ | finance_processes.md_0, finance_processes.md_5, finance_processes.md_3, finance_processes.md_1, finance_processes.md_4 |
| fixed | finance_processes.md_0 ✓, finance_processes.md_1 ✗ | finance_processes.md_0, finance_processes.md_11, finance_processes.md_10, finance_processes.md_2, hr_policies.md_11 |

## q03 · direct · it_manual.md
**Pregunta:** ¿Cada cuántos años se renuevan los equipos de cómputo?  
**Respuesta esperada:** Cada 3 años.

| Estrategia | Esperados | Recuperó (hybrid, top 5) |
|---|---|---|
| headers | it_manual.md_1 ✓ | it_manual.md_1, finance_processes.md_5, hr_policies.md_3, finance_processes.md_4, it_manual.md_3 |
| fixed | it_manual.md_2 ✓ | it_manual.md_2, it_manual.md_1, it_manual.md_6, hr_policies.md_7, finance_processes.md_10 |

## q04 · direct · it_manual.md
**Pregunta:** ¿Cada cuántos días expiran las contraseñas de Google Workspace y qué largo mínimo deben tener?  
**Respuesta esperada:** Expiran cada 90 días y deben tener un mínimo de 16 caracteres.

| Estrategia | Esperados | Recuperó (hybrid, top 5) |
|---|---|---|
| headers | it_manual.md_2 ✓ | it_manual.md_2, it_manual.md_3, it_manual.md_5, finance_processes.md_5, hr_policies.md_2 |
| fixed | it_manual.md_4 ✓ | it_manual.md_4, it_manual.md_3, it_manual.md_9, it_manual.md_5, hr_policies.md_3 |

## q05 · direct · finance_processes.md
**Pregunta:** ¿Qué día se paga el sueldo?  
**Respuesta esperada:** El último día hábil de cada mes calendario, por transferencia bancaria a la cuenta declarada.

| Estrategia | Esperados | Recuperó (hybrid, top 5) |
|---|---|---|
| headers | finance_processes.md_2 ✓ | finance_processes.md_2, finance_processes.md_4, hr_policies.md_4, hr_policies.md_3, finance_processes.md_3 |
| fixed | finance_processes.md_4 ✓ | finance_processes.md_4, finance_processes.md_7, hr_policies.md_9, finance_processes.md_8, hr_policies.md_3 |

## q06 · direct · hr_policies.md
**Pregunta:** ¿Qué tengo que presentar si falto 4 días o más por enfermedad?  
**Respuesta esperada:** Un certificado médico digitalizado, adjuntado dentro de las 48 horas de la reincorporación.

| Estrategia | Esperados | Recuperó (hybrid, top 5) |
|---|---|---|
| headers | hr_policies.md_2 ✓ | hr_policies.md_2, hr_policies.md_0, finance_processes.md_3, it_manual.md_4, hr_policies.md_4 |
| fixed | hr_policies.md_5 ✓, hr_policies.md_6 ✗ | hr_policies.md_4, hr_policies.md_5, it_manual.md_3, finance_processes.md_11, hr_policies.md_10 |

## q07 · direct · it_manual.md
**Pregunta:** ¿Cuál es el SLA de primera respuesta para incidentes técnicos críticos?  
**Respuesta esperada:** 2 horas hábiles (24 horas hábiles para consultas generales).

| Estrategia | Esperados | Recuperó (hybrid, top 5) |
|---|---|---|
| headers | it_manual.md_4 ✓ | it_manual.md_4, it_manual.md_0, hr_policies.md_3, hr_policies.md_1, hr_policies.md_2 |
| fixed | it_manual.md_7 ✓, it_manual.md_8 ✓ | it_manual.md_8, it_manual.md_7, it_manual.md_0, it_manual.md_1, hr_policies.md_10 |

## q08 · direct · finance_processes.md
**Pregunta:** ¿Durante cuántos años se archivan los comprobantes fiscales?  
**Respuesta esperada:** Un mínimo de 10 años, en el Google Drive de Finance.

| Estrategia | Esperados | Recuperó (hybrid, top 5) |
|---|---|---|
| headers | finance_processes.md_5 ✓ | finance_processes.md_5, finance_processes.md_0, it_manual.md_3, finance_processes.md_3, it_manual.md_1 |
| fixed | finance_processes.md_10 ✓ | finance_processes.md_10, finance_processes.md_9, it_manual.md_6, finance_processes.md_5, finance_processes.md_0 |

## q09 · synonym · hr_policies.md
**Pregunta:** ¿La empresa me ayuda a pagar el wifi cuando trabajo desde mi casa? ¿Con cuánto?  
**Respuesta esperada:** Sí: un estipendio mensual de $45,000 ARS para conectividad e insumos de Home Office, que se liquida en el recibo de sueldo.

| Estrategia | Esperados | Recuperó (hybrid, top 5) |
|---|---|---|
| headers | hr_policies.md_1 ✓ | it_manual.md_1, it_manual.md_4, hr_policies.md_1, it_manual.md_5, it_manual.md_0 |
| fixed | hr_policies.md_3 ✓ | it_manual.md_7, hr_policies.md_3, it_manual.md_9, it_manual.md_6, it_manual.md_3 |

## q10 · synonym · hr_policies.md
**Pregunta:** ¿Qué porcentaje de la obra social de mi familia paga Nubbix?  
**Respuesta esperada:** La medicina prepaga cubre el 50% para el grupo familiar directo (100% para el empleado).

| Estrategia | Esperados | Recuperó (hybrid, top 5) |
|---|---|---|
| headers | hr_policies.md_5 ✓ | hr_policies.md_5, finance_processes.md_0, hr_policies.md_0, finance_processes.md_5, hr_policies.md_1 |
| fixed | hr_policies.md_10 ✓ | hr_policies.md_6, hr_policies.md_10, finance_processes.md_11, hr_policies.md_8, it_manual.md_9 |

## q11 · synonym · it_manual.md
**Pregunta:** Me olvidé la notebook en un taxi y no la encuentro, ¿a quién le aviso?  
**Respuesta esperada:** Hay que notificar de inmediato al canal de Slack #it-ops y enviar un email a it@nubbix.com.

| Estrategia | Esperados | Recuperó (hybrid, top 5) |
|---|---|---|
| headers | it_manual.md_1 ✓ | it_manual.md_1, hr_policies.md_2, it_manual.md_5, finance_processes.md_5, it_manual.md_3 |
| fixed | it_manual.md_2 ✓, it_manual.md_3 ✓ | it_manual.md_1, it_manual.md_3, hr_policies.md_4, it_manual.md_2, it_manual.md_10 |

## q12 · synonym · it_manual.md
**Pregunta:** Estoy en un bar con wifi abierto, ¿puedo entrar a los sistemas de la empresa así nomás?  
**Respuesta esperada:** No: desde redes Wi-Fi públicas es obligatorio usar la VPN corporativa.

| Estrategia | Esperados | Recuperó (hybrid, top 5) |
|---|---|---|
| headers | it_manual.md_3 ✓ | it_manual.md_0, it_manual.md_4, it_manual.md_1, it_manual.md_3, finance_processes.md_0 |
| fixed | it_manual.md_6 ✗ | it_manual.md_0, it_manual.md_3, it_manual.md_5, hr_policies.md_8, it_manual.md_7 |

## q13 · synonym · finance_processes.md
**Pregunta:** ¿Cuándo me pagan el plus por rendimiento?  
**Respuesta esperada:** Los bonos por desempeño se calculan por semestre y se liquidan junto con el sueldo de junio y diciembre.

| Estrategia | Esperados | Recuperó (hybrid, top 5) |
|---|---|---|
| headers | finance_processes.md_4 ✓ | finance_processes.md_2, finance_processes.md_4, finance_processes.md_0, finance_processes.md_3, it_manual.md_5 |
| fixed | finance_processes.md_7 ✗, finance_processes.md_8 ✓ | finance_processes.md_8, finance_processes.md_5, finance_processes.md_4, finance_processes.md_2, finance_processes.md_3 |

## q14 · synonym · finance_processes.md
**Pregunta:** Quiero comprar un programa que sale 150 dólares, ¿quién lo tiene que autorizar?  
**Respuesta esperada:** Por ser menor a USD 200, alcanza con la aprobación del Manager directo.

| Estrategia | Esperados | Recuperó (hybrid, top 5) |
|---|---|---|
| headers | finance_processes.md_1 ✓ | finance_processes.md_3, finance_processes.md_5, finance_processes.md_1, it_manual.md_1, it_manual.md_3 |
| fixed | finance_processes.md_2 ✓ | finance_processes.md_11, finance_processes.md_6, finance_processes.md_2, hr_policies.md_10, finance_processes.md_3 |

## q15 · synonym · hr_policies.md
**Pregunta:** Si amanezco con fiebre, ¿hasta qué hora tengo para avisar que no voy y por dónde?  
**Respuesta esperada:** Antes de las 10 AM del día de la ausencia, avisando a tu Manager y a People por el canal de Slack #people-avisos.

| Estrategia | Esperados | Recuperó (hybrid, top 5) |
|---|---|---|
| headers | hr_policies.md_2 ✓ | hr_policies.md_2, hr_policies.md_4, it_manual.md_4, it_manual.md_0, it_manual.md_5 |
| fixed | hr_policies.md_4 ✓, hr_policies.md_5 ✓ | hr_policies.md_5, it_manual.md_8, finance_processes.md_11, hr_policies.md_9, hr_policies.md_4 |

## q16 · cross_doc · hr_policies.md, finance_processes.md
**Pregunta:** ¿Cuánto crédito tengo para capacitación y cómo hago para que me lo reintegren?  
**Respuesta esperada:** USD 500 anuales para cursos, certificaciones y libros de tecnología; se rinde cargando la factura en ExpenseHub dentro de los 30 días posteriores a la compra.

| Estrategia | Esperados | Recuperó (hybrid, top 5) |
|---|---|---|
| headers | hr_policies.md_5 ✓, finance_processes.md_3 ✓ | finance_processes.md_3, hr_policies.md_5, finance_processes.md_5, finance_processes.md_0, finance_processes.md_4 |
| fixed | hr_policies.md_10 ✓, hr_policies.md_11 ✗, finance_processes.md_5 ✓, finance_processes.md_6 ✓ | finance_processes.md_5, hr_policies.md_10, finance_processes.md_11, finance_processes.md_2, finance_processes.md_6 |

## q17 · cross_doc · it_manual.md, finance_processes.md
**Pregunta:** En un viaje de trabajo me robaron la computadora en el aeropuerto: ¿qué pasos sigo y me devuelven lo que gaste por eso?  
**Respuesta esperada:** Avisar a #it-ops y a it@nubbix.com, hacer la denuncia policial dentro de las 48 horas, pedir a IT un equipo de reemplazo temporal y gestionar el reintegro de los gastos con Finance, cargando la rendición en ExpenseHub antes del día 25 con facturas A o B a nombre de Nubbix S.A.

| Estrategia | Esperados | Recuperó (hybrid, top 5) |
|---|---|---|
| headers | it_manual.md_1 ✓, it_manual.md_4 ✓, finance_processes.md_0 ✓ | it_manual.md_1, it_manual.md_4, finance_processes.md_0, it_manual.md_3, finance_processes.md_5 |
| fixed | it_manual.md_2 ✓, it_manual.md_3 ✓, it_manual.md_8 ✓, it_manual.md_9 ✗, finance_processes.md_1 ✗ | it_manual.md_2, it_manual.md_8, it_manual.md_7, it_manual.md_3, finance_processes.md_0 |

## q18 · cross_doc · finance_processes.md, hr_policies.md
**Pregunta:** ¿El bono de desempeño cambia si trabajo desde casa? ¿Y cuántos días tengo que ir a la oficina?  
**Respuesta esperada:** El bono no está condicionado a la modalidad de trabajo si se cumplen los objetivos; el mínimo presencial es de 2 días por mes en oficina.

| Estrategia | Esperados | Recuperó (hybrid, top 5) |
|---|---|---|
| headers | finance_processes.md_4 ✓, hr_policies.md_1 ✓ | finance_processes.md_4, hr_policies.md_1, hr_policies.md_3, hr_policies.md_4, finance_processes.md_3 |
| fixed | finance_processes.md_8 ✓, hr_policies.md_2 ✓, hr_policies.md_3 ✓ | finance_processes.md_7, hr_policies.md_3, finance_processes.md_8, hr_policies.md_7, hr_policies.md_2 |

## q19 · cross_doc · hr_policies.md, it_manual.md
**Pregunta:** Si me voy a trabajar 3 semanas desde otro país, ¿qué aprobaciones necesito y qué tengo que usar para conectarme desde el wifi del hotel?  
**Respuesta esperada:** Más de 14 días consecutivos fuera del país requiere aprobación expresa del Manager y de la Gerencia de People; en Wi-Fi públicas la VPN corporativa es obligatoria.

| Estrategia | Esperados | Recuperó (hybrid, top 5) |
|---|---|---|
| headers | hr_policies.md_1 ✓, it_manual.md_3 ✓ | hr_policies.md_1, it_manual.md_3, hr_policies.md_4, it_manual.md_0, it_manual.md_4 |
| fixed | hr_policies.md_3 ✓, hr_policies.md_4 ✓, it_manual.md_6 ✓ | hr_policies.md_3, it_manual.md_6, it_manual.md_7, hr_policies.md_4, finance_processes.md_11 |

## q20 · cross_doc · hr_policies.md, finance_processes.md
**Pregunta:** Mi certificación sale 800 dólares: ¿cuánto me cubre Nubbix y qué aprobaciones necesito por la diferencia?  
**Respuesta esperada:** El crédito de capacitación es de USD 500 anuales; como el monto lo supera, se aplica el proceso estándar de Compras, que para montos entre USD 200 y USD 2000 exige aprobación del Manager y del VP del área.

| Estrategia | Esperados | Recuperó (hybrid, top 5) |
|---|---|---|
| headers | hr_policies.md_5 ✓, finance_processes.md_3 ✓, finance_processes.md_1 ✓ | finance_processes.md_3, finance_processes.md_5, finance_processes.md_1, hr_policies.md_5, it_manual.md_0 |
| fixed | hr_policies.md_10 ✓, finance_processes.md_5 ✓, finance_processes.md_6 ✓, finance_processes.md_3 ✗ | finance_processes.md_5, it_manual.md_1, finance_processes.md_6, hr_policies.md_10, hr_policies.md_6 |

## q21 · cross_doc · finance_processes.md, it_manual.md
**Pregunta:** Necesito contratar un SaaS de USD 3000 para el equipo: ¿qué hace falta para comprarlo y cómo pido después acceso de administrador?  
**Respuesta esperada:** La compra requiere comparar al menos 2 presupuestos y aprobación del CFO; el acceso de administrador se pide por ticket a la mesa de ayuda de IT y requiere doble aprobación del Tech Lead y del CISO.

| Estrategia | Esperados | Recuperó (hybrid, top 5) |
|---|---|---|
| headers | finance_processes.md_1 ✓, it_manual.md_0 ✓ | finance_processes.md_1, it_manual.md_0, finance_processes.md_3, finance_processes.md_5, hr_policies.md_5 |
| fixed | finance_processes.md_3 ✓, it_manual.md_0 ✓, it_manual.md_1 ✓ | it_manual.md_1, finance_processes.md_2, finance_processes.md_3, hr_policies.md_10, it_manual.md_0 |

## q22 · distractor · hr_policies.md
**Pregunta:** Me caso en marzo, ¿cuántos días de licencia me dan?  
**Respuesta esperada:** 10 días corridos por matrimonio.

| Estrategia | Esperados | Recuperó (hybrid, top 5) |
|---|---|---|
| headers | hr_policies.md_0 ✓ | hr_policies.md_0, hr_policies.md_2, it_manual.md_1, finance_processes.md_1, hr_policies.md_1 |
| fixed | hr_policies.md_1 ✓ | hr_policies.md_1, hr_policies.md_0, hr_policies.md_4, finance_processes.md_2, it_manual.md_3 |

## q23 · distractor · hr_policies.md
**Pregunta:** ¿Cuántos días de licencia me corresponden si fallece mi padre?  
**Respuesta esperada:** 3 días hábiles.

| Estrategia | Esperados | Recuperó (hybrid, top 5) |
|---|---|---|
| headers | hr_policies.md_0 ✓ | hr_policies.md_0, hr_policies.md_2, it_manual.md_4, it_manual.md_2, hr_policies.md_4 |
| fixed | hr_policies.md_1 ✓, hr_policies.md_2 ✗ | hr_policies.md_1, hr_policies.md_0, it_manual.md_8, hr_policies.md_4, hr_policies.md_9 |

## q24 · distractor · finance_processes.md
**Pregunta:** Necesito comprar insumos por USD 1500, ¿qué aprobaciones hacen falta?  
**Respuesta esperada:** La del Manager y la del VP del área (montos entre USD 200 y USD 2000).

| Estrategia | Esperados | Recuperó (hybrid, top 5) |
|---|---|---|
| headers | finance_processes.md_1 ✓ | finance_processes.md_1, finance_processes.md_3, finance_processes.md_5, hr_policies.md_5, hr_policies.md_1 |
| fixed | finance_processes.md_3 ✓ | finance_processes.md_2, finance_processes.md_6, finance_processes.md_3, finance_processes.md_11, finance_processes.md_5 |

## q25 · distractor · it_manual.md
**Pregunta:** ¿En cuánto tiempo resuelven un pedido de acceso de solo lectura?  
**Respuesta esperada:** 4 horas hábiles.

| Estrategia | Esperados | Recuperó (hybrid, top 5) |
|---|---|---|
| headers | it_manual.md_0 ✓ | it_manual.md_0, it_manual.md_4, it_manual.md_1, it_manual.md_5, hr_policies.md_1 |
| fixed | it_manual.md_0 ✓, it_manual.md_1 ✓ | it_manual.md_0, it_manual.md_1, it_manual.md_7, it_manual.md_8, hr_policies.md_5 |

## q26 · distractor · hr_policies.md
**Pregunta:** ¿De cuánto es el regalo que recibo por mi cumpleaños?  
**Respuesta esperada:** Un bono de regalo de $20,000 ARS canjeable en la plataforma de beneficios corporativos (además de medio día libre).

| Estrategia | Esperados | Recuperó (hybrid, top 5) |
|---|---|---|
| headers | hr_policies.md_3 ✓ | hr_policies.md_3, hr_policies.md_1, finance_processes.md_3, finance_processes.md_4, finance_processes.md_5 |
| fixed | hr_policies.md_7 ✓ | hr_policies.md_7, hr_policies.md_6, hr_policies.md_3, finance_processes.md_7, finance_processes.md_6 |

## q27 · out_of_scope
**Pregunta:** ¿Nubbix tiene gimnasio o descuentos en gimnasios para empleados?  
**Respuesta esperada:** Fuera de alcance: el corpus no menciona gimnasios.

Sin chunks esperados: el sistema debería responder la frase de rechazo.

## q28 · out_of_scope
**Pregunta:** ¿Cuál es el horario de la cafetería de la oficina?  
**Respuesta esperada:** Fuera de alcance: el corpus no menciona cafetería.

Sin chunks esperados: el sistema debería responder la frase de rechazo.

## q29 · out_of_scope
**Pregunta:** ¿Cómo configuro la impresora de la oficina?  
**Respuesta esperada:** Fuera de alcance: el manual de IT no habla de impresoras.

Sin chunks esperados: el sistema debería responder la frase de rechazo.

## q30 · out_of_scope · hr_policies.md
**Pregunta:** ¿Cuántos días de vacaciones tengo si llevo 3 meses en la empresa?  
**Respuesta esperada:** Casi dentro: el corpus solo define vacaciones para quienes tienen más de 6 meses.

Sin chunks esperados: el sistema debería responder la frase de rechazo.

## q31 · out_of_scope · finance_processes.md
**Pregunta:** ¿Cuál es el monto máximo diario para hotel en un viaje de trabajo?  
**Respuesta esperada:** Casi dentro: el corpus solo fija un tope diario para almuerzo/cena ($25,000 ARS), no para alojamiento.

Sin chunks esperados: el sistema debería responder la frase de rechazo.

## q32 · out_of_scope · hr_policies.md
**Pregunta:** ¿Cuántos días de licencia me corresponden por mudanza?  
**Respuesta esperada:** Casi dentro: la sección de licencias especiales no incluye mudanza.

Sin chunks esperados: el sistema debería responder la frase de rechazo.

# Anexo: chunks `headers`

### finance_processes.md_0 · Reintegro de Gastos y Viáticos
```
# Procesos Financieros y Reintegros - Nubbix
## Reintegro de Gastos y Viáticos
Los gastos operativos, viajes corporativos o comidas con clientes pueden ser reembolsados cumpliendo las siguientes condiciones:
- Todos los comprobantes deben ser facturas A o B a nombre de Nubbix S.A.
- El monto máximo diario permitido para almuerzo/cena corporativa en viajes es de $25,000 ARS.
- Las rendiciones deben ser cargadas en la plataforma ExpenseHub antes del día 25 de cada mes.
- Reintegros ingresados después del día 25 se procesarán en el ciclo de pagos del mes siguiente.
```

### finance_processes.md_1 · Solicitud de Compras de Insumos y Licencias
```
# Procesos Financieros y Reintegros - Nubbix
## Solicitud de Compras de Insumos y Licencias
Para compras de software, licencias SaaS o insumos de oficina menores a USD 200, basta con la aprobación del Manager directo.
Para montos entre USD 200 y USD 2000, se exige aprobación del Manager y del VP del área.
Toda compra superior a USD 2000 requiere comparativa de al menos 2 presupuestos de proveedores y aprobación del CFO.
```

### finance_processes.md_2 · Fechas y Proceso de Cobro de Haberes
```
# Procesos Financieros y Reintegros - Nubbix
## Fechas y Proceso de Cobro de Haberes
El pago de haberes (sueldos) se efectúa el último día hábil de cada mes calendario mediante transferencia bancaria a la cuenta declarada por el empleado.
Los recibos de sueldo digitales están disponibles para descarga en el portal de People el primer día hábil del mes posterior.
```

### finance_processes.md_3 · Presupuesto de Capacitación y Reembolsos Educativos
```
# Procesos Financieros y Reintegros - Nubbix
## Presupuesto de Capacitación y Reembolsos Educativos
El crédito de capacitación otorgado por People (USD 500 anuales) se rinde cargando la factura del curso o certificación en ExpenseHub, dentro de los 30 días posteriores a la compra.
Los reembolsos educativos no requieren aprobación del VP si el monto no supera el crédito anual asignado; superado ese monto, se aplica el proceso estándar de Compras de Insumos.
No se reembolsan cursos que no estén relacionados con la función técnica o profesional del colaborador.
```

### finance_processes.md_4 · Bonos y Compensación Variable
```
# Procesos Financieros y Reintegros - Nubbix
## Bonos y Compensación Variable
Los bonos por desempeño se calculan de forma semestral en base a objetivos individuales y de equipo, y se liquidan junto con el sueldo de junio y diciembre.
El bono no está condicionado a la modalidad de trabajo, presencial u home office, siempre que se cumplan los objetivos acordados con el Manager.
Los aumentos por mérito se revisan una vez al año durante el proceso de Performance Review, coordinado entre People y los Managers de cada área.
```

### finance_processes.md_5 · Facturación y Comprobantes Fiscales
```
# Procesos Financieros y Reintegros - Nubbix
## Facturación y Comprobantes Fiscales
Todas las facturas emitidas por proveedores a Nubbix S.A. deben incluir CUIT, condición frente al IVA y detalle de los ítems facturados.
Los comprobantes se archivan digitalmente en el Google Drive de Finance durante un mínimo de 10 años, según la normativa impositiva vigente.
Ante una inconsistencia entre el comprobante y la orden de compra, Finance puede rechazar el reintegro hasta que se regularice la documentación.
```

### hr_policies.md_0 · Licencias y Vacaciones
```
# Políticas de Recursos Humanos - Nubbix
## Licencias y Vacaciones
Todos los empleados con más de 6 meses en Nubbix tienen derecho a 14 días corridos de vacaciones anuales. Las solicitudes deben ingresarse en el portal de People con al menos 15 días de anticipación.
Existen licencias especiales remuneradas:
- Nacimiento o adopción: 15 días corridos para el progenitor no gestante.
- Matrimonio: 10 días corridos.
- Fallecimiento de familiar directo (padres, hijos, cónyuge): 3 días hábiles.
- Días por estudio: Hasta 10 días al año para exámenes universitarios (máximo 2 días por examen).
```

### hr_policies.md_1 · Modalidad de Trabajo y Home Office
```
# Políticas de Recursos Humanos - Nubbix
## Modalidad de Trabajo y Home Office
Nubbix opera bajo un esquema híbrido flexible. Cada equipo define sus días presenciales (mínimo 2 días por mes en oficina).
El estipendio mensual para conectividad e insumos de Home Office es de $45,000 ARS y se liquida automáticamente en el recibo de sueldo de cada mes.
Para trabajar en forma remota desde fuera del país de residencia por más de 14 días consecutivos, se requiere aprobación expresa del Manager y la Gerencia de People.
```

### hr_policies.md_2 · Licencias por Enfermedad y Ausentismo
```
# Políticas de Recursos Humanos - Nubbix
## Licencias por Enfermedad y Ausentismo
Ante una enfermedad o accidente, el empleado debe avisar a su Manager y a People antes de las 10 AM del día de la ausencia, utilizando el canal de Slack #people-avisos.
Las ausencias de hasta 3 días corridos se justifican cargando una declaración jurada en el portal de People.
Las ausencias de 4 días o más requieren certificado médico digitalizado, adjuntado dentro de las 48 horas de la reincorporación.
Nubbix no descuenta haberes por licencias médicas debidamente justificadas dentro de los plazos establecidos.
```

### hr_policies.md_3 · Cumpleaños y Reconocimientos
```
# Políticas de Recursos Humanos - Nubbix
## Cumpleaños y Reconocimientos
El día de cumpleaños del colaborador es medio día libre, a coordinar previamente con el Manager directo según la carga de trabajo del equipo.
Adicionalmente, People envía un bono de regalo de $20,000 ARS canjeable en la plataforma de beneficios corporativos.
Los aniversarios laborales (cumplidos 1, 3 y 5 años en la empresa) se reconocen públicamente en el canal de Slack #nubbix-family.
```

### hr_policies.md_4 · Feriados y Días No Laborables
```
# Políticas de Recursos Humanos - Nubbix
## Feriados y Días No Laborables
Nubbix respeta el calendario de feriados nacionales vigente en el país de residencia de cada colaborador.
Si un feriado nacional coincide con un día de home office, el colaborador no debe recuperar horas ni compensar el día.
Los feriados puente definidos por el Gobierno se toman como día no laborable únicamente si el equipo lo aprueba con al menos 5 días de anticipación.
```

### hr_policies.md_5 · Beneficios
```
# Políticas de Recursos Humanos - Nubbix
## Beneficios
- Medicina prepaga: Cubierta al 100% para el empleado y 50% para grupo familiar directo.
- Crédito de capacitación: USD 500 anuales reembolsables para cursos, certificaciones y libros de tecnología. La rendición del gasto se gestiona con el equipo de Finance.
```

### it_manual.md_0 · Solicitud de Accesos y Permisos
```
# Manual de IT y Seguridad - Nubbix
## Solicitud de Accesos y Permisos
Los accesos a sistemas (GitHub, AWS, VPN, GCP, Jira) deben solicitarse mediante ticket en la mesa de ayuda de IT.
El tiempo estándar de resolución para permisos de lectura es de 4 horas hábiles. Accesos con permisos de Administrador o Producción requieren doble aprobación: el Tech Lead del equipo y el CISO de Nubbix.
```

### it_manual.md_1 · Equipos de Trabajo y Hardware
```
# Manual de IT y Seguridad - Nubbix
## Equipos de Trabajo y Hardware
A cada nuevo integrante se le asigna una MacBook Pro M2/M3 o un Dell XPS de gama alta con 32GB RAM.
La renovación de equipos de cómputo se realiza cada 3 años.
En caso de pérdida, robo o daño grave del equipo corporativo, el colaborador debe:
1. Notificar inmediatamente al canal de Slack #it-ops y enviar un email a it@nubbix.com.
2. Presentar la denuncia policial correspondiente dentro de las 48 horas en caso de robo fuera del domicilio.
```

### it_manual.md_2 · Políticas de Contraseñas y MFA
```
# Manual de IT y Seguridad - Nubbix
## Políticas de Contraseñas y MFA
Todos los colaboradores deben activar Autenticación de Dos Factores (MFA) vía aplicación Google Authenticator o 1Password en todas las cuentas corporativas.
Las contraseñas de Google Workspace expiran cada 90 días y deben poseer un mínimo de 16 caracteres.
Está estrictamente prohibido compartir credenciales corporativas a través de Slack o correo electrónico.
```

### it_manual.md_3 · Seguridad de Datos y Backups
```
# Manual de IT y Seguridad - Nubbix
## Seguridad de Datos y Backups
Toda la información sensible de clientes debe almacenarse exclusivamente en Google Drive corporativo o en los buckets de AWS autorizados por IT, nunca en discos locales sin cifrar.
Los backups de las bases de datos productivas se ejecutan de forma automática cada 6 horas y se retienen por 90 días.
El uso de la VPN corporativa es obligatorio al conectarse desde redes Wi-Fi públicas, como aeropuertos, cafés u hoteles.
```

### it_manual.md_4 · Soporte Técnico y Mesa de Ayuda
```
# Manual de IT y Seguridad - Nubbix
## Soporte Técnico y Mesa de Ayuda
Los incidentes técnicos (fallas de hardware, errores de acceso, problemas de conectividad) se reportan por el canal de Slack #it-help o mediante ticket en la mesa de ayuda.
El SLA de primera respuesta es de 2 horas hábiles para incidentes críticos y de 24 horas hábiles para consultas generales.
Si el incidente ocurre durante un viaje de trabajo, el colaborador puede solicitar un equipo de reemplazo temporal coordinando con IT y, de corresponder, gestionar el reintegro de los gastos asociados con Finance.
```

### it_manual.md_5 · Offboarding y Baja de Colaboradores
```
# Manual de IT y Seguridad - Nubbix
## Offboarding y Baja de Colaboradores
Cuando un colaborador deja Nubbix, IT desactiva todos sus accesos (GitHub, AWS, VPN, Google Workspace) dentro de las 24 horas de notificada la baja por People.
El equipo asignado (MacBook o Dell XPS) debe devolverse a la oficina central o a un punto de retiro coordinado con IT antes del último día hábil.
Las credenciales y tokens de API personales deben rotarse o revocarse como parte del checklist de baja.
```

# Anexo: chunks `fixed`

### finance_processes.md_0 · Procesos Financieros y Reintegros - Nubbix
```
# Procesos Financieros y Reintegros - Nubbix

## Reintegro de Gastos y Viáticos
Los gastos operativos, viajes corporativos o comidas con clientes pueden ser reembolsados cumpliendo las siguientes condiciones:
- Todos los comprobantes deben ser facturas A o B a nombre de Nubbix S.A.
- El monto máximo
```

### finance_processes.md_1 · Reintegro de Gastos y Viáticos
```
ser facturas A o B a nombre de Nubbix S.A.
- El monto máximo diario permitido para almuerzo/cena corporativa en viajes es de $25,000 ARS.
- Las rendiciones deben ser cargadas en la plataforma ExpenseHub antes del día 25 de cada mes.
- Reintegros ingresados después del día 25 se procesarán en el
```

### finance_processes.md_2 · Reintegro de Gastos y Viáticos
```
Reintegros ingresados después del día 25 se procesarán en el ciclo de pagos del mes siguiente.

## Solicitud de Compras de Insumos y Licencias
Para compras de software, licencias SaaS o insumos de oficina menores a USD 200, basta con la aprobación del Manager directo.
Para montos entre USD 200 y USD
```

### finance_processes.md_3 · Solicitud de Compras de Insumos y Licencias
```
del Manager directo.
Para montos entre USD 200 y USD 2000, se exige aprobación del Manager y del VP del área.
Toda compra superior a USD 2000 requiere comparativa de al menos 2 presupuestos de proveedores y aprobación del CFO.

## Fechas y Proceso de Cobro de Haberes
El pago de haberes (sueldos) se
```

### finance_processes.md_4 · Fechas y Proceso de Cobro de Haberes
```
Proceso de Cobro de Haberes
El pago de haberes (sueldos) se efectúa el último día hábil de cada mes calendario mediante transferencia bancaria a la cuenta declarada por el empleado.
Los recibos de sueldo digitales están disponibles para descarga en el portal de People el primer día hábil del mes
```

### finance_processes.md_5 · Fechas y Proceso de Cobro de Haberes
```
descarga en el portal de People el primer día hábil del mes posterior.

## Presupuesto de Capacitación y Reembolsos Educativos
El crédito de capacitación otorgado por People (USD 500 anuales) se rinde cargando la factura del curso o certificación en ExpenseHub, dentro de los 30 días posteriores a la
```

### finance_processes.md_6 · Presupuesto de Capacitación y Reembolsos Educativos
```
en ExpenseHub, dentro de los 30 días posteriores a la compra.
Los reembolsos educativos no requieren aprobación del VP si el monto no supera el crédito anual asignado; superado ese monto, se aplica el proceso estándar de Compras de Insumos.
No se reembolsan cursos que no estén relacionados con la
```

### finance_processes.md_7 · Presupuesto de Capacitación y Reembolsos Educativos
```
No se reembolsan cursos que no estén relacionados con la función técnica o profesional del colaborador.

## Bonos y Compensación Variable
Los bonos por desempeño se calculan de forma semestral en base a objetivos individuales y de equipo, y se liquidan junto con el sueldo de junio y diciembre.
El
```

### finance_processes.md_8 · Bonos y Compensación Variable
```
y se liquidan junto con el sueldo de junio y diciembre.
El bono no está condicionado a la modalidad de trabajo, presencial u home office, siempre que se cumplan los objetivos acordados con el Manager.
Los aumentos por mérito se revisan una vez al año durante el proceso de Performance Review,
```

### finance_processes.md_9 · Bonos y Compensación Variable
```
una vez al año durante el proceso de Performance Review, coordinado entre People y los Managers de cada área.

## Facturación y Comprobantes Fiscales
Todas las facturas emitidas por proveedores a Nubbix S.A. deben incluir CUIT, condición frente al IVA y detalle de los ítems facturados.
Los
```

### finance_processes.md_10 · Facturación y Comprobantes Fiscales
```
frente al IVA y detalle de los ítems facturados.
Los comprobantes se archivan digitalmente en el Google Drive de Finance durante un mínimo de 10 años, según la normativa impositiva vigente.
Ante una inconsistencia entre el comprobante y la orden de compra, Finance puede rechazar el reintegro hasta
```

### finance_processes.md_11 · Facturación y Comprobantes Fiscales
```
orden de compra, Finance puede rechazar el reintegro hasta que se regularice la documentación.
```

### hr_policies.md_0 · Políticas de Recursos Humanos - Nubbix
```
# Políticas de Recursos Humanos - Nubbix

## Licencias y Vacaciones
Todos los empleados con más de 6 meses en Nubbix tienen derecho a 14 días corridos de vacaciones anuales. Las solicitudes deben ingresarse en el portal de People con al menos 15 días de anticipación.
Existen licencias especiales
```

### hr_policies.md_1 · Licencias y Vacaciones
```
menos 15 días de anticipación.
Existen licencias especiales remuneradas:
- Nacimiento o adopción: 15 días corridos para el progenitor no gestante.
- Matrimonio: 10 días corridos.
- Fallecimiento de familiar directo (padres, hijos, cónyuge): 3 días hábiles.
- Días por estudio: Hasta 10 días al año
```

### hr_policies.md_2 · Licencias y Vacaciones
```
3 días hábiles.
- Días por estudio: Hasta 10 días al año para exámenes universitarios (máximo 2 días por examen).

## Modalidad de Trabajo y Home Office
Nubbix opera bajo un esquema híbrido flexible. Cada equipo define sus días presenciales (mínimo 2 días por mes en oficina).
El estipendio mensual
```

### hr_policies.md_3 · Modalidad de Trabajo y Home Office
```
(mínimo 2 días por mes en oficina).
El estipendio mensual para conectividad e insumos de Home Office es de $45,000 ARS y se liquida automáticamente en el recibo de sueldo de cada mes.
Para trabajar en forma remota desde fuera del país de residencia por más de 14 días consecutivos, se requiere
```

### hr_policies.md_4 · Modalidad de Trabajo y Home Office
```
de residencia por más de 14 días consecutivos, se requiere aprobación expresa del Manager y la Gerencia de People.

## Licencias por Enfermedad y Ausentismo
Ante una enfermedad o accidente, el empleado debe avisar a su Manager y a People antes de las 10 AM del día de la ausencia, utilizando el canal
```

### hr_policies.md_5 · Licencias por Enfermedad y Ausentismo
```
de las 10 AM del día de la ausencia, utilizando el canal de Slack #people-avisos.
Las ausencias de hasta 3 días corridos se justifican cargando una declaración jurada en el portal de People.
Las ausencias de 4 días o más requieren certificado médico digitalizado, adjuntado dentro de las 48 horas de
```

### hr_policies.md_6 · Licencias por Enfermedad y Ausentismo
```
médico digitalizado, adjuntado dentro de las 48 horas de la reincorporación.
Nubbix no descuenta haberes por licencias médicas debidamente justificadas dentro de los plazos establecidos.

## Cumpleaños y Reconocimientos
El día de cumpleaños del colaborador es medio día libre, a coordinar previamente
```

### hr_policies.md_7 · Cumpleaños y Reconocimientos
```
del colaborador es medio día libre, a coordinar previamente con el Manager directo según la carga de trabajo del equipo.
Adicionalmente, People envía un bono de regalo de $20,000 ARS canjeable en la plataforma de beneficios corporativos.
Los aniversarios laborales (cumplidos 1, 3 y 5 años en la
```

### hr_policies.md_8 · Cumpleaños y Reconocimientos
```
Los aniversarios laborales (cumplidos 1, 3 y 5 años en la empresa) se reconocen públicamente en el canal de Slack #nubbix-family.

## Feriados y Días No Laborables
Nubbix respeta el calendario de feriados nacionales vigente en el país de residencia de cada colaborador.
Si un feriado nacional
```

### hr_policies.md_9 · Feriados y Días No Laborables
```
de residencia de cada colaborador.
Si un feriado nacional coincide con un día de home office, el colaborador no debe recuperar horas ni compensar el día.
Los feriados puente definidos por el Gobierno se toman como día no laborable únicamente si el equipo lo aprueba con al menos 5 días de
```

### hr_policies.md_10 · Feriados y Días No Laborables
```
únicamente si el equipo lo aprueba con al menos 5 días de anticipación.

## Beneficios
- Medicina prepaga: Cubierta al 100% para el empleado y 50% para grupo familiar directo.
- Crédito de capacitación: USD 500 anuales reembolsables para cursos, certificaciones y libros de tecnología. La rendición
```

### hr_policies.md_11 · Beneficios
```
cursos, certificaciones y libros de tecnología. La rendición del gasto se gestiona con el equipo de Finance.
```

### it_manual.md_0 · Manual de IT y Seguridad - Nubbix
```
# Manual de IT y Seguridad - Nubbix

## Solicitud de Accesos y Permisos
Los accesos a sistemas (GitHub, AWS, VPN, GCP, Jira) deben solicitarse mediante ticket en la mesa de ayuda de IT.
El tiempo estándar de resolución para permisos de lectura es de 4 horas hábiles. Accesos con permisos de
```

### it_manual.md_1 · Solicitud de Accesos y Permisos
```
de lectura es de 4 horas hábiles. Accesos con permisos de Administrador o Producción requieren doble aprobación: el Tech Lead del equipo y el CISO de Nubbix.

## Equipos de Trabajo y Hardware
A cada nuevo integrante se le asigna una MacBook Pro M2/M3 o un Dell XPS de gama alta con 32GB RAM.
La
```

### it_manual.md_2 · Equipos de Trabajo y Hardware
```
Pro M2/M3 o un Dell XPS de gama alta con 32GB RAM.
La renovación de equipos de cómputo se realiza cada 3 años.
En caso de pérdida, robo o daño grave del equipo corporativo, el colaborador debe:
1. Notificar inmediatamente al canal de Slack #it-ops y enviar un email a it@nubbix.com.
2. Presentar la
```

### it_manual.md_3 · Equipos de Trabajo y Hardware
```
#it-ops y enviar un email a it@nubbix.com.
2. Presentar la denuncia policial correspondiente dentro de las 48 horas en caso de robo fuera del domicilio.

## Políticas de Contraseñas y MFA
Todos los colaboradores deben activar Autenticación de Dos Factores (MFA) vía aplicación Google Authenticator o
```

### it_manual.md_4 · Políticas de Contraseñas y MFA
```
de Dos Factores (MFA) vía aplicación Google Authenticator o 1Password en todas las cuentas corporativas.
Las contraseñas de Google Workspace expiran cada 90 días y deben poseer un mínimo de 16 caracteres.
Está estrictamente prohibido compartir credenciales corporativas a través de Slack o correo
```

### it_manual.md_5 · Políticas de Contraseñas y MFA
```
credenciales corporativas a través de Slack o correo electrónico.

## Seguridad de Datos y Backups
Toda la información sensible de clientes debe almacenarse exclusivamente en Google Drive corporativo o en los buckets de AWS autorizados por IT, nunca en discos locales sin cifrar.
Los backups de las
```

### it_manual.md_6 · Seguridad de Datos y Backups
```
IT, nunca en discos locales sin cifrar.
Los backups de las bases de datos productivas se ejecutan de forma automática cada 6 horas y se retienen por 90 días.
El uso de la VPN corporativa es obligatorio al conectarse desde redes Wi-Fi públicas, como aeropuertos, cafés u hoteles.

## Soporte Técnico y
```

### it_manual.md_7 · Seguridad de Datos y Backups
```
como aeropuertos, cafés u hoteles.

## Soporte Técnico y Mesa de Ayuda
Los incidentes técnicos (fallas de hardware, errores de acceso, problemas de conectividad) se reportan por el canal de Slack #it-help o mediante ticket en la mesa de ayuda.
El SLA de primera respuesta es de 2 horas hábiles para
```

### it_manual.md_8 · Soporte Técnico y Mesa de Ayuda
```
El SLA de primera respuesta es de 2 horas hábiles para incidentes críticos y de 24 horas hábiles para consultas generales.
Si el incidente ocurre durante un viaje de trabajo, el colaborador puede solicitar un equipo de reemplazo temporal coordinando con IT y, de corresponder, gestionar el reintegro
```

### it_manual.md_9 · Soporte Técnico y Mesa de Ayuda
```
con IT y, de corresponder, gestionar el reintegro de los gastos asociados con Finance.

## Offboarding y Baja de Colaboradores
Cuando un colaborador deja Nubbix, IT desactiva todos sus accesos (GitHub, AWS, VPN, Google Workspace) dentro de las 24 horas de notificada la baja por People.
El equipo
```

### it_manual.md_10 · Offboarding y Baja de Colaboradores
```
de las 24 horas de notificada la baja por People.
El equipo asignado (MacBook o Dell XPS) debe devolverse a la oficina central o a un punto de retiro coordinado con IT antes del último día hábil.
Las credenciales y tokens de API personales deben rotarse o revocarse como parte del checklist de baja.
```
