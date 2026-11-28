"""RG2-36 — fluxos do árbitro ainda com atrito (Fase 5), um teste de janela por item.

Mesma base do ``test_ui_rgs26_20_34_arbitro``: 6 jogadores, R1 e R2 fechadas,
R3 gerada sem resultados. O menu de contexto do Tk é modal no Windows
(``tk_popup`` só volta quando o menu fecha), então os testes trocam o
``popup_menu`` da tela por um que guarda os itens — o que o árbitro veria — e
executam o item escolhido, como o clique faria.
"""
from __future__ import annotations

from tkinter import TclError
from typing import Any

import pytest

from src.ui.app import AlbericusApp
from src.ui.components.search_combo import SearchCombo
from src.ui.screens.pairing_results import view as rodadas_view
from src.ui.screens.player_actions.dialogs import WithdrawDialog
from tests.support.core_service_base import CoreServiceTestCase
from tests.support.ctk_cleanup import cancel_pending_callbacks, create_tk_window, release_dead_ctk_windows
from tests.support.login import entrar_como_admin
from tests.test_ui_rgs26_20_34_arbitro import _ArbitroBase

pytestmark = pytest.mark.gui


def _item(itens: list[Any], rotulo_comeca: str) -> Any:
    for item in itens:
        if item is not None and str(item[0]).startswith(rotulo_comeca):
            return item[1]
    raise AssertionError(f"item {rotulo_comeca!r} ausente em {[i and i[0] for i in itens]}")


class _MenuCapturado(_ArbitroBase):
    def setUp(self) -> None:
        super().setUp()
        self.menus: list[list[Any]] = []
        original = rodadas_view.popup_menu

        def capturar(_widget: Any, itens: list[Any], _x: int, _y: int) -> None:
            self.menus.append(itens)

        rodadas_view.popup_menu = capturar
        self.addCleanup(setattr, rodadas_view, "popup_menu", original)

    def _clique_direito(self, item: str) -> None:
        tree = self.app.pairing_tree
        x, y, _w, _h = tree.bbox(item)
        tree.event_generate("<Button-3>", x=x + 5, y=y + 5)
        self.app.update()


class MenuDoJogadorNaMesaTest(_MenuCapturado):
    """Item 2 (F5.1): clique direito na mesa mostra as ações dos dois jogadores."""

    def test_clique_direito_mostra_retirar_das_brancas_e_abre_o_dialogo_dele(self) -> None:
        self._abrir_rodadas(3)
        item = self.app.pairing_tree.get_children()[1]
        mesa = self.app.pairing_detail_map[item]

        self._clique_direito(item)

        self.assertEqual(1, len(self.menus), "o clique direito devia abrir o menu da mesa")
        itens = self.menus[0]
        self.assertTrue(callable(_item(itens, "Corrigir resultado")))
        brancas = _item(itens, "Brancas: ")
        pretas = _item(itens, "Pretas: ")
        self.assertIsInstance(brancas, list)
        self.assertIsInstance(pretas, list)
        rotulo_brancas = next(i[0] for i in itens if i and str(i[0]).startswith("Brancas: "))
        self.assertIn(mesa["white_display_name"], rotulo_brancas)

        _item(brancas, "Retirar do torneio")()
        self.app.update()

        dialogo = self.app.pairing_player_actions.last_dialog
        self.assertIsInstance(dialogo, WithdrawDialog)
        self.assertEqual(int(mesa["white_player_id"]), dialogo.player_id)
        dialogo.window.close()

    def test_corrigir_resultado_do_menu_abre_o_dialogo_da_mesa_clicada(self) -> None:
        self._abrir_rodadas(2)
        item = self.app.pairing_tree.get_children()[1]
        abertos: list[int] = []
        self.app._result_corrections = lambda: type(
            "Fake", (), {"open": lambda _s, pid, **_kw: abertos.append(pid)}
        )()

        self._clique_direito(item)
        _item(self.menus[0], "Corrigir resultado")()

        self.assertEqual([int(self.app.pairing_row_map[item])], abertos)

    def test_ctrl_e_continua_abrindo_a_correcao_direto(self) -> None:
        """RGS-20: o caminho de 3 ações segue pelo Ctrl+E, sem menu no meio."""
        self._abrir_rodadas(2)
        self._selecionar_mesa(0)
        abertos: list[int] = []
        self.app._result_corrections = lambda: type(
            "Fake", (), {"open": lambda _s, pid, **_kw: abertos.append(pid)}
        )()
        tree = self.app.pairing_tree
        self.app.focus_force()
        tree.focus_set()
        self.app.update()
        tree.event_generate("<Control-e>")
        self.app.update()

        self.assertEqual(1, len(abertos))
        self.assertEqual([], self.menus)


