from pathlib import Path

import pytest

from service.politicas_service import chunker_estructural, chunker_tamano_fijo

_RUTA_POLITICAS = Path(__file__).resolve().parents[2] / "politicas_ecommerce_integral.md"
_IDS_ESTRUCTURALES = [
    "1.1",
    "1.2",
    "1.3",
    "2.1",
    "2.2",
    "3.1",
    "3.2",
    "SECCIÓN 4: DISPOSICIONES LEGALES COMPLEMENTARIAS",
]
_TOKENS_TOTALES_ESTRUCTURAL = 2853
_GRILLA_TAMANO_FIJO = [
    (10, 0.0, 326, 3255),
    (10, 0.10, 362, 3617),
    (10, 0.80, 1624, 16238),
    (100, 0.0, 33, 3256),
    (100, 0.10, 37, 3616),
    (100, 0.80, 159, 15896),
    (1000, 0.0, 4, 3256),
    (1000, 0.10, 4, 3556),
    (1000, 0.80, 13, 12856),
]


@pytest.fixture(scope="module")
def markdown_politicas() -> str:
    return _RUTA_POLITICAS.read_text(encoding="utf-8")


def test_chunker_estructural_genera_un_chunk_por_clausula(markdown_politicas: str) -> None:
    chunks = chunker_estructural(markdown_politicas)

    assert [chunk.id for chunk in chunks] == _IDS_ESTRUCTURALES


def test_chunker_estructural_suma_los_tokens_del_informe_del_tp4(markdown_politicas: str) -> None:
    chunks = chunker_estructural(markdown_politicas)

    assert sum(chunk.num_tokens for chunk in chunks) == _TOKENS_TOTALES_ESTRUCTURAL


def test_chunker_estructural_conserva_encabezado_y_cuerpo_de_la_clausula(markdown_politicas: str) -> None:
    chunk_garantia = next(chunk for chunk in chunker_estructural(markdown_politicas) if chunk.id == "2.1")

    assert chunk_garantia.titulo == "Cobertura de Electrodomésticos y Línea Blanca"
    assert chunk_garantia.texto.startswith("2.1 Cobertura de Electrodomésticos y Línea Blanca\n")
    assert "garantía limitada de 90 días corridos" in chunk_garantia.texto


@pytest.mark.parametrize(
    ("tamano_tokens", "overlap_pct", "cantidad_chunks", "tokens_totales"), _GRILLA_TAMANO_FIJO
)
def test_chunker_tamano_fijo_reproduce_la_grilla_del_tp4(
    markdown_politicas: str,
    tamano_tokens: int,
    overlap_pct: float,
    cantidad_chunks: int,
    tokens_totales: int,
) -> None:
    chunks = chunker_tamano_fijo(markdown_politicas, tamano_tokens, overlap_pct)

    assert len(chunks) == cantidad_chunks
    assert sum(chunk.num_tokens for chunk in chunks) == tokens_totales
