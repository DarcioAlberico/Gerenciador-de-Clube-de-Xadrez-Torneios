"""RG2-04 — a permissão mora no serviço, lendo o operador do banco.

Só ``SecurityService`` checava permissão; a tela fazia o resto, handler a
handler, e o painel do árbitro, os ajustes e o QR gravavam sem checar nada.
Logado como ``viewer``, a sonda da R4 lançou 1-0, adiou mesa e criou ajuste de
+1 ponto.

A varredura descobre por AST os métodos públicos de ``src/services`` que
gravam (chamam ou passam adiante ``self.db.(create|update|delete|replace|save|add|close|set)_*``
ou os genéricos ``self.db._insert/_update/_delete/_set_active``, abrem ``self.db.transaction()``, são ``@atomic`` ou trazem SQL de escrita —
``INSERT``/``UPDATE``/``DELETE``/``REPLACE`` — num literal) e reprova o que não
tem ``@requires(...)``, não chama ``require_permission`` nem está isento com
motivo. O SQL entrou depois: a biblioteca da apostila gravava pela conexão
(``conn.execute``) e passava pela varredura sem ser vista. Os genéricos também:
um ``viewer`` publicava aviso e agendava e-mail em massa.
"""
from __future__ import annotations

import ast
import re
import unittest
from pathlib import Path

from src.core.operator import Operator
from src.services.constants import AppError
from tests.support.core_service_base import CoreServiceTestCase

SERVICOS = Path(__file__).resolve().parents[1] / "src" / "services"
VERBO = re.compile(r"^((create|update|delete|replace|save|add|close|set)_|_(insert|update|delete|set_active)$)")
SQL_QUE_GRAVA = re.compile(r"^\s*(INSERT|UPDATE|DELETE|REPLACE)\b", re.IGNORECASE)
ISENTOS = {
    "dashboard_service.py::CommunicationService.dispatch_due_scheduled_messages": "fila do relógio do app: quem autorizou foi quem agendou",
    "column_layout_service.py::ColumnLayoutService.remember": "largura de coluna: preferência de tela do próprio usuário",
    "security_service.py::SecurityService.audit": "é a própria trilha de auditoria (inclusive da recusa)",
    "security_service.py::SecurityService.login": "vem antes do operador: é o login que o define",
    "security_service.py::SecurityService.set_first_password": "primeiro acesso, antes do login; só aceita usuário ainda sem senha",
    "security_service.py::SecurityService.change_password": "troca da própria senha na tela de login, conferindo a atual",
    "qr_result_service.py::QRResultService.submit_result": "entrada pública do QR, autorizada pelo token da mesa",
    "pairing_service.py::PairingService.tiebreak_report": "relatório: grava só o cache dos componentes de desempate",
}


def _sql_que_grava(no: ast.AST) -> bool:
    if isinstance(no, ast.Constant) and isinstance(no.value, str):
        return bool(SQL_QUE_GRAVA.match(no.value))
    if isinstance(no, ast.JoinedStr):  # f-string: vale o começo literal
        inicio = "".join(v.value for v in no.values if isinstance(v, ast.Constant) and isinstance(v.value, str))
        return bool(SQL_QUE_GRAVA.match(inicio))
    return False


def _grava(metodo: ast.FunctionDef) -> bool:
    if any(isinstance(d, ast.Name) and d.id == "atomic" for d in metodo.decorator_list):
        return True
    # Conta o ``self.db.<verbo>_*`` chamado ou só referenciado (passado a um
    # ajudante comum, como ``save_record``): nos dois casos o método grava.
    for no in ast.walk(metodo):
        if _sql_que_grava(no):
            return True
        if isinstance(no, ast.Attribute):
            alvo = no.value
            if (
                isinstance(alvo, ast.Attribute) and alvo.attr == "db"
                and isinstance(alvo.value, ast.Name) and alvo.value.id == "self"
                and (VERBO.match(no.attr) or no.attr == "transaction")
            ):
                return True
    return False