class RetirarComMesaAbertaTest(_ArbitroBase):
    """Item 1 (F5.2): retirar quem ainda está numa mesa sem resultado oferece o W.O."""

    def _abrir_retirada(self) -> tuple[Any, dict[str, Any]]:
        self._abrir_rodadas(3)
        mesa = self.db.get_pairings_for_round(self.round_ids[2])[0]
        dialogo = self.app.pairing_player_actions.open_withdraw(int(mesa["white_player_id"]))
        self.app.update()
        return dialogo, dict(mesa)

    def test_mostra_a_mesa_aberta_e_com_a_opcao_marcada_lanca_o_wo(self) -> None:
        dialogo, mesa = self._abrir_retirada()
        self.assertIn(
            f"A mesa {mesa['board_number']} da rodada 3 continua sem resultado",
            dialogo.open_board_label.cget("text"),
        )
        self.assertEqual("Lançar W.O. e retirar", dialogo.walkover_check.cget("text"))
        self.assertEqual(1, dialogo.walkover_check.get(), "a opção nasce marcada")
        dialogo.reason.insert(0, "passou mal e foi embora")
        dialogo.confirm()
        self.app.update()

        self.assertTrue(dialogo.done)
        self.assertEqual("0F-1F", self.db.get_pairing(int(mesa["id"]))["result"])
        self.assertEqual("withdrawn", self.db.get_player(int(mesa["white_player_id"]))["player_status"])
        self.assertEqual(1, len(self._eventos("absence_walkover")))

    def test_sem_a_opcao_a_mesa_continua_aberta(self) -> None:
        dialogo, mesa = self._abrir_retirada()
        dialogo.walkover_check.deselect()
        dialogo.reason.insert(0, "passou mal e foi embora")
        dialogo.confirm()
        self.app.update()

        self.assertTrue(dialogo.done)
        self.assertEqual("", self.db.get_pairing(int(mesa["id"]))["result"] or "")
        self.assertEqual("withdrawn", self.db.get_player(int(mesa["white_player_id"]))["player_status"])

    def test_recusa_da_retirada_nao_deixa_o_wo_gravado(self) -> None:
        """W.O. e retirada são uma operação só: sem motivo, nenhum dos dois entra."""
        dialogo, mesa = self._abrir_retirada()
        dialogo.confirm()
        self.app.update()

        self.assertFalse(dialogo.done)
        self.assertEqual("", self.db.get_pairing(int(mesa["id"]))["result"] or "")
        dialogo.window.close()

    def test_sem_mesa_aberta_nao_ha_aviso(self) -> None:
        self._abrir_rodadas(3)
        mesa = self.db.get_pairings_for_round(self.round_ids[2])[0]
        self.app.pairing_service.update_result(self.tournament_id, int(mesa["id"]), "1-0")
        dialogo = self.app.pairing_player_actions.open_withdraw(int(mesa["white_player_id"]))
        self.app.update()
        self.assertIsNone(dialogo.walkover_check)
        self.assertEqual("", dialogo.open_board_label.cget("text"))
        dialogo.window.close()


class _PainelBase(_ArbitroBase):
    JOGADORES = 12

    def _abrir_painel(self) -> Any:
        self.app.show_arbitration_panel()
        self.app.update()
        return self.app.arbitration_pending_tree

    def _linha_da_mesa(self, tabela: Any, numero: int) -> str:
        for iid in tabela.get_children():
            if str(tabela.item(iid, "values")[0]) == str(numero):
                return str(iid)
        raise AssertionError(f"mesa {numero} não está na lista do painel")


class DesfazerNoPainelTest(_PainelBase):
    """Item 3: o lançamento pelo painel tem o mesmo "Desfazer" da tela Rodadas."""

    def test_lancar_pelo_painel_mostra_toast_com_desfazer_que_volta_a_mesa_a_pendente(self) -> None:
        toasts: list[tuple[str, Any]] = []
        self.app._show_toast = lambda msg, *a, action=None, **kw: toasts.append((str(msg), action))
        tabela = self._abrir_painel()
        linha = self._linha_da_mesa(tabela, 2)
        pairing_id = self.app.arbitration_pending_row_map[linha]
        tabela.selection_set(linha)

        self.app._save_arbitration_panel_result("1-0")
        self.app.update()

        self.assertEqual("1-0", self.db.get_pairing(pairing_id)["result"])
        com_acao = [(m, a) for m, a in toasts if a is not None]
        self.assertEqual(1, len(com_acao), toasts)
        mensagem, (rotulo, desfazer) = com_acao[0]
        self.assertIn("Mesa 2", mensagem)
        self.assertIn("Desfazer", rotulo)

        desfazer()
        self.app.update()

        self.assertEqual("", self.db.get_pairing(pairing_id)["result"] or "")
        # O painel foi remontado: a mesa voltou para a lista de pendentes.
        self.assertIn(pairing_id, self.app.arbitration_pending_row_map.values())


