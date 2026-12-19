"""Membros migrada pela B-6 — estado e controlador, sem janela.

Defeitos que a migração corrigiu e que têm teste aqui:

- o alerta de inadimplência saía "ÔÜá INADIMPLENTE: R$ 12.50" (mojibake do
  "⚠" e valor em formato americano);
- frequência e títulos ficavam mudos sem membro ou com campo vazio;
- o filtro de turma ignorava o clube escolhido;
- os três trabalhos de arquivo não travavam o próprio botão.
"""
from __future__ import annotations

import ast
import unittest
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from src.services.constants import AppError
from src.ui.screens.members.controller import MembersController
from src.ui.screens.members.files import import_summary, with_known_suffix
from src.ui.screens.members.state import (
    MemberFilters,
    MemberForm,
    MembersState,
    best_online_ratings,
    categories,
    financial_alert,
    form_texts,
    history_detail_lines,
    history_row,
    mailto_url,
    member_matches,
    member_row,
    whatsapp_url,
)

PACOTE = Path(__file__).resolve().parents[1] / "src" / "ui" / "screens" / "members"

ANA = {
    "id": 1,
    "name": "Ana",
    "surname": "Silva",
    "member_type": "aluno",
    "status": "active",
    "category": "Sub-18 (U18)",
    "club_id": 2,
    "active_class_id": 5,
    "learning_level_id": None,
    "phone": "(11) 98888-7777",
    "email": None,
    "rating": 1720,
}


class FiltrosTest(unittest.TestCase):
    def test_sem_filtro_passa(self) -> None:
        self.assertTrue(member_matches(ANA, MemberFilters()))

    def test_cada_filtro_recusa_sozinho(self) -> None:
        for filtro in (
            MemberFilters(member_type="socio"),
            MemberFilters(status="inactive"),
            MemberFilters(category="Absoluto"),
            MemberFilters(club_id=3),
            MemberFilters(class_id=6),
            MemberFilters(learning_level_id=1),
            MemberFilters(query="pedro"),
        ):
            with self.subTest(filtro=filtro):
                self.assertFalse(member_matches(ANA, filtro))

    def test_todos_os_filtros_juntos_passam(self) -> None:
        filtro = MemberFilters(
            query=" SILVA ", member_type="aluno", status="active", category="Sub-18 (U18)", club_id=2, class_id=5
        )
        self.assertTrue(member_matches(ANA, filtro))

    def test_categorias_sem_repeticao_nem_vazio(self) -> None:
        membros = [ANA, {**ANA, "category": "Absoluto"}, {**ANA, "category": " "}, {**ANA, "category": None}]
        self.assertEqual(["Absoluto", "Sub-18 (U18)"], categories(membros))


class LinhasTest(unittest.TestCase):
    def test_linha_traduz_tipo_e_status_pelo_mapa_dado(self) -> None:
        linha = member_row(ANA, {"aluno": "Aluno"}, {"active": "Ativo"})
        self.assertEqual((1, "Ana", "Silva"), linha[:3])
        self.assertEqual(("Aluno", "Ativo", 1720), linha[6:9])
        self.assertEqual("", linha[14])  # e-mail ausente vira vazio, não "None"

    def test_formulario_preenche_vazio_no_lugar_de_none(self) -> None:
        textos = form_texts(ANA)
        self.assertEqual(("Ana", "", "1720"), (textos["name"], textos["email"], textos["rating"]))
        self.assertIn("lichess_username", textos)

    def test_historico(self) -> None:
        item = {"name": "Aberto", "status": "Encerrado", "points": 3.5, "position": 2, "rounds_played": 5,
                "wins": 3, "draws": 1, "losses": 1, "byes": 0, "last_result": "1-0"}
        self.assertEqual(("Aberto", "Encerrado", 3.5, 2, 5, "3/1/1/0", "1-0"), history_row(item))
        linhas = history_detail_lines([
            {"round_number": 1, "board_number": 4, "color": "Brancas", "opponent": "Rui", "result": "1-0",
             "outcome": "Vitória", "points": 1.0},
            {"round_number": 2, "board_number": 1, "color": "Pretas", "opponent": "Bia", "result": None,
             "outcome": "Pendente", "points": None},
        ])
        self.assertEqual("Rodada 1, mesa 4: Brancas x Rui - 1-0 (Vitória, 1 pt)", linhas[0])
        self.assertEqual("Rodada 2, mesa 1: Pretas x Bia - Pendente (Pendente)", linhas[1])


class AlertaContatoTest(unittest.TestCase):
    def test_alerta_de_atraso_sem_mojibake_e_em_reais(self) -> None:
        texto = financial_alert({"status": "late", "late_amount": 1234.5})
        self.assertEqual("⚠ INADIMPLENTE: R$ 1.234,50 em atraso", texto)
        self.assertNotIn("Ô", texto)
        self.assertEqual("", financial_alert({"status": "paid", "late_amount": 0}))

    def test_whatsapp_e_email(self) -> None:
        self.assertEqual("https://wa.me/5511988887777", whatsapp_url("(11) 98888-7777"))
        self.assertEqual("https://wa.me/5511988887777", whatsapp_url("55 11 98888-7777"))
        self.assertIsNone(whatsapp_url("sem telefone"))
        self.assertEqual("mailto:ana@x.org", mailto_url(" ana@x.org "))
        self.assertIsNone(mailto_url("  "))

    def test_melhor_rating_online(self) -> None:
        self.assertEqual((1900, 1700), best_online_ratings({"blitz": 1900, "rapid": 1500}, {"blitz": 1800, "rapid": 1700}))
        self.assertEqual((0, 0), best_online_ratings())


