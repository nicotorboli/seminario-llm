from dataclasses import dataclass, field

from langchain_core.documents import Document

from dtos.respuesta_dto import RespuestaLLM


@dataclass(frozen=True)
class ResultadoProcesamiento:
    respuesta: RespuestaLLM
    documentos: list[Document]
    intentos_de_generacion: int
    uso_fallback: bool
    errores_de_validacion: list[str] = field(default_factory=list)