class DuploCliqueNoPainelTest(_PainelBase):
    """Item 4: duplo clique numa mesa do painel abre Rodadas NESSA mesa."""

    def test_duplo_clique_na_mesa_5_seleciona_a_mesa_5_em_rodadas(self) -> None:
        tabela = self._abrir_painel()
        linha = self._linha_da_mesa(tabela, 5)
        pairing_id = self.app.arbitration_pending_row_map[linha]
        x, y, _w, _h = tabela.bbox(linha)

        # O Tk não gera "<Double-1>"; dois cliques no mesmo instante viram um. O
        # segundo aperto já troca de tela (a tabela do painel some): sem soltar.
        tabela.event_generate("<ButtonPress-1>", x=x + 5, y=y + 5, time=1000)
        tabela.event_generate("<ButtonRelease-1>", x=x + 5, y=y + 5, time=1001)
        tabela.event_generate("<ButtonPress-1>", x=x + 5, y=y + 5, time=1002)
        self.app.update()

        selecionadas = self.app.pairing_tree.selection()
        self.assertEqual(1, len(selecionadas))
        self.assertEqual(pairing_id, self.app.pairing_row_map[selecionadas[0]])
        self.assertEqual("5", str(self.app.pairing_tree.item(selecionadas[0], "values")[0]))


class TrocarJogadorIndividualTest(_ArbitroBase):
    """Item 5: a troca de jogador escolhe pelo nome digitado, como os seletores do painel."""

    def test_troca_individual_tem_busca(self) -> None:
        alvo = int(self.db.create_player(self.tournament_id, name="Zacarias Ximenes", rating=1500))
        self._abrir_rodadas(3)
        item = self._selecionar_mesa(0)
        mesa = self.app.pairing_detail_map[item]
        erros: list[str] = []
        self.app._show_error = lambda exc, *a, **kw: erros.append(str(exc))

        dialogo = self.app._board_swaps().open_player_swap()
        self.app.update()
        self.assertIsInstance(dialogo.player_option, SearchCombo)
        dialogo.player_option.set("ximenes")
        dialogo.reason_entry.insert(0, "Árbitro corrigiu a mesa")
        dialogo.apply()
        self.app.update()

        self.assertEqual([], erros)
        self.assertEqual(alvo, int(self.db.get_pairing(int(mesa["id"]))["white_player_id"]))


class TrocarJogadorPorEquipesTest(CoreServiceTestCase):
    """Item 5: a troca por equipes pede motivo (RGS-16) e tem busca."""

    def setUp(self) -> None:
        super().setUp()
        self.tid, equipes = self._create_team_tournament(teams_count=2, boards_count=2)
        self.reserva = int(self.db.create_player(self.tid, name="Reserva Ximenes", rating=1500))
        self.team_service.add_player(equipes[0], self.reserva, board_number="", role="reserve")
        rodada = self.service.generate_next_round(self.tid)
        partida = self.db.list_team_matches_for_round(int(rodada["id"]))[0]
        jogadores_da_equipe = {
            int(j["player_id"]) for j in self.db.list_team_players(equipes[0], active_only=True)
        }
        self.tabuleiro = next(
            b for b in self.db.list_team_boards(int(partida["id"]))
            if int(b["white_player_id"]) in jogadores_da_equipe
        )
        try:
            self.app = create_tk_window(lambda: AlbericusApp(db=self.db))
        except TclError as exc:
            self.skipTest(f"Tk indisponivel: {exc}")
        self.app.current_tournament_id = self.tid
        entrar_como_admin(self.app.security_service)
        if hasattr(self.app, "login_frame"):
            self.app.login_frame.destroy()
            self.app._build_menu()
            self.app._build_statusbar()
            self.app._build_content()
        self.erros: list[str] = []
        self.app._show_error = lambda exc, *a, **kw: self.erros.append(str(exc))
        self.app.show_pairings()
        self.app.update()
        for iid, detalhe in self.app.pairing_detail_map.items():
            if detalhe.get("row_type") == "team_board" and int(detalhe["id"]) == int(self.tabuleiro["id"]):
                self.app.pairing_tree.selection_set(iid)
                break
        self.app.update()

    def tearDown(self) -> None:
        if hasattr(self, "app"):
            cancel_pending_callbacks(self.app)
            self.app.destroy()
            release_dead_ctk_windows()
        super().tearDown()

    def _abrir(self) -> Any:
        dialogo = self.app._board_swaps().open_team_player_swap()
        self.app.update()
        self.assertIsInstance(dialogo.player_option, SearchCombo)
        dialogo.player_option.set("Ximenes")
        return dialogo

    def test_sem_motivo_aplicar_recusa(self) -> None:
        dialogo = self._abrir()
        dialogo.apply()
        self.app.update()

        self.assertTrue(any("motivo" in erro.casefold() for erro in self.erros), self.erros)
        atual = self.db.get_team_board(int(self.tabuleiro["id"]))
        self.assertEqual(int(self.tabuleiro["white_player_id"]), int(atual["white_player_id"]))
        self.assertTrue(dialogo.winfo_exists(), "a recusa não fecha o diálogo")
        dialogo.close()

    def test_com_motivo_troca_e_o_motivo_vai_para_a_substituicao(self) -> None:
        dialogo = self._abrir()
        dialogo.reason_entry.insert(0, "Titular chegou atrasado")
        dialogo.apply()
        self.app.update()

        self.assertEqual([], self.erros)
        atual = self.db.get_team_board(int(self.tabuleiro["id"]))
        self.assertEqual(self.reserva, int(atual["white_player_id"]))
        (troca,) = self.db.list_team_substitution_events(self.tid)
        self.assertEqual("Titular chegou atrasado", troca["reason"])


