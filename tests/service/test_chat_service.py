from collections.abc import Iterator
from typing import Any

from langchain_core.documents import Document
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage
from langchain_core.runnables import RunnableLambda
from langchain_core.tools import tool

from dtos.respuesta_dto import AccionYRespuesta, AnalisisInterno, MetadatosClasificacion, RespuestaLLM
from service.chat_service import (
    CODIGO_ACCION_DERIVAR_A_OPERADOR,
    construir_grafo,
    ejecutar_grafo,
)

_MENSAJE = "Compré una cafetera hace 45 días y dejó de funcionar."
_DOCUMENTO_DE_GARANTIA = Document(page_content="Garantía de 90 días corridos.", metadata={"seccion": "2.1"})


@tool(description="Devuelve siempre la cláusula de garantía.", response_format="content_and_artifact")
def buscar_politica_falsa(consulta: str) -> tuple[str, list[Document]]:
    return "Sección 2.1: garantía de 90 días.", [_DOCUMENTO_DE_GARANTIA]


def _respuesta_valida() -> RespuestaLLM:
    return RespuestaLLM(
        analisis_interno=AnalisisInterno(
            cadena_de_pensamiento="1) Falla a los 45 días. 2) Sección 2.1 cubre 90 días. 3) Reparar.",
            politica_aplicada="Sección 2.1: garantía de 90 días corridos.",
        ),
        metadatos_clasificacion=MetadatosClasificacion(
            categoria="Producto Defectuoso", nivel_urgencia="Baja", necesita_operador_humano=False
        ),
        accion_y_respuesta=AccionYRespuesta(
            codigo_accion_sistema="ACC_REPARAR",
            mensaje_al_cliente="Tu cafetera está dentro de la garantía de 90 días, coordinamos la reparación.",
        ),
    )


def _respuesta_esqueleto() -> RespuestaLLM:
    respuesta = _respuesta_valida()
    respuesta.accion_y_respuesta.mensaje_al_cliente = "..."
    return respuesta


def _salida_estructurada(respuesta: RespuestaLLM | None) -> dict[str, Any]:
    return {
        "raw": AIMessage(content="{}"),
        "parsed": respuesta,
        "parsing_error": None if respuesta else ValueError("JSON inválido"),
    }


class _EstructuradorGuionado:
    def __init__(self, respuestas: list[RespuestaLLM | None]) -> None:
        self._respuestas: Iterator[RespuestaLLM | None] = iter(respuestas)
        self.mensajes_recibidos: list[list[BaseMessage]] = []

    def __call__(self, mensajes: list[BaseMessage]) -> dict[str, Any]:
        self.mensajes_recibidos.append(mensajes)
        return _salida_estructurada(next(self._respuestas))


def _agente_que_busca_una_vez() -> RunnableLambda:
    def responder(mensajes: list[BaseMessage]) -> AIMessage:
        if any(getattr(mensaje, "tool_calls", None) for mensaje in mensajes):
            return AIMessage(content="Aplica la garantía de la Sección 2.1.")
        return AIMessage(
            content="",
            tool_calls=[{"name": "buscar_politica_falsa", "args": {"consulta": "garantía"}, "id": "1"}],
        )

    return RunnableLambda(responder)


def _agente_que_siempre_busca() -> RunnableLambda:
    contador = iter(range(100))
    return RunnableLambda(
        lambda _: AIMessage(
            content="",
            tool_calls=[{"name": "buscar_politica_falsa", "args": {"consulta": "garantía"}, "id": str(next(contador))}],
        )
    )


def _ejecutar(agente: RunnableLambda, estructurador: _EstructuradorGuionado, max_tools: int = 3, max_intentos: int = 2):
    grafo = construir_grafo(
        agente=agente,
        estructurador=RunnableLambda(estructurador),
        herramientas=[buscar_politica_falsa],
        max_iteraciones_tools=max_tools,
        max_intentos_de_generacion=max_intentos,
    )
    return ejecutar_grafo(grafo, _MENSAJE, max_tools, max_intentos)


