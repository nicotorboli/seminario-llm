import pytest

from integracion.upstash_integracion import query_chunks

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


@pytest.mark.integracion
@pytest.mark.parametrize(("mensaje", "secciones_esperadas"), _SECCIONES_ESPERADAS_POR_MENSAJE)
def test_query_chunks_con_k_3_trae_las_secciones_del_informe_del_tp4(
    mensaje: str, secciones_esperadas: set[str]
) -> None:
    chunks = query_chunks(mensaje, _K_DEL_TP4)

    assert {chunk.seccion for chunk in chunks} == secciones_esperadas
