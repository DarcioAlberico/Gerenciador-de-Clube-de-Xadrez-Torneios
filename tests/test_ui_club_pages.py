"""Clube, níveis e responsáveis migrados pela B-6 — estado e controlador, sem janela.

Defeitos que a migração corrigiu e que têm teste aqui:

- ao abrir, a primeira unidade ficava selecionada só por dentro (formulário
  vazio): salvar uma "nova" unidade sobrescrevia a primeira;
- o painel mostrava dinheiro como ``1500.00`` e "Prox. eventos" sem acento;
- "Remover vínculo" excluía sem perguntar;
- o menu de membros mostrava "()" para quem não tem clube.
"""
from __future__ import annotations

import ast
import unittest
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from src.services.constants import AppError
from src.ui.screens.club_pages.controller import ClubPagesController
from src.ui.screens.club_pages.state import (
    ACTIVE,
    ALL,
    INACTIVE,
    LevelForm,
    LinkForm,
    class_row,
    club_row,
    dashboard_columns,
    guardian_filter_key,
    guardian_matches,
    level_row,
    linked_row,
    member_option_label,
    summary_cards,
)

PACOTE = Path(__file__).resolve().parents[1] / "src" / "ui" / "screens" / "club_pages"


class PainelTest(unittest.TestCase):
    PAINEL: dict[str, Any] = {
        "summary": {"active_clubs": 2, "active_classes": 3, "active_members": 40, "total_members": 50, "total_tournaments": 4},
        "finance_summary": {"paid_amount": 1500, "pending_amount": 250.5, "late_amount": None},
        "upcoming_events": [{"event_date": "", "title": "Simultânea"}],
        "ranking_leaders": [],
        "recent_tournaments": [{"name": "Aberto", "status": "finished"}],
        "backups_count": 7,
    }

    def test_cartoes_com_acento(self) -> None:
        cartoes = dict(summary_cards(self.PAINEL))
        self.assertEqual(1, cartoes["Próx. eventos"])
        self.assertEqual(7, cartoes["Backups"])

    def test_dinheiro_em_reais_e_vazio_explicado(self) -> None:
        colunas = dict(dashboard_columns(self.PAINEL))
        self.assertEqual(["Recebido: R$ 1.500,00", "Pendente: R$ 250,50", "Atrasado: R$ 0,00"], colunas["Financeiro"])
        self.assertEqual(["Sem data - Simultânea"], colunas["Próximos eventos"])
        self.assertEqual(["Sem registros"], colunas["Ranking"])

    def test_no_maximo_quatro_linhas(self) -> None:
        painel = {**self.PAINEL, "recent_tournaments": [{"name": f"T{i}", "status": "x"} for i in range(9)]}
        self.assertEqual(4, len(dict(dashboard_columns(painel))["Torneios recentes"]))


class LinhasTest(unittest.TestCase):
    def test_unidade_e_turma(self) -> None:
        self.assertEqual((1, "Centro", "Escola", "Sim", 0, 2, ""),
                         club_row({"id": 1, "name": "Centro", "kind": "school", "active": 1, "active_classes_count": 2},
                                  {"school": "Escola"}))
        self.assertEqual((5, "A", "", "", "", 3, "Não"), class_row({"id": 5, "name": "A", "active_members_count": 3}))

    def test_nivel(self) -> None:
        self.assertEqual((1, 0, "Iniciante", "", 0, "Sim"),
                         level_row({"id": 1, "display_order": 0, "name": "Iniciante", "active": 1}))
        self.assertEqual(0, LevelForm(active=False).payload()["active"])

    def test_vinculo_e_rotulo_de_membro(self) -> None:
        linha = linked_row({"member_id": 3, "member_name": "Rui", "primary_contact": 1, "member_status": "active"},
                           {"active": "Ativo"})
        self.assertEqual((3, "Rui", "", "Sim", "Não"), linha[:5])
        self.assertEqual("Ativo", linha[8])
        self.assertEqual("3 - Rui (Centro)", member_option_label(3, "Rui", "Centro"))
        self.assertEqual("3 - Rui", member_option_label(3, "Rui", None))
        self.assertEqual("3 - Rui", member_option_label(3, "Rui", "  "))


