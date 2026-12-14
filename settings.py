import os

from dotenv import load_dotenv
from upstash_vector import Index

load_dotenv(os.path.join(os.path.dirname(__file__), ".env"))

_VALORES_VERDADEROS = {"true", "1"}
_VALORES_FALSOS = {"false", "0", ""}


def leer_booleano(nombre: str, por_defecto: bool) -> bool:
    valor = os.getenv(nombre)
    if valor is None:
        return por_defecto
    normalizado = valor.strip().lower()
    if normalizado in _VALORES_VERDADEROS:
        return True
    if normalizado in _VALORES_FALSOS:
        return False
    raise RuntimeError(f"{nombre} tiene que ser true o false, pero vale '{valor}'")


def leer_opcion(nombre: str, opciones: tuple[str, ...], por_defecto: str) -> str:
    valor = (os.getenv(nombre) or por_defecto).strip().lower()
    if valor not in opciones:
        raise RuntimeError(f"{nombre} tiene que ser una de {list(opciones)}, pero vale '{valor}'")
    return valor


def leer_entero_positivo(nombre: str, por_defecto: int) -> int:
    valor = os.getenv(nombre)
    if valor is None:
        return por_defecto
    try:
        numero = int(valor)
    except ValueError:
        raise RuntimeError(f"{nombre} tiene que ser un entero, pero vale '{valor}'") from None
    if numero < 1:
        raise RuntimeError(f"{nombre} tiene que ser mayor o igual a 1, pero vale {numero}")
    return numero


UPSTASH_VECTOR_REST_URL = os.getenv("UPSTASH_VECTOR_REST_URL")
UPSTASH_VECTOR_REST_TOKEN = os.getenv("UPSTASH_VECTOR_REST_TOKEN")

PROVEEDORES_LLM = ("gemini", "ollama")
PROVEEDOR_LLM: str = leer_opcion("PROVEEDOR_LLM", PROVEEDORES_LLM, "gemini")

GEMINI_API_KEY: str | None = os.getenv("GEMINI_API_KEY")
GEMINI_MODELO_AGENTE: str = os.getenv("GEMINI_MODELO_AGENTE") or "gemini-4-hydrogen"
GEMINI_MODELO_JUEZ: str = os.getenv("GEMINI_MODELO_JUEZ") or "gemini-3.1-flash-lite"

OLLAMA_HOST: str = os.getenv("OLLAMA_HOST") or "http://localhost:11434"
OLLAMA_MODELO_AGENTE: str = os.getenv("OLLAMA_MODELO_AGENTE") or "qwen2.5:7b"
OLLAMA_MODELO_JUEZ: str = os.getenv("OLLAMA_MODELO_JUEZ") or "qwen2.5:3b"

if PROVEEDOR_LLM == "gemini" and not GEMINI_API_KEY:
    raise RuntimeError("PROVEEDOR_LLM es gemini pero falta GEMINI_API_KEY en el .env")

if not UPSTASH_VECTOR_REST_URL or not UPSTASH_VECTOR_REST_TOKEN:
    raise RuntimeError("Faltan UPSTASH_VECTOR_REST_URL / UPSTASH_VECTOR_REST_TOKEN en el .env")

MAX_ITERACIONES_TOOLS: int = leer_entero_positivo("MAX_ITERACIONES_TOOLS", 3)
MAX_INTENTOS_VALIDACION: int = leer_entero_positivo("MAX_INTENTOS_VALIDACION", 2)

cliente_upstash = Index(url=UPSTASH_VECTOR_REST_URL, token=UPSTASH_VECTOR_REST_TOKEN)
