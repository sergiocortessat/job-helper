"""Comprobación de citas: una cita vale si aparece literal en el texto de la oferta."""


def normalize(text: str) -> str:
    """Pasa el texto a minúsculas y colapsa los espacios en uno."""
    return " ".join(text.casefold().split())


def is_cited(evidence: str | None, offer_text: str) -> bool:
    """Dice si la cita aparece en la oferta, sin distinguir mayúsculas ni espacios.

    Una cita ausente, vacía o solo de espacios no cuenta.
    """
    needle = normalize(evidence or "")
    if not needle:
        return False
    return needle in normalize(offer_text)
