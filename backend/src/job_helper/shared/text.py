"""Funciones de texto: normalizar, buscar por palabra completa y partir en frases."""

import re
import unicodedata
from decimal import ROUND_DOWN, Decimal

# Fin de frase: un salto de línea, o `.`, `!`, `?` o `;` seguidos de espacio.
# Un punto dentro de un número (`3.12`) no va seguido de espacio y no parte.
_SENTENCE_BREAK = re.compile(r"\n|(?<=[.!?;])\s+")


def normalize(text: str) -> str:
    """Pasa el texto a minúsculas y le quita tildes y diacríticos."""
    decomposed = unicodedata.normalize("NFKD", text)
    stripped = "".join(char for char in decomposed if not unicodedata.combining(char))
    return stripped.casefold()


def contains_term(text: str, term: str) -> bool:
    """Dice si `term` aparece en `text` como palabra completa, sin mayúsculas ni tildes.

    El término no puede ir precedido ni seguido de una letra, un dígito o `_`.
    Un término vacío o de solo espacios no coincide con nada.
    """
    needle = normalize(term).strip()
    if not needle:
        return False
    pattern = rf"(?<!\w){re.escape(needle)}(?!\w)"
    return re.search(pattern, normalize(text)) is not None


def split_sentences(text: str) -> list[str]:
    """Parte el texto en frases, sin espacios en los extremos y sin frases vacías."""
    sentences = (sentence.strip() for sentence in _SENTENCE_BREAK.split(text))
    return [sentence for sentence in sentences if sentence]


def truncated_similarity(score: float) -> str:
    """Escribe el parecido truncado (no redondeado) a dos decimales y con coma decimal.

    Usa la representación más corta del `float`, así que 0.81 da «0,81» y 0.999 da «0,99».
    """
    truncated = Decimal(str(score)).quantize(Decimal("0.01"), rounding=ROUND_DOWN)
    return f"{truncated:.2f}".replace(".", ",")


def slugify(text: str, max_length: int = 40) -> str:
    """Pasa el texto a un trozo seguro para un nombre de fichero.

    Quita tildes, deja solo `a-z`, `0-9` y `-`, y corta en `max_length`. Un texto sin
    ningún carácter válido da `""`, así que nunca queda `/`, `..` ni un espacio.
    """
    slug = re.sub(r"[^a-z0-9]+", "-", normalize(text)).strip("-")
    return slug[:max_length].strip("-")
