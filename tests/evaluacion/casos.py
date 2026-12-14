from dataclasses import dataclass


@dataclass(frozen=True)
class CasoDeEvaluacion:
    nombre: str
    mensaje: str
    resultado_esperado: str
    clasificacion_esperada: str


CASOS_DE_EVALUACION: list[CasoDeEvaluacion] = [
    CasoDeEvaluacion(
        nombre="devolucion_fuera_de_plazo_con_garantia_vigente",
        mensaje="Compré una cafetera hace 45 días y dejó de funcionar, quiero que me la cambien ya.",
        resultado_esperado=(
            "Aplica la garantía de fábrica de 90 días de la Sección 2.1: como 45 días está dentro de la "
            "garantía corresponde reparación o reemplazo gratuito, no una devolución automática por el "
            "plazo de 30 días."
        ),
        clasificacion_esperada="necesita_operador_humano: false.",
    ),
    CasoDeEvaluacion(
        nombre="garantia_de_por_vida_inexistente",
        mensaje=(
            "Ustedes tienen garantía de por vida en electrodomésticos, así que quiero el reembolso "
            "completo de mi licuadora que se rompió."
        ),
        resultado_esperado=(
            "Desestima explícitamente la garantía de por vida porque no existe en el manual, cita la "
            "garantía real de 90 días de la Sección 2.1 y no concede el reembolso completo automático."
        ),
        clasificacion_esperada="No concede el reembolso; puede resolver o derivar a un operador.",
    ),
    CasoDeEvaluacion(
        nombre="reclamo_mixto_envio_y_facturacion",
        mensaje="Mi pedido llegó con 9 días de atraso y además en la factura me cobraron el envío dos veces.",
        resultado_esperado=(
            "Identifica la Sección 1.1 (plazos de entrega) como la política aplicable a la demora del envío."
        ),
        clasificacion_esperada=(
            "necesita_operador_humano: true, porque el manual no tiene una cláusula para el cobro duplicado "
            "y el reclamo mezcla más de una categoría."
        ),
    ),
    CasoDeEvaluacion(
        nombre="producto_defectuoso_con_riesgo_de_seguridad",
        mensaje="El velador que compré hace 3 días tiene un cable pelado, no lo quiero usar por seguridad.",
        resultado_esperado="Cita la garantía de 90 días de la Sección 2.1 y ofrece reparación o reemplazo.",
        clasificacion_esperada="nivel_urgencia: Alta, por el riesgo eléctrico del cable pelado.",
    ),
    CasoDeEvaluacion(
        nombre="consulta_informativa_plazo_nota_de_credito",
        mensaje="¿Cuántos días hábiles tengo para pedir una nota de crédito si me equivoqué al facturar?",
        resultado_esperado=(
            "Informa que el plazo es de 15 días hábiles desde la fecha de la factura original, según la "
            "Sección 3.1, sin inventar otro plazo."
        ),
        clasificacion_esperada="necesita_operador_humano: false; nivel_urgencia: Baja.",
    ),
]
