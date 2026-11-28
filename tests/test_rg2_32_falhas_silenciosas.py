"""RG2-32 — falhas silenciosas que o teste do RGS-32 não pegava.

Cada caso aqui era um ``except`` que trocava o erro por um valor "normal" —
uma rodada a menos no pacote, o padrão no lugar da escolha do árbitro, um
zero no lugar do rating — sem que ninguém visse. O aceite de cada linha da
espec observa o aviso: ``assertLogs``, ``warnings`` do retorno ou ``AppError``.
"""
from __future__ import annotations

import unittest
from unittest import mock

from src.services.constants import AppError
from tests.support.core_service_base import CoreServiceTestCase


class PacoteAccessTest(CoreServiceTestCase):
    """``export_access`` tirava a rodada que falhava do pacote, calado."""

    def test_rodada_que_falha_vira_aviso_e_log(self) -> None:
        self._create_players(4)
        self.service.generate_next_round(self.tournament_id)

        def falha_na_primeira(round_id: int):
            raise AppError("Rodada não encontrada.")

        with mock.patch.object(self.export_service, "_pairings_section", side_effect=falha_na_primeira):
            with self.assertLogs("src.services.export_federation", level="WARNING") as logs:
                resultado = self.export_service.export_access(self.tournament_id, self.temp_dir.name)
        self.assertIn("Rodada 1", " ".join(resultado["warnings"]))
        self.assertIn("Rodada não encontrada", " ".join(resultado["warnings"]))
        self.assertTrue(any("rodada 1" in linha.lower() for linha in logs.output))

    def test_erro_inesperado_nao_e_engolido(self) -> None:
        self._create_players(4)
        self.service.generate_next_round(self.tournament_id)
        with mock.patch.object(self.export_service, "_pairings_section", side_effect=KeyError("number")):
            with self.assertRaises(KeyError):
                self.export_service.export_access(self.tournament_id, self.temp_dir.name)

    def test_sem_falha_nao_ha_aviso(self) -> None:
        self._create_players(4)
        self.service.generate_next_round(self.tournament_id)
        resultado = self.export_service.export_access(self.tournament_id, self.temp_dir.name)
        self.assertEqual([], resultado["warnings"])
        self.assertIn("Emparceiramentos", resultado["tables"])


if __name__ == "__main__":
    unittest.main()