def _checa(metodo: ast.FunctionDef) -> bool:
    for decorador in metodo.decorator_list:
        if isinstance(decorador, ast.Call) and isinstance(decorador.func, ast.Name) and decorador.func.id == "requires":
            return True
    return any(
        isinstance(no, ast.Call)
        and (
            (isinstance(no.func, ast.Name) and no.func.id == "require_permission")
            or (isinstance(no.func, ast.Attribute) and no.func.attr == "require_permission")
        )
        for no in ast.walk(metodo)
    )


def gravam_sem_checar() -> list[str]:
    achados = []
    for arquivo in sorted(SERVICOS.rglob("*.py")):
        if "gacrux" in arquivo.parts:
            continue
        for classe in (n for n in ast.parse(arquivo.read_text(encoding="utf-8")).body if isinstance(n, ast.ClassDef)):
            for metodo in classe.body:
                if isinstance(metodo, ast.FunctionDef) and not metodo.name.startswith("_") and _grava(metodo) and not _checa(metodo):
                    achados.append(f"{arquivo.relative_to(SERVICOS).as_posix()}::{classe.name}.{metodo.name}")
    return achados


class VarreduraTest(unittest.TestCase):
    def test_todo_metodo_que_grava_checa_permissao(self) -> None:
        self.assertEqual([], [m for m in gravam_sem_checar() if m not in ISENTOS])

    def test_gravar_por_referencia_tambem_conta(self) -> None:
        """Passar ``self.db.update_x`` a um ajudante é gravar, como chamá-lo direto.

        Sem isso, juntar cópias num ajudante comum tiraria o método da varredura
        — e o ``@requires`` dele poderia sumir sem nenhum teste reclamar.
        """
        fonte = (
            "def save_plan(self, data, plan_id=None):\n"
            "    return save_record(data, plan_id, get=self.db.get_plan,\n"
            "                       create=self.db.create_plan, update=self.db.update_plan)\n"
        )
        generico = "def save_aviso(self, data):\n    return self.db._insert('announcements', data)\n"
        self.assertTrue(_grava(ast.parse(generico).body[0]))
        so_leitura = "def ver(self, plan_id):\n    return mostrar(self.db.get_plan, plan_id)\n"
        self.assertTrue(_grava(ast.parse(fonte).body[0]))
        self.assertFalse(_grava(ast.parse(so_leitura).body[0]))

    def test_isencao_que_nao_precisa_mais_sai_da_lista(self) -> None:
        self.assertEqual(set(), set(ISENTOS) - set(gravam_sem_checar()), "a isenção só encolhe")

    def test_tela_nao_grava_direto_no_banco(self) -> None:
        """A tela passa pelo serviço — senão a permissão dele não vale nada.

        Fica de fora só ``save_app_settings``: preferência de tela e
        configuração do aplicativo, que as próprias telas de configuração
        protegem.
        """
        escrita = re.compile(
            r"(?:self|host)(?:\.host)?\.db\.((?:create|update|delete|replace|save|add|close|set|insert|"
            r"remove|mark|upsert|toggle|record|apply|register)_\w*)\("
        )
        achados = []
        for arquivo in sorted((SERVICOS.parent / "ui").rglob("*.py")):
            for numero, linha in enumerate(arquivo.read_text(encoding="utf-8").splitlines(), start=1):
                for chamada in escrita.findall(linha):
                    if chamada != "save_app_settings":
                        achados.append(f"{arquivo.name}:{numero}: {chamada}")
        self.assertEqual([], achados)


