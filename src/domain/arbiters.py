"""Lista de árbitros adjuntos digitada num campo só — como separar os nomes."""
from __future__ import annotations


def split_arbiters(texto: object) -> list[str]:
    """Um árbitro por linha ou entre ``;``.

    A vírgula não separa: é dela o "Sobrenome, Nome" do TRF, e cortá-la
    transformava "Silva, João" em dois árbitros na ata.
    """
    return [nome.strip() for nome in str(texto or "").replace(";", "\n").splitlines() if nome.strip()]
