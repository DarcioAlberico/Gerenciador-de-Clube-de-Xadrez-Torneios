"""Excel com "/" no nome do torneio, QR do site e pacote Access na mesma pasta."""
from __future__ import annotations

import csv
import unittest
from pathlib import Path

from openpyxl import load_workbook

from tests.support.core_service_base import CoreServiceTestCase


class NomeDaAbaTest(CoreServiceTestCase):
    def test_nome_do_torneio_com_caractere_proibido_no_excel(self) -> None:
        for nome in ("Copa 2026/2027", "Open: Rápido [A]"):
            torneio = self.db.create_tournament(nome, rounds_count=3)
            for indice in range(4):
                self.db.create_player(torneio, name=f"J{indice}", rating=1500 + indice)
            self.service.generate_next_round(torneio)
            for exportar in (
                self.export_service.export_crosstable,
                self.export_service.export_tiebreak_report,
                self.export_service.export_tournament_audit,
            ):
                with self.subTest(torneio=nome, relatorio=exportar.__name__):
                    caminho = Path(self.temp_dir.name) / "relatorio.xlsx"
                    exportar(torneio, caminho)
                    livro = load_workbook(caminho)
                    self.assertGreater(livro.active.max_column, 1)
                    self.assertFalse(set(livro.active.title) & set("[]:*?/\\"))
                    livro.close()


class QrDoSiteTest(CoreServiceTestCase):
    def test_mesas_da_rodada_aberta_tem_a_imagem_do_qr(self) -> None:
        self._create_players(4)
        self.service.generate_next_round(self.tournament_id)
        indice = self.export_service.export_site(self.tournament_id, Path(self.temp_dir.name) / "site")
        pagina = indice.read_text(encoding="utf-8")
        self.assertEqual(pagina.count("data:image/png;base64,"), 2)
        self.assertNotIn("QR indisponível", pagina)


class PacoteAccessNaMesmaPastaTest(CoreServiceTestCase):
    def _emparceiramentos(self, torneio: int) -> list[list[str]]:
        pasta = Path(self.temp_dir.name) / "access"
        self.export_service.export_access(torneio, pasta)
        with (pasta / "Emparceiramentos.csv").open(encoding="utf-8", newline="") as arquivo:
            return list(csv.reader(arquivo))

    def test_torneio_sem_rodadas_nao_herda_as_do_anterior(self) -> None:
        self._create_players(4)
        self.service.generate_next_round(self.tournament_id)
        cabecalho, *linhas = self._emparceiramentos(self.tournament_id)
        self.assertEqual(len(linhas), 2)

        outro = self.db.create_tournament("Outro", rounds_count=3)
        self.db.create_player(outro, name="Zeca", rating=1000)
        self.assertEqual(self._emparceiramentos(outro), [cabecalho])

    def test_equipes_sem_rodadas_levam_o_cabecalho_de_equipes(self) -> None:
        torneio, _ = self._create_team_tournament(2, 2)
        sem_rodadas = self._emparceiramentos(torneio)
        self.service.generate_next_round(torneio)
        self.assertEqual(sem_rodadas, self._emparceiramentos(torneio)[:1])


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
