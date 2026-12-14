import logging
from typing import Annotated, Any, TypedDict

from langchain_core.documents import Document
from langchain_core.language_models import LanguageModelInput
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_core.runnables import Runnable
from langchain_core.tools import BaseTool
from langgraph.graph import END, StateGraph
from langgraph.graph.message import add_messages
from langgraph.graph.state import CompiledStateGraph
from langgraph.prebuilt import ToolNode

from dtos.respuesta_dto import AccionYRespuesta, AnalisisInterno, MetadatosClasificacion, RespuestaLLM
from dtos.resultado_procesamiento_dto import ResultadoProcesamiento
from integracion.modelos_integracion import crear_modelo_del_agente
from integracion.upstash_integracion import buscar_politica
from prompts import SYSTEM_PROMPT
from service.validacion_respuesta_service import validar_respuesta
from settings import MAX_INTENTOS_VALIDACION, MAX_ITERACIONES_TOOLS

logger = logging.getLogger(__name__)

CODIGO_ACCION_DERIVAR_A_OPERADOR = "ACC_DERIVAR_OPERADOR"
_MENSAJE_DE_DERIVACION = (
    "Recibimos tu consulta. Para darte una respuesta precisa, un operador de nuestro equipo va a "
    "revisar tu caso y se va a comunicar con vos a la brevedad."
)
_PEDIDO_DE_RESPUESTA_FINAL = (
    "Generá ahora la respuesta final completa en el formato JSON indicado, usando solo las políticas "
    "recuperadas en esta conversación."
)


class EstadoChat(TypedDict):
    messages: Annotated[list[BaseMessage], add_messages]
    iteraciones_tools: int
    intentos_de_generacion: int
    salida_cruda: str
    respuesta: RespuestaLLM | None
    errores_de_validacion: list[str]
    uso_fallback: bool


def procesar_mensaje(mensaje_usuario: str, temperature: float = 0.0) -> dict:
    return procesar_mensaje_con_detalle(mensaje_usuario, temperature).respuesta.model_dump()


def procesar_mensaje_con_detalle(mensaje_usuario: str, temperature: float = 0.0) -> ResultadoProcesamiento:
    modelo = crear_modelo_del_agente(temperature)
    grafo = construir_grafo(
        agente=modelo.bind_tools([buscar_politica]),
        estructurador=modelo.with_structured_output(RespuestaLLM, include_raw=True),
        herramientas=[buscar_politica],
        max_iteraciones_tools=MAX_ITERACIONES_TOOLS,
        max_intentos_de_generacion=MAX_INTENTOS_VALIDACION,
    )
    return ejecutar_grafo(grafo, mensaje_usuario, MAX_ITERACIONES_TOOLS, MAX_INTENTOS_VALIDACION)


def ejecutar_grafo(
    grafo: CompiledStateGraph,
    mensaje_usuario: str,
    max_iteraciones_tools: int,
    max_intentos_de_generacion: int,
) -> ResultadoProcesamiento:
    estado_final = grafo.invoke(
        _estado_inicial(mensaje_usuario),
        config={"recursion_limit": limite_de_pasos(max_iteraciones_tools, max_intentos_de_generacion)},
    )
    respuesta = estado_final["respuesta"]
    if respuesta is None:
        raise RuntimeError("El grafo terminó sin respuesta ni fallback")
    return ResultadoProcesamiento(
        respuesta=respuesta,
        documentos=documentos_recuperados(estado_final["messages"]),
        intentos_de_generacion=estado_final["intentos_de_generacion"],
        uso_fallback=estado_final["uso_fallback"],
        errores_de_validacion=estado_final["errores_de_validacion"],
    )