def test_respuesta_valida_al_primer_intento_termina_sin_reintentos() -> None:
    resultado = _ejecutar(_agente_que_busca_una_vez(), _EstructuradorGuionado([_respuesta_valida()]))

    assert resultado.respuesta == _respuesta_valida()
    assert resultado.intentos_de_generacion == 1
    assert resultado.uso_fallback is False
    assert resultado.errores_de_validacion == []


def test_los_documentos_de_la_tool_quedan_en_el_resultado() -> None:
    resultado = _ejecutar(_agente_que_busca_una_vez(), _EstructuradorGuionado([_respuesta_valida()]))

    assert resultado.documentos == [_DOCUMENTO_DE_GARANTIA]


def test_esqueleto_se_reintenta_y_la_segunda_generacion_valida_gana() -> None:
    estructurador = _EstructuradorGuionado([_respuesta_esqueleto(), _respuesta_valida()])

    resultado = _ejecutar(_agente_que_busca_una_vez(), estructurador)

    assert resultado.respuesta == _respuesta_valida()
    assert resultado.intentos_de_generacion == 2
    assert resultado.uso_fallback is False


def test_el_reintento_le_pasa_los_errores_al_estructurador() -> None:
    estructurador = _EstructuradorGuionado([_respuesta_esqueleto(), _respuesta_valida()])

    _ejecutar(_agente_que_busca_una_vez(), estructurador)

    pedido_de_correccion = estructurador.mensajes_recibidos[1][-1]
    assert isinstance(pedido_de_correccion, HumanMessage)
    assert "mensaje_al_cliente" in str(pedido_de_correccion.content)


def test_el_reintento_no_acumula_pedidos_de_correccion_en_la_conversacion() -> None:
    estructurador = _EstructuradorGuionado([_respuesta_esqueleto(), _respuesta_esqueleto(), _respuesta_valida()])

    _ejecutar(_agente_que_busca_una_vez(), estructurador, max_intentos=3)

    cantidad_de_mensajes = [len(mensajes) for mensajes in estructurador.mensajes_recibidos]
    assert cantidad_de_mensajes[1] == cantidad_de_mensajes[2]


def test_error_de_parseo_entra_al_reintento() -> None:
    resultado = _ejecutar(_agente_que_busca_una_vez(), _EstructuradorGuionado([None, _respuesta_valida()]))

    assert resultado.respuesta == _respuesta_valida()
    assert resultado.intentos_de_generacion == 2


def test_agotar_los_intentos_deriva_a_operador() -> None:
    estructurador = _EstructuradorGuionado([_respuesta_esqueleto(), _respuesta_esqueleto()])

    resultado = _ejecutar(_agente_que_busca_una_vez(), estructurador)

    assert resultado.uso_fallback is True
    assert resultado.respuesta.metadatos_clasificacion.necesita_operador_humano is True
    assert resultado.respuesta.accion_y_respuesta.codigo_accion_sistema == CODIGO_ACCION_DERIVAR_A_OPERADOR
    assert resultado.intentos_de_generacion == 2
    assert resultado.errores_de_validacion != []


def test_el_agente_no_supera_el_maximo_de_rondas_de_tools() -> None:
    resultado = _ejecutar(_agente_que_siempre_busca(), _EstructuradorGuionado([_respuesta_valida()]), max_tools=2)

    assert len(resultado.documentos) == 2
    assert resultado.uso_fallback is False


def test_el_peor_camino_termina_en_fallback_sin_cortar_por_recursion_limit() -> None:
    estructurador = _EstructuradorGuionado([_respuesta_esqueleto()] * 3)

    resultado = _ejecutar(_agente_que_siempre_busca(), estructurador, max_tools=3, max_intentos=3)

    assert resultado.uso_fallback is True
    assert resultado.intentos_de_generacion == 3
