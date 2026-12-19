"""A lista FIDE, que só traz o ano, não apaga o dia e o mês já cadastrados."""
from __future__ import annotations

import unittest
from pathlib import Path

from src.services.rating_service import OfficialRatingService
from tests.support.core_service_base import CoreServiceTestCase


class NascimentoPelaListaOficialTest(CoreServiceTestCase):
    def _atualizar(self, gravado: str, oficial: str) -> tuple[str, list[str]]:
        jogador = self.db.create_player(
            self.tournament_id, name="Menino, João", rating=1300, fide_id="123456", birth_date=gravado
        )
        arquivo = Path(self.temp_dir.name) / "fide.csv"
        arquivo.write_text(
            f'fide_id,name,standard,birthday\n123456,"Menino, João",1300,{oficial}\n', encoding="utf-8"
        )
        servico = OfficialRatingService(self.db)
        servico.import_official_csv(arquivo, "FIDE")
        previa = servico.preview_tournament_player_updates(self.tournament_id)["rows"][0]["changes_label"]
        servico.apply_tournament_player_updates(self.tournament_id)
        return str(self.db.get_player(jogador)["birth_date"]), previa.split(", ")

    def test_ano_igual_mantem_a_data_completa(self) -> None:
        data, previa = self._atualizar("2013-11-20", "2013")
        self.assertEqual("2013-11-20", data)
        self.assertNotIn("nascimento", previa)

    def test_ano_diferente_atualiza_e_a_previa_avisa(self) -> None:
        data, previa = self._atualizar("2012-11-20", "2013")
        self.assertEqual("2013", data)
        self.assertIn("nascimento", previa)

    def test_sem_data_recebe_o_ano(self) -> None:
        data, previa = self._atualizar("", "2013")
        self.assertEqual("2013", data)
        self.assertIn("nascimento", previa)


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
