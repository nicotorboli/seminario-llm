import pytest
from langchain_core.documents import Document

from dtos.respuesta_dto import AccionYRespuesta, AnalisisInterno, MetadatosClasificacion, RespuestaLLM
from service.validacion_respuesta_service import es_placeholder, secciones_recuperadas, validar_respuesta

_DOCUMENTOS_DE_GARANTIA = [
    Document(page_content="Garantía de 90 días corridos.", metadata={"seccion": "2.1"}),
    Document(page_content="Exclusiones de la garantía.", metadata={"seccion": "2.2"}),
]


def _respuesta(
    cadena_de_pensamiento: str = "1) El cliente reporta una falla. 2) Aplica la garantía. 3) Reparar.",
    politica_aplicada: str = "Sección 2.1: garantía de 90 días corridos.",
    categoria: str = "Producto Defectuoso",
    nivel_urgencia: str = "Baja",
    necesita_operador_humano: bool = False,
    codigo_accion_sistema: str = "ACC_REPARAR",
    mensaje_al_cliente: str = "Tu cafetera está dentro de la garantía de 90 días, coordinamos la reparación.",
) -> RespuestaLLM:
    return RespuestaLLM(
        analisis_interno=AnalisisInterno(
            cadena_de_pensamiento=cadena_de_pensamiento, politica_aplicada=politica_aplicada
        ),
        metadatos_clasificacion=MetadatosClasificacion(
            categoria=categoria,
            nivel_urgencia=nivel_urgencia,
            necesita_operador_humano=necesita_operador_humano,
        ),
        accion_y_respuesta=AccionYRespuesta(
            codigo_accion_sistema=codigo_accion_sistema, mensaje_al_cliente=mensaje_al_cliente
        ),
    )


def test_respuesta_completa_y_respaldada_no_tiene_errores() -> None:
    assert validar_respuesta(_respuesta(), _DOCUMENTOS_DE_GARANTIA) == []


@pytest.mark.parametrize("valor", ["", "   ", "...", "…", "<...>", "N/A", "string"])
def test_es_placeholder_detecta_valores_vacios_o_de_relleno(valor: str) -> None:
    assert es_placeholder(valor)


def test_es_placeholder_no_marca_texto_real() -> None:
    assert not es_placeholder("Reparación")


def test_mensaje_al_cliente_placeholder_es_un_error() -> None:
    errores = validar_respuesta(_respuesta(mensaje_al_cliente="..."), _DOCUMENTOS_DE_GARANTIA)

    assert any("mensaje_al_cliente" in error and "placeholder" in error for error in errores)


def test_codigo_accion_vacio_es_un_error() -> None:
    errores = validar_respuesta(_respuesta(codigo_accion_sistema=""), _DOCUMENTOS_DE_GARANTIA)

    assert any("codigo_accion_sistema" in error for error in errores)


def test_mensaje_al_cliente_demasiado_corto_es_un_error() -> None:
    errores = validar_respuesta(_respuesta(mensaje_al_cliente="Ok, lo vemos."), _DOCUMENTOS_DE_GARANTIA)

    assert any("mensaje_al_cliente" in error and "mínimo" in error for error in errores)


def test_cadena_de_pensamiento_demasiado_corta_es_un_error() -> None:
    errores = validar_respuesta(_respuesta(cadena_de_pensamiento="Aplica."), _DOCUMENTOS_DE_GARANTIA)

    assert any("cadena_de_pensamiento" in error and "mínimo" in error for error in errores)


def test_categoria_fuera_del_conjunto_es_un_error() -> None:
    errores = validar_respuesta(_respuesta(categoria="Garantía"), _DOCUMENTOS_DE_GARANTIA)

    assert any("'categoria'" in error for error in errores)


def test_nivel_de_urgencia_fuera_del_conjunto_es_un_error() -> None:
    errores = validar_respuesta(_respuesta(nivel_urgencia="Media"), _DOCUMENTOS_DE_GARANTIA)

    assert any("'nivel_urgencia'" in error for error in errores)


def test_sin_politicas_recuperadas_exige_operador_humano() -> None:
    errores = validar_respuesta(_respuesta(), [])

    assert any("necesita_operador_humano" in error for error in errores)


def test_sin_politicas_recuperadas_y_escalado_no_tiene_errores() -> None:
    respuesta = _respuesta(necesita_operador_humano=True, politica_aplicada="No se recuperó ninguna política.")

    assert validar_respuesta(respuesta, []) == []


def test_citar_una_seccion_no_recuperada_es_un_error() -> None:
    errores = validar_respuesta(
        _respuesta(politica_aplicada="Sección 2.1 y Sección 3.1."), _DOCUMENTOS_DE_GARANTIA
    )

    assert any("3.1" in error and "no se recuperaron" in error for error in errores)


def test_no_citar_ninguna_seccion_recuperada_es_un_error() -> None:
    errores = validar_respuesta(
        _respuesta(politica_aplicada="Aplica la garantía de fábrica."), _DOCUMENTOS_DE_GARANTIA
    )

    assert any("no cita ninguna sección" in error for error in errores)


def test_caso_escalado_no_exige_citar_seccion() -> None:
    respuesta = _respuesta(necesita_operador_humano=True, politica_aplicada="El manual no cubre el cobro duplicado.")

    assert validar_respuesta(respuesta, _DOCUMENTOS_DE_GARANTIA) == []


def test_secciones_recuperadas_ignora_documentos_sin_seccion() -> None:
    documentos = [*_DOCUMENTOS_DE_GARANTIA, Document(page_content="Sin metadata.", metadata={})]

    assert secciones_recuperadas(documentos) == {"2.1", "2.2"}