class _ComPapel(CoreServiceTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.jogadores = self._create_players(4)
        self.rodada = self.service.generate_next_round(self.tournament_id)
        self.mesa = next(p for p in self.db.get_pairings_for_round(self.rodada["id"]) if not p["is_bye"])

    def _como(self, papel: str) -> None:
        self.db.set_operator(Operator(user_id=9, name=f"u_{papel}", role=papel))


class ViewerNaoGravaTest(_ComPapel):
    def _recusa(self, chamada) -> None:
        with self.assertRaisesRegex(AppError, "Permissão negada"):
            chamada()

    def test_resultado_e_adiamento(self) -> None:
        self._como("viewer")
        self._recusa(lambda: self.service.update_result(self.tournament_id, int(self.mesa["id"]), "1-0"))
        self._recusa(lambda: self.service.postpone_pairing(self.tournament_id, int(self.mesa["id"]), "chuva"))
        mesa = next(p for p in self.db.get_pairings_for_round(self.rodada["id"]) if p["id"] == self.mesa["id"])
        self.assertEqual("", mesa["result"] or "")
        self.assertFalse(mesa.get("postponed"))

    def test_aprovar_qr(self) -> None:
        token = self.qr_result_service.result_url_for_pairing(self.tournament_id, int(self.mesa["id"]))
        envio = self.qr_result_service.submit_result(token["token"], "1-0", submitter="Mesa 1")
        self._como("viewer")
        self._recusa(lambda: self.qr_result_service.approve_submission(int(envio["id"])))
        self.assertEqual("submitted", self.db.get_result_submission(int(envio["id"]))["status"])

    def test_excluir_torneio_e_lancamento(self) -> None:
        lancamento = self.finance_service.save_transaction(
            {"transaction_type": "income", "description": "Inscrição", "amount": "50", "transaction_date": "2026-11-01"}
        )
        self._como("viewer")
        self._recusa(lambda: self.tournament_service.delete_tournament(self.tournament_id))
        self._recusa(lambda: self.finance_service.delete_transaction(lancamento))
        self.assertIsNotNone(self.db.get_tournament(self.tournament_id))
        self.assertIn(lancamento, [t["id"] for t in self.finance_service.list_transactions()])

    def test_ajuste_de_pontos(self) -> None:
        self._como("viewer")
        self._recusa(
            lambda: self.service.add_point_adjustment(
                self.tournament_id, {"round_number": 1, "player_id": self.jogadores[0], "match_points": 1.0, "reason": "x"}
            )
        )
        self.assertEqual([], self.db.list_point_adjustments(self.tournament_id))

    def test_a_recusa_fica_na_auditoria_global(self) -> None:
        self._como("viewer")
        self._recusa(lambda: self.service.update_result(self.tournament_id, int(self.mesa["id"]), "1-0"))
        (registro,) = self.db.list_audit_logs(action="permission_denied")
        self.assertEqual(("u_viewer", "viewer"), (registro["actor"], registro["role"]))
        self.assertIn("tournament_write", registro["description"])


class ArbitroTest(_ComPapel):
    def test_arbitro_exclui_rodada_mas_nao_o_torneio(self) -> None:
        self._como("arbiter")
        self.service.delete_generated_round(self.tournament_id, int(self.rodada["id"]))
        self.assertEqual([], self.db.list_rounds(self.tournament_id))
        with self.assertRaisesRegex(AppError, "Permissão negada"):
            self.tournament_service.delete_tournament(self.tournament_id)

    def test_arbitro_lanca_resultado(self) -> None:
        self._como("arbiter")
        self.service.update_result(self.tournament_id, int(self.mesa["id"]), "1-0")
        mesas = self.db.get_pairings_for_round(int(self.rodada["id"]))
        self.assertEqual("1-0", next(m for m in mesas if m["id"] == self.mesa["id"])["result"])

    def test_arbitro_lanca_ajuste_com_auditoria_junto(self) -> None:
        self._como("arbiter")
        ajuste = self.service.add_point_adjustment(
            self.tournament_id, {"round_number": 1, "player_id": self.jogadores[0], "match_points": 1.0, "reason": "x"},
            "J0 +1",
        )
        (evento,) = self.db.list_audit_events(self.tournament_id, action="point_adjustment_added")
        self.assertEqual((ajuste, "u_arbiter"), (evento["entity_id"], evento["actor"]))

    def test_ajuste_sem_trilha_nao_fica(self) -> None:
        """Ajuste e auditoria entram juntos (RG2-25): sem trilha, o ajuste não fica.

        Antes a tela gravava o ajuste e engolia a falha da auditoria — o ponto
        mexia na classificação sem rastro.
        """
        from unittest import mock

        self._como("arbiter")
        with mock.patch.object(self.db, "create_audit_event", side_effect=RuntimeError("banco ocupado")):
            with self.assertRaises(RuntimeError):
                self.service.add_point_adjustment(
                    self.tournament_id, {"round_number": 1, "player_id": self.jogadores[0], "match_points": 1.0}
                )
        self.assertEqual([], self.db.list_point_adjustments(self.tournament_id))


if __name__ == "__main__":
    unittest.main()
