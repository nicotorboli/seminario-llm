import json
from pathlib import Path

from dtos.respuesta_dto import RespuestaLLM

_RUTA_ESQUEMA_CONGELADO = Path(__file__).parent / "respuesta_llm_schema.json"


def test_esquema_de_respuesta_llm_no_cambio_respecto_al_tp4() -> None:
    esquema_congelado: dict = json.loads(_RUTA_ESQUEMA_CONGELADO.read_text(encoding="utf-8"))

    assert RespuestaLLM.model_json_schema() == esquema_congelado
