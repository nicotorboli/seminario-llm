import pytest

from settings import leer_booleano, leer_entero_positivo, leer_opcion


@pytest.mark.parametrize("valor", ["true", "True", " TRUE ", "1"])
def test_leer_booleano_interpreta_como_verdadero(monkeypatch: pytest.MonkeyPatch, valor: str) -> None:
    monkeypatch.setenv("VARIABLE_DE_PRUEBA", valor)

    assert leer_booleano("VARIABLE_DE_PRUEBA", False) is True


@pytest.mark.parametrize("valor", ["false", "False", "0", ""])
def test_leer_booleano_interpreta_como_falso(monkeypatch: pytest.MonkeyPatch, valor: str) -> None:
    monkeypatch.setenv("VARIABLE_DE_PRUEBA", valor)

    assert leer_booleano("VARIABLE_DE_PRUEBA", True) is False


def test_leer_booleano_sin_variable_devuelve_el_valor_por_defecto(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("VARIABLE_DE_PRUEBA", raising=False)

    assert leer_booleano("VARIABLE_DE_PRUEBA", True) is True
    assert leer_booleano("VARIABLE_DE_PRUEBA", False) is False


def test_leer_booleano_con_valor_ambiguo_falla_nombrando_la_variable(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("VARIABLE_DE_PRUEBA", "quizas")

    with pytest.raises(RuntimeError, match="VARIABLE_DE_PRUEBA"):
        leer_booleano("VARIABLE_DE_PRUEBA", False)


def test_leer_entero_positivo_lee_el_valor_del_entorno(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("VARIABLE_DE_PRUEBA", "5")

    assert leer_entero_positivo("VARIABLE_DE_PRUEBA", 3) == 5


def test_leer_entero_positivo_sin_variable_devuelve_el_valor_por_defecto(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("VARIABLE_DE_PRUEBA", raising=False)

    assert leer_entero_positivo("VARIABLE_DE_PRUEBA", 3) == 3


@pytest.mark.parametrize("valor", ["0", "-1", "tres", "2.5"])
def test_leer_entero_positivo_rechaza_valores_invalidos(monkeypatch: pytest.MonkeyPatch, valor: str) -> None:
    monkeypatch.setenv("VARIABLE_DE_PRUEBA", valor)

    with pytest.raises(RuntimeError, match="VARIABLE_DE_PRUEBA"):
        leer_entero_positivo("VARIABLE_DE_PRUEBA", 3)


def test_leer_opcion_normaliza_el_valor_del_entorno(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("VARIABLE_DE_PRUEBA", " Ollama ")

    assert leer_opcion("VARIABLE_DE_PRUEBA", ("gemini", "ollama"), "gemini") == "ollama"


def test_leer_opcion_sin_variable_devuelve_el_valor_por_defecto(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("VARIABLE_DE_PRUEBA", raising=False)

    assert leer_opcion("VARIABLE_DE_PRUEBA", ("gemini", "ollama"), "gemini") == "gemini"


def test_leer_opcion_rechaza_valores_fuera_de_las_opciones(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("VARIABLE_DE_PRUEBA", "openai")

    with pytest.raises(RuntimeError, match="VARIABLE_DE_PRUEBA"):
        leer_opcion("VARIABLE_DE_PRUEBA", ("gemini", "ollama"), "gemini")
