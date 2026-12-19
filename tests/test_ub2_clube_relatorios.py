"""Relatórios do clube: nada cortado, capa do mesmo período e torneio por equipes com equipes."""
from __future__ import annotations

import csv
from collections.abc import Callable
from datetime import date, timedelta
from pathlib import Path

from tests.support.core_service_base import CoreServiceTestCase


class _Relatorios(CoreServiceTestCase):
    def _exportado(self, exportar: Callable[..., None], *periodo: str) -> list[list[str]]:
        destino = Path(self.temp_dir.name) / "relatorio.csv"
        exportar(destino, *periodo)
        with destino.open(encoding="utf-8-sig", newline="") as arquivo:
            return list(csv.reader(arquivo, delimiter=";"))


class RelatorioDoClubeTest(_Relatorios):
    def test_lista_todos_os_lancamentos_eventos_e_aulas(self) -> None:
        membro = self.member_service.create_member({"name": "Ana"})
        for numero in range(101):
            dia = (date(2026, 1, 1) + timedelta(days=numero)).isoformat()
            self.event_service.save_event({"title": f"Evento {numero}", "event_date": dia})
            self.training_service.save_session({"title": f"Aula {numero}", "session_date": dia})
            self.finance_service.save_payment(
                {"member_id": membro, "description": f"Parcela {numero}", "due_date": dia, "amount": "10"}
            )
        celulas = {celula for linha in self._exportado(self.export_service.export_club_report) for celula in linha}
        for nome in ("Evento", "Aula", "Parcela"):
            with self.subTest(nome):
                self.assertEqual(set(), {f"{nome} {n}" for n in range(101)} - celulas)


class CapaDoPacoteTest(_Relatorios):
    def test_valores_da_capa_sao_do_periodo_dela(self) -> None:
        membro = self.member_service.create_member({"name": "Ana"})
        for mes, valor in (("2026-01", "310"), ("2026-02", "890")):
            self.finance_service.save_payment(
                {"member_id": membro, "payment_date": f"{mes}-05", "amount": valor, "status": "paid"}
            )
        linhas = self._exportado(self.export_service.export_administrative_package, "2026-01-01", "2026-01-31")
        recebido = next(linha for linha in linhas if linha and linha[0] == "Valor recebido")  # a capa vem primeiro
        self.assertEqual(310.0, float(recebido[1].replace(",", ".")))


class TorneioPorEquipesNoPeriodoTest(_Relatorios):
    def test_lider_e_top_10_sao_equipes(self) -> None:
        torneio, _equipes = self._create_team_tournament()
        rodada = self.service.generate_next_round(torneio)
        for confronto in self.db.list_team_matches_for_round(int(rodada["id"])):
            for mesa in self.db.list_team_boards(int(confronto["id"])):
                # As cores alternam por tabuleiro: assim uma equipe vence os dois.
                resultado = "1-0" if int(mesa["board_number"]) % 2 else "0-1"
                self.service.update_result(torneio, int(mesa["id"]), resultado)
        self.service.close_round(torneio, int(rodada["id"]))
        lider = self.service.team_standings(torneio)[0]
        self.assertEqual(2.0, lider["match_points"])

        linhas = self._exportado(self.export_service.export_tournaments_period_report)

        (resumo,) = [linha for linha in linhas if linha[1:2] == ["Torneio por equipes"]]
        self.assertEqual([lider["name"], "2.0"], resumo[-2:])
        top = [linha for linha in linhas if linha[:1] == ["Torneio por equipes"]]
        self.assertEqual([f"Equipe {n}" for n in range(1, 5)], sorted(linha[2] for linha in top))
        self.assertEqual([lider["name"], "2.0"], top[0][2:4])
