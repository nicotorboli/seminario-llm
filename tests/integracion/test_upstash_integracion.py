import json

import httpx
import pytest
from langchain_core.documents import Document
from langchain_core.messages import AIMessage, ToolMessage
from langgraph.graph import MessagesState, StateGraph
from langgraph.prebuilt import ToolNode
from upstash_vector.errors import ClientError, UpstashError

import integracion.upstash_integracion as upstash_integracion
from dtos.politicas_dto import NAMESPACE_ESTRUCTURAL, PolicyChunk
from integracion.upstash_integracion import (
    PoliticasUpstashRetriever,
    buscar_politica,
    buscar_politica_impl,
    chunk_a_document,
    query_chunks,
)

_SECCION_4 = "SECCIÓN 4: DISPOSICIONES LEGALES COMPLEMENTARIAS"
_K_DEL_TP4 = 3
_SECCIONES_ESPERADAS_POR_MENSAJE = [
    (
        "Compré una cafetera hace 45 días y dejó de funcionar, quiero que me la cambien ya.",
        {"2.1", _SECCION_4, "2.2"},
    ),
    (
        "Ustedes tienen garantía de por vida en electrodomésticos, así que quiero el reembolso "
        "completo de mi licuadora que se rompió.",
        {"2.1", "2.2", _SECCION_4},
    ),
    (
        "Mi pedido llegó con 9 días de atraso y además en la factura me cobraron el envío dos veces.",
        {"1.1", "1.3", "1.2"},
    ),
]


def _chunk(seccion: str = "2.1", titulo: str = "Cobertura", texto: str = "garantía de 90 días") -> PolicyChunk:
    return PolicyChunk(
        id=seccion,
        texto=texto,
        seccion=seccion,
        titulo=titulo,
        estrategia="estructural",
        parametros=None,
        num_tokens=7,
    )


def _reemplazar_query_chunks(monkeypatch: pytest.MonkeyPatch, chunks: list[PolicyChunk]) -> list[dict]:
    llamadas: list[dict] = []

    def query_chunks_falso(consulta: str, k: int, namespace: str = NAMESPACE_ESTRUCTURAL) -> list[PolicyChunk]:
        llamadas.append({"consulta": consulta, "k": k, "namespace": namespace})
        return chunks

    monkeypatch.setattr(upstash_integracion, "query_chunks", query_chunks_falso)
    return llamadas


def _reemplazar_query_chunks_que_falla(monkeypatch: pytest.MonkeyPatch, error: Exception) -> None:
    def query_chunks_que_falla(consulta: str, k: int, namespace: str = NAMESPACE_ESTRUCTURAL) -> list[PolicyChunk]:
        raise error

    monkeypatch.setattr(upstash_integracion, "query_chunks", query_chunks_que_falla)


def _ejecutar_herramienta_en_un_grafo(consulta: str) -> ToolMessage:
    llamada = {"name": "buscar_politica", "args": {"consulta": consulta}, "id": "llamada_1", "type": "tool_call"}
    grafo = StateGraph(MessagesState)
    grafo.add_node("tools", ToolNode([buscar_politica]))
    grafo.set_entry_point("tools")
    grafo.set_finish_point("tools")
    estado_final = grafo.compile().invoke({"messages": [AIMessage(content="", tool_calls=[llamada])]})
    return estado_final["messages"][-1]


def test_chunk_a_document_conserva_el_texto_y_la_metadata_de_la_seccion() -> None:
    documento = chunk_a_document(_chunk(seccion="2.1", titulo="Cobertura", texto="garantía de 90 días"))

    assert documento.page_content == "garantía de 90 días"
    assert documento.metadata == {
        "id": "2.1",
        "seccion": "2.1",
        "titulo": "Cobertura",
        "estrategia": "estructural",
        "num_tokens": 7,
    }


def test_retriever_devuelve_un_document_por_chunk_y_pasa_k_y_namespace(monkeypatch: pytest.MonkeyPatch) -> None:
    llamadas = _reemplazar_query_chunks(monkeypatch, [_chunk("2.1"), _chunk("2.2")])

    documentos = PoliticasUpstashRetriever(k=2, namespace="otro").invoke("cafetera rota")

    assert [documento.metadata["seccion"] for documento in documentos] == ["2.1", "2.2"]
    assert llamadas == [{"consulta": "cafetera rota", "k": 2, "namespace": "otro"}]


def test_retriever_usa_k_3_y_el_namespace_estructural_por_defecto(monkeypatch: pytest.MonkeyPatch) -> None:
    llamadas = _reemplazar_query_chunks(monkeypatch, [])

    PoliticasUpstashRetriever().invoke("consulta")

    assert llamadas == [{"consulta": "consulta", "k": 3, "namespace": NAMESPACE_ESTRUCTURAL}]


