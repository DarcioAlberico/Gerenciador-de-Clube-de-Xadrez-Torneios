"""Número para o link do WhatsApp (wa.me), que exige o código do país: uma regra só."""
from __future__ import annotations

BRAZIL = "55"
# DDD + telefone, sem o país. O DDD 55 (oeste do Rio Grande do Sul) também começa por 55.
NATIONAL_LENGTHS = (10, 11)


def whatsapp_number(typed: str) -> str:
    """Só os dígitos, com o 55 do Brasil quando falta o país; vazio sem dígitos.

    Quem digitou "+" já disse o país. Sem ele, é o tamanho que separa o DDD 55
    do código do país: começar por 55 não basta.
    """
    digits = "".join(ch for ch in typed if ch in "0123456789")
    if not digits or typed.strip(" (").startswith("+"):
        return digits
    if len(digits) in NATIONAL_LENGTHS or not digits.startswith(BRAZIL):
        return BRAZIL + digits
    return digits
