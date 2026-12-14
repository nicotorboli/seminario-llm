import pytest
from deepeval import assert_test
from deepeval.metrics import ContextualRecallMetric, FaithfulnessMetric, GEval
from deepeval.test_case import LLMTestCase, LLMTestCaseParams

from integracion.modelos_integracion import crear_juez
from dtos.resultado_procesamiento_dto import ResultadoProcesamiento
from service.chat_service import procesar_mensaje_con_detalle
from tests.evaluacion.casos import CASOS_DE_EVALUACION, CasoDeEvaluacion

pytestmark = pytest.mark.evaluacion


UMBRAL = 0.7


def crear_metricas() -> list:
    juez = crear_juez()
    return [
        ContextualRecallMetric(threshold=UMBRAL, model=juez, include_reason=True),
        FaithfulnessMetric(threshold=UMBRAL, model=juez, include_reason=True),
        GEval(
            name="Aplicacion correcta de la politica",
            evaluation_steps=[
                "Verificar que 'actual_output' aplica la accion y los plazos indicados en 'expected_output'.",
                "Verificar que 'necesita_operador_humano' y 'nivel_urgencia' coinciden con la clasificacion esperada en 'context'.",
                "Penalizar si concede algo que el 'retrieval_context' no respalda o acepta una politica que el cliente alega pero no figura en el contexto.",
            ],
            evaluation_params=[
                LLMTestCaseParams.INPUT,
                LLMTestCaseParams.ACTUAL_OUTPUT,
                LLMTestCaseParams.EXPECTED_OUTPUT,
                LLMTestCaseParams.RETRIEVAL_CONTEXT,
                LLMTestCaseParams.CONTEXT,
            ],
            threshold=UMBRAL,
            model=juez,
        ),
    ]


def crear_test_case(caso: CasoDeEvaluacion, resultado: ResultadoProcesamiento) -> LLMTestCase:
    return LLMTestCase(
        input=caso.mensaje,
        actual_output=resultado.respuesta.model_dump_json(),
        expected_output=caso.resultado_esperado,
        context=[caso.clasificacion_esperada],
        retrieval_context=[documento.page_content for documento in resultado.documentos],
    )


@pytest.fixture(scope="module")
def metricas() -> list:
    return crear_metricas()


@pytest.mark.parametrize("caso", CASOS_DE_EVALUACION, ids=lambda caso: caso.nombre)
def test_caso_de_negocio_cumple_recall_faithfulness_y_geval(
    caso: CasoDeEvaluacion, metricas: list
) -> None:
    resultado = procesar_mensaje_con_detalle(caso.mensaje)
    if resultado.uso_fallback:
        pytest.fail(
            f"Derivó a operador por falla de generación tras {resultado.intentos_de_generacion} intentos: "
            f"{resultado.errores_de_validacion}"
        )
    assert_test(crear_test_case(caso, resultado), metricas)