class FormularioArquivosTest(unittest.TestCase):
    def test_payload(self) -> None:
        dados = MemberForm({"name": "Ana", "sex": "F"}, member_type="aluno", club_id=None, class_id=5).payload()
        self.assertEqual(("Ana", "F", "aluno", 1, 5), (
            dados["name"], dados["sex"], dados["member_type"], dados["club_id"], dados["class_id"]
        ))

    def test_trocar_de_membro_esquece_o_historico(self) -> None:
        estado = MembersState(member_id=1, history_tournaments={"I001": 9})
        estado.select_member(2)
        self.assertEqual((2, {}), (estado.member_id, estado.history_tournaments))

    def test_extensao_desconhecida_vira_xlsx(self) -> None:
        permitidas = frozenset({".csv", ".xlsx"})
        self.assertEqual(Path("a.csv"), with_known_suffix(Path("a.csv"), permitidas))
        self.assertEqual(Path("a.xlsx"), with_known_suffix(Path("a.txt"), permitidas))
        self.assertEqual(Path("a.xlsx"), with_known_suffix(Path("a"), permitidas))

    def test_resumo_da_importacao_limita_os_erros(self) -> None:
        texto = import_summary({"imported": 3, "skipped": 1, "errors": [f"linha {i}" for i in range(20)]}, limit=2)
        self.assertIn("3 membros/alunos importados.", texto)
        self.assertIn("linha 1", texto)
        self.assertNotIn("linha 2", texto)


class _MemberService:
    def __init__(self) -> None:
        self.feito: list[tuple[Any, ...]] = []

    def register_presence(self, member_id: int, date: str, event: str) -> None:
        self.feito.append(("presence", member_id, date, event))

    def add_title(self, member_id: int, name: str, date: str, issuer: str) -> None:
        self.feito.append(("title", member_id, name))

    def deactivate_member(self, member_id: int, reason: str, date: str, notes: str) -> None:
        self.feito.append(("deactivate", member_id, reason))

    def toggle_member_status(self, member_id: int) -> None:
        self.feito.append(("toggle", member_id))


class _Db:
    def list_classes(self, club_id: int | None, active_only: bool) -> list[dict[str, Any]]:
        self.clube_pedido = club_id
        return []


class ControllerTest(unittest.TestCase):
    def setUp(self) -> None:
        self.service = _MemberService()
        self.db = _Db()
        host = SimpleNamespace(
            db=self.db, member_service=self.service, finance_service=None,
            internal_rating_service=None, export_service=None, import_service=None,
        )
        self.controller = MembersController(host)

    def test_presenca_exige_membro_data_e_evento(self) -> None:
        with self.assertRaises(AppError):
            self.controller.add_presence(None, "2026-03-10", "Aula")
        with self.assertRaises(AppError):
            self.controller.add_presence(1, "", "Aula")
        with self.assertRaises(AppError):
            self.controller.add_presence(1, "2026-03-10", "  ")
        self.controller.add_presence(1, " 2026-03-10 ", " Aula ")
        self.assertEqual([("presence", 1, "2026-03-10", "Aula")], self.service.feito)

    def test_titulo_exige_membro_e_nome(self) -> None:
        with self.assertRaises(AppError):
            self.controller.add_title(None, "X", "", "")
        with self.assertRaises(AppError):
            self.controller.add_title(1, " ", "", "")
        self.controller.add_title(1, "Campeã", "", "")
        self.assertEqual([("title", 1, "Campeã")], self.service.feito)

    def test_desligar_e_alternar_exigem_membro(self) -> None:
        with self.assertRaises(AppError):
            self.controller.deactivate(None, "x", "", "")
        with self.assertRaises(AppError):
            self.controller.toggle(None)
        self.controller.deactivate(3, " Mudou ", "", "")
        self.assertEqual([("deactivate", 3, "Mudou")], self.service.feito)

    def test_sem_membro_as_abas_ficam_vazias(self) -> None:
        for leitura in (self.controller.presences, self.controller.titles, self.controller.loans, self.controller.history):
            with self.subTest(leitura=leitura.__name__):
                self.assertEqual([], leitura(None))

    def test_turmas_do_filtro_seguem_o_clube(self) -> None:
        self.controller.classes(4)
        self.assertEqual(4, self.db.clube_pedido)
        self.controller.classes(None)
        self.assertIsNone(self.db.clube_pedido)


class EstruturaTest(unittest.TestCase):
    def test_fachada_continua_compondo_a_tela(self) -> None:
        from src.ui.screens.club_members_ui import ClubMembersMixin

        self.assertTrue(callable(ClubMembersMixin.show_members))

    def test_estado_e_controlador_nao_importam_tk(self) -> None:
        for nome in ("state.py", "controller.py"):
            with self.subTest(arquivo=nome):
                self.assertNotIn("tkinter", (PACOTE / nome).read_text(encoding="utf-8"))

    def test_arquivos_travam_o_proprio_botao(self) -> None:
        arvore = ast.parse((PACOTE / "files.py").read_text(encoding="utf-8"))
        chamadas = [no for no in ast.walk(arvore) if isinstance(no, ast.Call) and getattr(no.func, "attr", "") == "_run_background"]
        self.assertEqual(3, len(chamadas))
        for chamada in chamadas:
            self.assertIn("busy_widget", [k.arg for k in chamada.keywords])

    def test_filtro_de_clube_recarrega_as_turmas(self) -> None:
        arvore = ast.parse((PACOTE / "view.py").read_text(encoding="utf-8"))
        metodo = next(no for no in ast.walk(arvore) if isinstance(no, ast.FunctionDef) and no.name == "_on_club_filter")
        chamadas = {getattr(no.func, "attr", "") for no in ast.walk(metodo) if isinstance(no, ast.Call)}
        self.assertIn("reload_class_filter", chamadas)


if __name__ == "__main__":
    unittest.main()
