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


def validar_langsmith(tracing_activado: bool, api_key: str | None) -> None:
    if tracing_activado and not api_key:
        raise RuntimeError("LANGSMITH_TRACING está en true pero falta LANGSMITH_API_KEY en el .env")


MODEL: str = os.getenv("MODEL") or ""
HOST: str = os.getenv("HOST", "http://localhost:11434")
UPSTASH_VECTOR_REST_URL = os.getenv("UPSTASH_VECTOR_REST_URL")
UPSTASH_VECTOR_REST_TOKEN = os.getenv("UPSTASH_VECTOR_REST_TOKEN")

if not MODEL:
    raise RuntimeError("Falta MODEL en el .env")

if not UPSTASH_VECTOR_REST_URL or not UPSTASH_VECTOR_REST_TOKEN:
    raise RuntimeError("Faltan UPSTASH_VECTOR_REST_URL / UPSTASH_VECTOR_REST_TOKEN en el .env")

LANGSMITH_TRACING: bool = leer_booleano("LANGSMITH_TRACING", False)
LANGSMITH_API_KEY: str | None = os.getenv("LANGSMITH_API_KEY")
LANGSMITH_PROJECT: str = os.getenv("LANGSMITH_PROJECT") or "tp5-politicas"
MAX_ITERACIONES_TOOLS: int = leer_entero_positivo("MAX_ITERACIONES_TOOLS", 3)
MAX_INTENTOS_VALIDACION: int = leer_entero_positivo("MAX_INTENTOS_VALIDACION", 2)

validar_langsmith(LANGSMITH_TRACING, LANGSMITH_API_KEY)
os.environ["LANGSMITH_TRACING"] = "true" if LANGSMITH_TRACING else "false"
os.environ["LANGSMITH_PROJECT"] = LANGSMITH_PROJECT

cliente_upstash = Index(url=UPSTASH_VECTOR_REST_URL, token=UPSTASH_VECTOR_REST_TOKEN)