class ResponsaveisFiltroTest(unittest.TestCase):
    def test_filtro_por_situacao_e_busca(self) -> None:
        ativo = {"name": "Maria", "phone": "1199", "active": 1}
        inativo = {"name": "João", "document": "123", "active": 0}
        self.assertTrue(guardian_matches(ativo, "", ALL))
        self.assertTrue(guardian_matches(ativo, "", ACTIVE))
        self.assertFalse(guardian_matches(ativo, "", INACTIVE))
        self.assertTrue(guardian_matches(inativo, " 123 ", INACTIVE))
        self.assertFalse(guardian_matches(ativo, "joão", ALL))
        self.assertEqual(INACTIVE, guardian_filter_key("Inativos"))
        self.assertEqual(ALL, guardian_filter_key("???"))


class _Servico:
    def __init__(self) -> None:
        self.feito: list[tuple[Any, ...]] = []

    def save_class(self, payload: dict[str, Any], class_id: int | None) -> None:
        self.feito.append(("turma", payload["club_id"], class_id))

    def link_guardian_to_member(self, payload: dict[str, Any]) -> None:
        self.feito.append(("vincular", payload["guardian_id"], payload["member_id"]))

    def unlink_guardian_from_member(self, member_id: int, guardian_id: int) -> None:
        self.feito.append(("desvincular", guardian_id, member_id))

    def toggle_level_active(self, level_id: int) -> None:
        self.feito.append(("nivel", level_id))


class ControllerTest(unittest.TestCase):
    def setUp(self) -> None:
        self.servico = _Servico()
        host = SimpleNamespace(
            db=None, club_service=self.servico, dashboard_service=None,
            learning_level_service=self.servico, guardian_service=self.servico,
        )
        self.controller = ClubPagesController(host)

    def test_exigencias(self) -> None:
        for acao in (
            lambda: self.controller.save_class(None, {}, None),
            lambda: self.controller.toggle_level(None),
            lambda: self.controller.toggle_guardian(None),
            lambda: self.controller.link(LinkForm(guardian_id=None, member_id=2)),
            lambda: self.controller.link(LinkForm(guardian_id=1, member_id=None)),
            lambda: self.controller.unlink(1, None),
        ):
            with self.assertRaises(AppError):
                acao()
        self.assertEqual([], self.servico.feito)

    def test_acoes(self) -> None:
        self.controller.save_class(4, {"name": "A"}, None)
        self.controller.link(LinkForm(guardian_id=1, member_id=2, primary_contact=True))
        self.controller.unlink(1, 2)
        self.controller.toggle_level(3)
        self.assertEqual(
            [("turma", 4, None), ("vincular", 1, 2), ("desvincular", 1, 2), ("nivel", 3)], self.servico.feito
        )
        self.assertEqual([], self.controller.classes(None))
        self.assertEqual([], self.controller.linked_members(None))


class EstruturaTest(unittest.TestCase):
    def test_fachada_compoe_as_quatro_telas(self) -> None:
        from src.ui.screens.club import ClubPagesMixin

        for metodo in ("show_club", "show_learning_levels", "show_guardians", "show_members"):
            with self.subTest(metodo=metodo):
                self.assertTrue(callable(getattr(ClubPagesMixin, metodo)))

    def test_estado_e_controlador_nao_importam_tk(self) -> None:
        for nome in ("state.py", "controller.py"):
            with self.subTest(arquivo=nome):
                self.assertNotIn("tkinter", (PACOTE / nome).read_text(encoding="utf-8"))

    def test_primeira_unidade_abre_selecionada_de_verdade(self) -> None:
        """A seleção inicial passa por ``select_row`` (tabela + formulário), não só pelo estado."""
        arvore = ast.parse((PACOTE / "units.py").read_text(encoding="utf-8"))
        build = next(n for n in ast.walk(arvore) if isinstance(n, ast.FunctionDef) and n.name == "build")
        chamadas = {getattr(n.func, "id", getattr(n.func, "attr", "")) for n in ast.walk(build) if isinstance(n, ast.Call)}
        self.assertIn("select_row", chamadas)
        atribuicoes = [
            n for n in ast.walk(build)
            if isinstance(n, ast.Assign) and any(getattr(alvo, "attr", "") == "club_id" for alvo in n.targets)
        ]
        self.assertEqual([], atribuicoes, "build() não pode marcar a unidade só no estado")

    def test_remover_vinculo_pede_confirmacao(self) -> None:
        arvore = ast.parse((PACOTE / "guardians.py").read_text(encoding="utf-8"))
        metodo = next(n for n in ast.walk(arvore) if isinstance(n, ast.FunctionDef) and n.name == "_unlink")
        chamadas = {getattr(n.func, "attr", "") for n in ast.walk(metodo) if isinstance(n, ast.Call)}
        self.assertIn("_confirm_action", chamadas)


if __name__ == "__main__":
    unittest.main()