def construir_grafo(
    agente: Runnable[LanguageModelInput, BaseMessage],
    estructurador: Runnable[LanguageModelInput, Any],
    herramientas: list[BaseTool],
    max_iteraciones_tools: int,
    max_intentos_de_generacion: int,
) -> CompiledStateGraph:
    nodo_de_herramientas = ToolNode(herramientas)

    def nodo_agente(state: EstadoChat) -> dict:
        return {"messages": [agente.invoke(state["messages"])]}

    def nodo_tools(state: EstadoChat) -> dict:
        resultado = nodo_de_herramientas.invoke(state)
        return {"messages": resultado["messages"], "iteraciones_tools": state["iteraciones_tools"] + 1}

    def nodo_estructurar(state: EstadoChat) -> dict:
        mensajes = mensajes_para_estructurar(state)
        salida = estructurador.invoke(mensajes)
        intentos = state["intentos_de_generacion"] + 1
        if salida["parsed"] is None:
            return {
                "intentos_de_generacion": intentos,
                "respuesta": None,
                "salida_cruda": _contenido_crudo(salida["raw"]),
                "errores_de_validacion": [f"La salida no cumple el esquema JSON: {salida['parsing_error']}"],
            }
        return {"intentos_de_generacion": intentos, "respuesta": salida["parsed"], "salida_cruda": ""}

    def nodo_validar(state: EstadoChat) -> dict:
        if state["respuesta"] is None:
            return {}
        documentos = documentos_recuperados(state["messages"])
        return {"errores_de_validacion": validar_respuesta(state["respuesta"], documentos)}

    def nodo_fallback(state: EstadoChat) -> dict:
        logger.warning(
            "Fallback a operador tras %d intentos de generación: %s",
            state["intentos_de_generacion"],
            state["errores_de_validacion"],
        )
        return {"respuesta": respuesta_de_derivacion(), "uso_fallback": True}

    def despues_del_agente(state: EstadoChat) -> str:
        pidio_herramientas = bool(getattr(state["messages"][-1], "tool_calls", None))
        if pidio_herramientas and state["iteraciones_tools"] < max_iteraciones_tools:
            return "tools"
        return "estructurar"

    def despues_de_validar(state: EstadoChat) -> str:
        if not state["errores_de_validacion"]:
            return END
        if state["intentos_de_generacion"] < max_intentos_de_generacion:
            return "estructurar"
        return "fallback"

    grafo = StateGraph(EstadoChat)
    grafo.add_node("agente", nodo_agente)
    grafo.add_node("tools", nodo_tools)
    grafo.add_node("estructurar", nodo_estructurar)
    grafo.add_node("validar", nodo_validar)
    grafo.add_node("fallback", nodo_fallback)
    grafo.set_entry_point("agente")
    grafo.add_conditional_edges("agente", despues_del_agente, {"tools": "tools", "estructurar": "estructurar"})
    grafo.add_edge("tools", "agente")
    grafo.add_edge("estructurar", "validar")
    grafo.add_conditional_edges(
        "validar", despues_de_validar, {END: END, "estructurar": "estructurar", "fallback": "fallback"}
    )
    grafo.add_edge("fallback", END)
    return grafo.compile()


def limite_de_pasos(max_iteraciones_tools: int, max_intentos_de_generacion: int) -> int:
    pasos_de_busqueda = 2 * max_iteraciones_tools + 1
    pasos_de_generacion = 2 * max_intentos_de_generacion
    paso_de_fallback = 1
    margen_porque_langgraph_corta_al_igualar = 1
    return pasos_de_busqueda + pasos_de_generacion + paso_de_fallback + margen_porque_langgraph_corta_al_igualar


def mensajes_para_estructurar(state: EstadoChat) -> list[BaseMessage]:
    mensajes = _sin_tool_calls_pendientes(state["messages"])
    if not state["errores_de_validacion"]:
        return [*mensajes, HumanMessage(_PEDIDO_DE_RESPUESTA_FINAL)]
    return [*mensajes, HumanMessage(_pedido_de_correccion(state))]


def documentos_recuperados(mensajes: list[BaseMessage]) -> list[Document]:
    return [
        documento
        for mensaje in mensajes
        if isinstance(mensaje, ToolMessage)
        for documento in (mensaje.artifact or [])
    ]


def respuesta_de_derivacion() -> RespuestaLLM:
    return RespuestaLLM(
        analisis_interno=AnalisisInterno(
            cadena_de_pensamiento="No se pudo generar una respuesta válida de forma automática.",
            politica_aplicada="Derivación a operador humano por falla de generación.",
        ),
        metadatos_clasificacion=MetadatosClasificacion(
            categoria="Sin Categoría", nivel_urgencia="Baja", necesita_operador_humano=True
        ),
        accion_y_respuesta=AccionYRespuesta(
            codigo_accion_sistema=CODIGO_ACCION_DERIVAR_A_OPERADOR, mensaje_al_cliente=_MENSAJE_DE_DERIVACION
        ),
    )


def _estado_inicial(mensaje_usuario: str) -> EstadoChat:
    return {
        "messages": [SystemMessage(SYSTEM_PROMPT), HumanMessage(mensaje_usuario)],
        "iteraciones_tools": 0,
        "intentos_de_generacion": 0,
        "salida_cruda": "",
        "respuesta": None,
        "errores_de_validacion": [],
        "uso_fallback": False,
    }


def _sin_tool_calls_pendientes(mensajes: list[BaseMessage]) -> list[BaseMessage]:
    ultimo = mensajes[-1]
    if isinstance(ultimo, AIMessage) and ultimo.tool_calls:
        return mensajes[:-1]
    return mensajes


def _pedido_de_correccion(state: EstadoChat) -> str:
    respuesta_anterior = (
        state["respuesta"].model_dump_json() if state["respuesta"] is not None else state["salida_cruda"]
    )
    errores = "\n".join(f"- {error}" for error in state["errores_de_validacion"])
    return (
        "Tu respuesta anterior no pasó la validación y no se le puede enviar al cliente.\n"
        f"Respuesta anterior:\n{respuesta_anterior}\n"
        f"Errores:\n{errores}\n"
        "Generá de nuevo la respuesta completa corrigiendo esos errores, usando solo las políticas "
        "recuperadas en esta conversación."
    )


def _contenido_crudo(mensaje: BaseMessage | None) -> str:
    if mensaje is None:
        return ""
    return str(mensaje.content)

