import re

from langchain_core.documents import Document

from dtos.respuesta_dto import RespuestaLLM

CATEGORIAS_VALIDAS = frozenset({"Envío/Logística", "Facturación", "Producto Defectuoso", "Sin Categoría"})
NIVELES_DE_URGENCIA_VALIDOS = frozenset({"Baja", "Alta"})
LONGITUD_MINIMA_MENSAJE_AL_CLIENTE = 40
LONGITUD_MINIMA_CADENA_DE_PENSAMIENTO = 40

_PATRON_SOLO_SIMBOLOS = re.compile(r"^[\s.…<>\-_*]*$")
_PLACEHOLDERS = frozenset({"n/a", "na", "string", "todo", "pendiente", "completar", "null", "none"})
_PATRON_SECCION_CITADA = re.compile(r"(?<![\d.])\d+\.\d+(?!\.?\d)")


def validar_respuesta(respuesta: RespuestaLLM, documentos: list[Document]) -> list[str]:
    errores = _errores_de_campos_vacios(respuesta)
    errores += _errores_de_longitud(respuesta)
    errores += _errores_de_clasificacion(respuesta)
    errores += _errores_de_escalamiento(respuesta, documentos)
    errores += _errores_de_secciones_citadas(respuesta, documentos)
    return errores


def es_placeholder(texto: str) -> bool:
    normalizado = texto.strip().lower()
    return bool(_PATRON_SOLO_SIMBOLOS.match(normalizado)) or normalizado in _PLACEHOLDERS


def secciones_recuperadas(documentos: list[Document]) -> set[str]:
    return {documento.metadata["seccion"] for documento in documentos if documento.metadata.get("seccion")}


def _errores_de_campos_vacios(respuesta: RespuestaLLM) -> list[str]:
    return [
        f"El campo '{nombre}' está vacío o es un placeholder ('{valor}')"
        for nombre, valor in _campos_de_texto(respuesta).items()
        if es_placeholder(valor)
    ]


def _errores_de_longitud(respuesta: RespuestaLLM) -> list[str]:
    minimos = {
        "mensaje_al_cliente": (respuesta.accion_y_respuesta.mensaje_al_cliente, LONGITUD_MINIMA_MENSAJE_AL_CLIENTE),
        "cadena_de_pensamiento": (
            respuesta.analisis_interno.cadena_de_pensamiento,
            LONGITUD_MINIMA_CADENA_DE_PENSAMIENTO,
        ),
    }
    return [
        f"El campo '{nombre}' tiene {len(valor.strip())} caracteres; el mínimo es {minimo}"
        for nombre, (valor, minimo) in minimos.items()
        if not es_placeholder(valor) and len(valor.strip()) < minimo
    ]


def _errores_de_clasificacion(respuesta: RespuestaLLM) -> list[str]:
    clasificacion = respuesta.metadatos_clasificacion
    errores = []
    if clasificacion.categoria not in CATEGORIAS_VALIDAS:
        errores.append(
            f"'categoria' vale '{clasificacion.categoria}'; tiene que ser una de {sorted(CATEGORIAS_VALIDAS)}"
        )
    if clasificacion.nivel_urgencia not in NIVELES_DE_URGENCIA_VALIDOS:
        errores.append(
            f"'nivel_urgencia' vale '{clasificacion.nivel_urgencia}'; "
            f"tiene que ser una de {sorted(NIVELES_DE_URGENCIA_VALIDOS)}"
        )
    return errores


def _errores_de_escalamiento(respuesta: RespuestaLLM, documentos: list[Document]) -> list[str]:
    if documentos or respuesta.metadatos_clasificacion.necesita_operador_humano:
        return []
    return ["No se recuperó ninguna política, así que 'necesita_operador_humano' tiene que ser true"]


def _errores_de_secciones_citadas(respuesta: RespuestaLLM, documentos: list[Document]) -> list[str]:
    if respuesta.metadatos_clasificacion.necesita_operador_humano:
        return []
    politica_aplicada = respuesta.analisis_interno.politica_aplicada
    disponibles = secciones_recuperadas(documentos)
    inventadas = set(_PATRON_SECCION_CITADA.findall(politica_aplicada)) - disponibles
    if inventadas:
        return [
            f"'politica_aplicada' cita secciones que no se recuperaron: {sorted(inventadas)}; "
            f"las recuperadas son {sorted(disponibles)}"
        ]
    if not any(seccion in politica_aplicada for seccion in disponibles):
        return [
            "'politica_aplicada' no cita ninguna sección recuperada; "
            f"tiene que nombrar al menos una de {sorted(disponibles)}"
        ]
    return []


def _campos_de_texto(respuesta: RespuestaLLM) -> dict[str, str]:
    return {
        "cadena_de_pensamiento": respuesta.analisis_interno.cadena_de_pensamiento,
        "politica_aplicada": respuesta.analisis_interno.politica_aplicada,
        "categoria": respuesta.metadatos_clasificacion.categoria,
        "nivel_urgencia": respuesta.metadatos_clasificacion.nivel_urgencia,
        "codigo_accion_sistema": respuesta.accion_y_respuesta.codigo_accion_sistema,
        "mensaje_al_cliente": respuesta.accion_y_respuesta.mensaje_al_cliente,
    }
