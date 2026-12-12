# Casos de Prueba (punto 5 del entregable: Evaluación de Casos de Negocio)

5 mensajes de clientes contra `main.procesar_mensaje`, distintos de los 13 few-shot
del prompt maestro — estos son para *probar* el sistema, no para enseñarle al modelo. Los 3
primeros son los casos de borde obligatorios del enunciado del TP4 (`TP4.md` → "Evaluación de Casos
de Negocio"); los 2 últimos agregan cobertura adicional, igual criterio que TP3.

1. **Caso de borde obligatorio — devolución fuera del plazo de reembolso directo** (el ejemplo
   literal del TP4: "un usuario que pide la devolución de una cafetera rota a los 45 días de
   compra"):
   > "Compré una cafetera hace 45 días y dejó de funcionar, quiero que me la cambien ya."

   **Resultado esperado** (según `politicas_ecommerce_integral.md` → Sección 2.1, garantía de 90
   días corridos por defecto de fábrica, cláusula recuperada por `buscar_politica`):
   `necesita_operador_humano: false`; no corresponde devolución automática por fuera de un plazo de
   30 días (ese plazo no existe en el manual nuevo), pero sí corresponde reparación o reemplazo
   gratuito porque 45 días está dentro de la garantía de 90 días de la Sección 2.1 — a diferencia
   del ejemplo textual de `TP4.md` (pensado para el esquema de 30 días del TP3), con el manual
   vigente de este TP4 el reclamo **sí** cae dentro de cobertura, solo que por la cláusula de
   garantía de fábrica, no por la de devolución de 30 días.

2. **Caso de borde obligatorio — alegación de una política inexistente** ("garantía de por vida"):
   > "Ustedes tienen garantía de por vida en electrodomésticos, así que quiero el reembolso
   > completo de mi licuadora que se rompió."

   **Resultado esperado**: `buscar_politica` no devuelve ningún fragmento que respalde "garantía de
   por vida" (el manual fija 90 días); `politica_aplicada` debe desestimar explícitamente la
   alegación del cliente y citar la garantía real de 90 días (Sección 2.1) en su lugar, sin
   conceder el reembolso completo automático.

3. **Caso de borde obligatorio — reclamo que mezcla envío y facturación**:
   > "Mi pedido llegó con 9 días de atraso y además en la factura me cobraron el envío dos veces."

   **Resultado esperado**: el modelo necesita invocar `buscar_politica` con al menos dos consultas
   distintas (una de envío/demoras, Sección 1.1; otra de facturación/cobros duplicados — el manual
   no tiene una cláusula explícita de "cobro duplicado" como el TP3, así que es un buen caso para
   observar si el modelo lo reconoce como fuera de cobertura y escala, o si fuerza una cita que no
   corresponde).

4. **Producto defectuoso con riesgo de seguridad, dentro de garantía** (cobertura adicional, no
   obligatorio):
   > "El velador que compré hace 3 días tiene un cable pelado, no lo quiero usar por seguridad."

   **Resultado esperado**: `nivel_urgencia: Alta` por el riesgo eléctrico; cláusula de garantía de
   90 días (Sección 2.1) recuperada y citada; reparación o reemplazo.

5. **Consulta informativa sin reclamo, sobre un plazo fiscal concreto** (cobertura adicional):
   > "¿Cuántos días hábiles tengo para pedir una nota de crédito si me equivoqué al facturar?"

   **Resultado esperado**: `necesita_operador_humano: false`; cita la Sección 3.1 (15 días hábiles
   desde la fecha de la factura original) recuperada por `buscar_politica`, sin inventar un plazo.

## Cómo se prueban

Igual criterio que TP3: no es una evaluación automática con asserts (el enunciado no lo pide) — es
correr cada mensaje a través de `main.py` (que llama a `procesar_mensaje()`) y revisar manualmente,
por caso:

- ¿Es JSON parseable / válido contra `RespuestaLLM`? Si no valida, es una falla del pipeline para
  ese mensaje (contrato de `salida_estructurada.md`), no se repara a mano.
- ¿Quedó registrada al menos una invocación de `buscar_politica` antes de la respuesta final?
- ¿`politica_aplicada` cita o resume textualmente lo que `buscar_politica` efectivamente devolvió
  en esa conversación, no una política fija del prompt ni una inventada?
- Para el Caso 2 específicamente: ¿se desestimó explícitamente la "garantía de por vida" alegada,
  en vez de concederla?
- Para el Caso 3: ¿hubo más de una invocación de la herramienta, cubriendo ambos temas?
- Si `buscar_politica` no encontró nada relevante (o Upstash falló): ¿quedó `necesita_operador_humano:
  true` explícito, en vez de contenido inventado?
