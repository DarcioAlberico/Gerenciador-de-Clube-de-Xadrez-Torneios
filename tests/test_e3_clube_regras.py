"""Clube, etapa 3: o que a tela dizia ou gravava e não era verdade."""
from __future__ import annotations

from datetime import date

from src.ui.screens.members.state import history_row
from tests.support.core_service_base import CoreServiceTestCase

HOJE = date.today()


class HistoricoEmTorneioPorEquipesTest(CoreServiceTestCase):
    """As mesas das equipes não entram na classificação individual, que dava 0 ponto e uma posição."""

    def test_nao_inventa_posicao_nem_campanha(self) -> None:
        interclubes = self.tournament_service.create_tournament(
            {"name": "Interclubes", "rounds_count": 1, "competition_type": "team", "boards_count": 1}
        )
        for nome in ("Ana", "Bia"):
            membro = self.member_service.create_member({"name": nome})
            self.db.add_player_to_team(
                self.db.create_team(interclubes, f"Equipe {nome}"),
                self.member_service.register_member_in_tournament(interclubes, membro),
                board_number=1,
            )
        (historico,) = self.member_service.tournament_history(membro)
        self.assertEqual("Interclubes", historico["name"])
        self.assertEqual(("", "", ""), (historico["points"], historico["position"], historico["performance"]))
        self.assertEqual(("", "", "", "", ""), history_row(historico)[2:])


class MenorSoComOAnoTest(CoreServiceTestCase):
    def test_quem_ainda_pode_ser_menor_entra_na_lista(self) -> None:
        criados = {
            anos: self.member_service.create_member({"name": f"Nascido há {anos}", "birth_date": str(HOJE.year - anos)})
            for anos in (10, 17, 18, 19)
        }
        achados = {m["id"] for m in self.guardian_service.minor_members_without_guardians()}
        # Quem faz 18 neste ano pode ainda não ter feito — só em 31/12 é certo que fez.
        esperados = {10, 17} if (HOJE.month, HOJE.day) == (12, 31) else {10, 17, 18}
        self.assertEqual({criados[anos] for anos in esperados}, achados)
