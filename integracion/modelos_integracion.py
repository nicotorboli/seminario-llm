from deepeval.models import GeminiModel, OllamaModel
from deepeval.models.base_model import DeepEvalBaseLLM
from langchain_core.language_models import BaseChatModel
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_ollama import ChatOllama

from settings import (
    GEMINI_API_KEY,
    GEMINI_MODELO_AGENTE,
    GEMINI_MODELO_JUEZ,
    OLLAMA_HOST,
    OLLAMA_MODELO_AGENTE,
    OLLAMA_MODELO_JUEZ,
    PROVEEDOR_LLM,
)


def crear_modelo_del_agente(temperature: float) -> BaseChatModel:
    if PROVEEDOR_LLM == "ollama":
        return ChatOllama(model=OLLAMA_MODELO_AGENTE, base_url=OLLAMA_HOST, temperature=temperature)
    return ChatGoogleGenerativeAI(model=GEMINI_MODELO_AGENTE, google_api_key=GEMINI_API_KEY, temperature=temperature)


def crear_juez() -> DeepEvalBaseLLM:
    if PROVEEDOR_LLM == "ollama":
        return OllamaModel(model=OLLAMA_MODELO_JUEZ, base_url=OLLAMA_HOST, temperature=0)
    return GeminiModel(model=GEMINI_MODELO_JUEZ, api_key=GEMINI_API_KEY, temperature=0)


def describir_modelos() -> dict[str, str]:
    if PROVEEDOR_LLM == "ollama":
        return {"proveedor": "ollama", "agente": OLLAMA_MODELO_AGENTE, "juez": OLLAMA_MODELO_JUEZ}
    return {"proveedor": "gemini", "agente": GEMINI_MODELO_AGENTE, "juez": GEMINI_MODELO_JUEZ}
