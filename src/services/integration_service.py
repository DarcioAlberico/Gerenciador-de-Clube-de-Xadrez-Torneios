from __future__ import annotations

import json
import logging
import urllib.error
import urllib.request
from typing import Any, Dict

logger = logging.getLogger(__name__)

#: Onde cada site guarda o rating de cada modalidade na resposta JSON.
_LICHESS_PATHS = {"blitz": ("perfs", "blitz", "rating"), "rapid": ("perfs", "rapid", "rating")}
_CHESSCOM_PATHS = {"blitz": ("chess_blitz", "last", "rating"), "rapid": ("chess_rapid", "last", "rating")}


def _dig(data: Any, path: tuple[str, ...]) -> Any:
    """``data.get(a, {}).get(b, {}).get(c, 0)`` — o que não é dict levanta, como antes."""
    *head, last = path
    for key in head:
        data = data.get(key, {})
    return data.get(last, 0)


class IntegrationService:
    """Serviço responsável por se comunicar com APIs externas (Lichess e Chess.com)."""

    def __init__(self) -> None:
        self.headers = {"User-Agent": "Albericus Chess Club Manager (github.com/albericus)"}

    def fetch_lichess_ratings(self, username: str) -> Dict[str, int]:
        """Busca o rating de Blitz e Rapid no Lichess.org."""
        return self._fetch_ratings("Lichess", f"https://lichess.org/api/user/{username}", username, _LICHESS_PATHS)

    def fetch_chesscom_ratings(self, username: str) -> Dict[str, int]:
        """Busca o rating de Blitz e Rapid no Chess.com."""
        url = f"https://api.chess.com/pub/player/{username}/stats"
        return self._fetch_ratings("Chess.com", url, username, _CHESSCOM_PATHS)

    def _fetch_ratings(
        self, site: str, url: str, username: str, paths: Dict[str, tuple[str, ...]]
    ) -> Dict[str, int]:
        """Um pedido, um formato de resposta: o que muda entre os sites é o endereço e os caminhos."""
        try:
            req = urllib.request.Request(url, headers=self.headers)
            with urllib.request.urlopen(req, timeout=5) as response:
                data = json.loads(response.read().decode())
                return {mode: _dig(data, path) for mode, path in paths.items()}
        except urllib.error.HTTPError as e:
            logger.warning("Erro HTTP ao buscar %s para %s: %s", site, username, e.code)
        except Exception as e:
            logger.warning("Falha ao buscar %s para %s: %s", site, username, e)
        return {"blitz": 0, "rapid": 0}
