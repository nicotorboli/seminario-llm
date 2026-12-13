import hashlib

from langchain_core.messages import HumanMessage, SystemMessage

from prompts import PROMPT_MAESTRO, SYSTEM_PROMPT

_SHA256_DEL_SYSTEM_PROMPT_DEL_TP4 = "c9d0ba3529033d6188c5d2ef1acc943ae1d7557e4c8a0d0ae61916fb0faebbb0"
_MENSAJE_DEL_CLIENTE = "Compré una cafetera hace 45 días y dejó de funcionar."


def test_system_prompt_no_cambio_respecto_al_tp4() -> None:
    assert hashlib.sha256(SYSTEM_PROMPT.encode("utf-8")).hexdigest() == _SHA256_DEL_SYSTEM_PROMPT_DEL_TP4


def test_prompt_maestro_conserva_el_system_prompt_byte_a_byte() -> None:
    mensajes = PROMPT_MAESTRO.format_messages(messages=[HumanMessage(_MENSAJE_DEL_CLIENTE)])

    assert mensajes[0].content == SYSTEM_PROMPT


def test_prompt_maestro_solo_espera_la_variable_messages() -> None:
    assert PROMPT_MAESTRO.input_variables == ["messages"]


def test_prompt_maestro_pone_la_conversacion_despues_del_system_prompt() -> None:
    mensajes = PROMPT_MAESTRO.format_messages(messages=[HumanMessage(_MENSAJE_DEL_CLIENTE)])

    assert isinstance(mensajes[0], SystemMessage)
    assert mensajes[1:] == [HumanMessage(_MENSAJE_DEL_CLIENTE)]


def test_prompt_maestro_no_interpreta_las_llaves_del_ejemplo_de_salida() -> None:
    contenido = PROMPT_MAESTRO.format_messages(messages=[])[0].content

    assert '"necesita_operador_humano": "boolean"' in contenido