class RejeitarQrTest(_ArbitroBase):
    """Item 6: rejeitar um envio do QR pede confirmação; cancelar não muda o envio."""

    def setUp(self) -> None:
        super().setUp()
        mesa = self.db.get_pairings_for_round(self.round_ids[2])[0]
        self.mesa = dict(mesa)
        token = self.app.qr_result_service.result_url_for_pairing(self.tournament_id, int(mesa["id"]))
        self.envio = int(self.app.qr_result_service.submit_result(token["token"], "1-0")["id"])
        self.perguntas: list[str] = []
        self.resposta = False

        def confirmar(titulo: str, mensagem: str, **_kw: Any) -> bool:
            self.perguntas.append(f"{titulo}\n{mensagem}")
            return self.resposta

        self.app._confirm_action = confirmar

    def _status(self) -> str:
        return str(self.db.get_result_submission(self.envio)["status"])

    def test_cancelar_a_confirmacao_nao_rejeita(self) -> None:
        self.app._reject_qr_submission(self.envio)
        self.app.update()

        self.assertEqual(1, len(self.perguntas))
        self.assertIn(f"mesa {self.mesa['board_number']}", self.perguntas[0])
        self.assertEqual("submitted", self._status())

    def test_confirmar_rejeita(self) -> None:
        self.resposta = True
        self.app._reject_qr_submission(self.envio)
        self.app.update()

        self.assertEqual(1, len(self.perguntas))
        self.assertEqual("rejected", self._status())


class CursorDepoisDeSalvarTest(_ArbitroBase):
    """Item 7: botão e teclado deixam o cursor na mesma linha — a seguinte.

    Mesa do meio selecionada, com a de cima ainda pendente: o botão levava o
    cursor para a primeira pendente (a de cima) e o teclado, para a de baixo.
    """

    JOGADORES = 8

    def _preparar(self) -> list[str]:
        self._abrir_rodadas(3)
        linhas = list(self.app.pairing_tree.get_children())
        self._selecionar_mesa(1)
        return linhas

    def _linha_selecionada(self) -> int:
        linhas = list(self.app.pairing_tree.get_children())
        return linhas.index(self.app.pairing_tree.selection()[0])

    def test_pelo_botao(self) -> None:
        self._preparar()
        self.app.result_option.set("1-0")
        botao = next(
            w for w in _todos(self.app) if getattr(w, "cget", None) and _texto(w) == "Salvar resultado"
        )
        botao.invoke()
        self.app.update()
        self.assertEqual(2, self._linha_selecionada())

    def test_pelo_teclado(self) -> None:
        self._preparar()
        self.app._quick_save_result("1-0")
        self.app.update()
        self.assertEqual(2, self._linha_selecionada())

    def test_pelo_enter(self) -> None:
        self._preparar()
        self.app.result_option.set("0-1")
        self.app._save_selected_result_from_tree()
        self.app.update()
        self.assertEqual(2, self._linha_selecionada())


def _todos(widget: Any) -> list[Any]:
    filhos = list(widget.winfo_children())
    for filho in list(filhos):
        filhos.extend(_todos(filho))
    return filhos


def _texto(widget: Any) -> str:
    try:
        return str(widget.cget("text"))
    except Exception:  # noqa: BLE001 — widget sem texto
        return ""