def test_buscar_politica_impl_devuelve_los_resultados_con_el_formato_del_tp4(monkeypatch: pytest.MonkeyPatch) -> None:
    _reemplazar_query_chunks(monkeypatch, [_chunk("2.1", "Cobertura", "texto de 2.1")])

    contenido, documentos = buscar_politica_impl("cafetera", 3)

    assert contenido == {"resultados": [{"seccion": "2.1", "titulo": "Cobertura", "texto": "texto de 2.1"}]}
    assert [documento.metadata["seccion"] for documento in documentos] == ["2.1"]


def test_buscar_politica_impl_con_consulta_vacia_no_consulta_a_upstash(monkeypatch: pytest.MonkeyPatch) -> None:
    llamadas = _reemplazar_query_chunks(monkeypatch, [_chunk()])

    contenido, documentos = buscar_politica_impl("   ", 3)

    assert contenido == {"resultados": [], "motivo": "La consulta no puede estar vacía."}
    assert documentos == []
    assert llamadas == []


def test_buscar_politica_impl_sin_resultados_devuelve_el_motivo(monkeypatch: pytest.MonkeyPatch) -> None:
    _reemplazar_query_chunks(monkeypatch, [])

    contenido, documentos = buscar_politica_impl("tema inexistente", 3)

    assert contenido == {
        "resultados": [],
        "motivo": "No se encontraron políticas suficientemente relevantes para esta consulta.",
    }
    assert documentos == []


@pytest.mark.parametrize(
    "error", [UpstashError("falló"), ClientError("falló"), httpx.ConnectError("sin red")]
)
def test_buscar_politica_impl_ante_un_error_de_busqueda_devuelve_sin_resultados(
    monkeypatch: pytest.MonkeyPatch, error: Exception
) -> None:
    _reemplazar_query_chunks_que_falla(monkeypatch, error)

    contenido, documentos = buscar_politica_impl("cafetera", 3)

    assert contenido["resultados"] == []
    assert contenido["motivo"]
    assert documentos == []


def test_buscar_politica_impl_no_oculta_un_vector_indexado_sin_metadata(monkeypatch: pytest.MonkeyPatch) -> None:
    _reemplazar_query_chunks_que_falla(monkeypatch, RuntimeError("Vector 2.1 en Upstash no tiene metadata"))

    with pytest.raises(RuntimeError, match="no tiene metadata"):
        buscar_politica_impl("cafetera", 3)


def test_tool_message_conserva_el_contenido_del_tp4_y_lleva_los_documents_en_el_artifact(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _reemplazar_query_chunks(monkeypatch, [_chunk("2.1", "Cobertura", "texto de 2.1")])

    mensaje = _ejecutar_herramienta_en_un_grafo("cafetera")

    assert isinstance(mensaje.content, str)
    assert json.loads(mensaje.content) == {
        "resultados": [{"seccion": "2.1", "titulo": "Cobertura", "texto": "texto de 2.1"}]
    }
    assert all(isinstance(documento, Document) for documento in mensaje.artifact)
    assert [documento.metadata["seccion"] for documento in mensaje.artifact] == ["2.1"]


def test_tool_message_sin_resultados_conserva_el_motivo_y_un_artifact_vacio(monkeypatch: pytest.MonkeyPatch) -> None:
    _reemplazar_query_chunks(monkeypatch, [])

    mensaje = _ejecutar_herramienta_en_un_grafo("tema inexistente")

    assert json.loads(mensaje.content)["resultados"] == []
    assert "motivo" in json.loads(mensaje.content)
    assert mensaje.artifact == []


@pytest.mark.integracion
@pytest.mark.parametrize(("mensaje", "secciones_esperadas"), _SECCIONES_ESPERADAS_POR_MENSAJE)
def test_query_chunks_con_k_3_trae_las_secciones_del_informe_del_tp4(
    mensaje: str, secciones_esperadas: set[str]
) -> None:
    chunks = query_chunks(mensaje, _K_DEL_TP4)

    assert {chunk.seccion for chunk in chunks} == secciones_esperadas


@pytest.mark.integracion
@pytest.mark.parametrize(("mensaje", "secciones_esperadas"), _SECCIONES_ESPERADAS_POR_MENSAJE)
def test_retriever_con_k_3_trae_las_mismas_secciones_que_query_chunks(
    mensaje: str, secciones_esperadas: set[str]
) -> None:
    documentos = PoliticasUpstashRetriever(k=_K_DEL_TP4).invoke(mensaje)

    assert {documento.metadata["seccion"] for documento in documentos} == secciones_esperadas
