"""Painel do árbitro, Disparo em massa e aba Avançado numa janela pequena.

Os tamanhos são os do defeito: 1366x768 com a interface a 120%, 1024x700 a 100%
e 1280x760, onde a caixa da mensagem do disparo sumia.
"""
from __future__ import annotations

from typing import Any

import customtkinter as ctk
import pytest

from src.ui.i18n import t
from tests.support.janela import JanelaTestCase, descendentes
from tests.support.recorte import area_visivel, cabe_ou_rola, redimensiona


@pytest.mark.gui
class CabeNaJanelaTest(JanelaTestCase):
    def _torneio(self) -> None:
        torneio = self.app.tournament_service.create_tournament(
            {"name": "Aberto", "rounds_count": "3", "bye_points": "1"}
        )
        self.app._set_current_tournament(torneio)

    def _aba(self, nome: str) -> Any:
        abas = next(w for w in descendentes(self.app.content) if isinstance(w, ctk.CTkTabview))
        abas.set(nome)
        self.app.update()
        return abas.tab(nome)

    def _acoes(self) -> list[Any]:
        """Tudo o que se clica na coluna "Ações rápidas"."""
        coluna = self.app._arbitration_action_buttons["show_export"].master
        return [
            w for w in descendentes(coluna)
            if isinstance(w, (ctk.CTkButton, ctk.CTkOptionMenu, ctk.CTkCheckBox))
        ]

    def test_acoes_rapidas_do_painel_se_alcancam(self) -> None:
        self._torneio()
        for tamanho, escala in (("1366x768", 120), ("1024x700", 100)):
            redimensiona(self.app, tamanho, escala)
            self.app.show_arbitration_panel()
            self.app.update()
            acoes = self._acoes()
            self.assertGreaterEqual(len(acoes), 20)
            for acao in acoes:
                nome = acao.get() if isinstance(acao, ctk.CTkOptionMenu) else acao.cget("text")
                with self.subTest(tamanho, acao=nome):
                    self.assertTrue(cabe_ou_rola(acao, self.app), area_visivel(acao, self.app))
                    if isinstance(acao, ctk.CTkButton):
                        rotulo = acao._text_label
                        self.assertLessEqual(rotulo.winfo_reqwidth(), rotulo.winfo_width(), "rótulo cortado")

    def test_a_atualizacao_automatica_nao_volta_a_rolagem_ao_topo(self) -> None:
        self._torneio()
        redimensiona(self.app, "1024x700", 100)
        self.app.show_arbitration_panel()
        self.app.update()
        self.app.arbitration_actions_panel._parent_canvas.yview_moveto(1.0)
        self.app.update()
        antes = self.app.arbitration_actions_panel._parent_canvas.yview()[0]
        self.assertGreater(antes, 0)
        self.app._arbitration_auto_refresh()._tick()
        self.app.update()
        self.assertAlmostEqual(antes, self.app.arbitration_actions_panel._parent_canvas.yview()[0], places=2)
        self.app.show_arbitration_panel()  # aberto pelo árbitro, começa do alto
        self.app.update()
        self.assertEqual(0, self.app.arbitration_actions_panel._parent_canvas.yview()[0])

    def test_disparo_em_massa_mostra_a_mensagem_o_envio_e_as_falhas(self) -> None:
        for assunto in ("Mensalidade", "Aula de sábado"):
            self.app.communication_service.schedule_email(assunto, "Oi", "2999-01-01 08:00")
        with self.db.connect() as conn:
            conn.execute("UPDATE scheduled_messages SET status = 'failed', error = 'SMTP recusou'")
        for tamanho, escala in (("1280x760", 100), ("1366x768", 120)):
            redimensiona(self.app, tamanho, escala)
            self.app.show_communication()
            aba = self._aba("Disparo em massa")
            caixa = next(w for w in descendentes(aba) if isinstance(w, ctk.CTkTextbox))
            botoes = {
                w.cget("text"): w for w in descendentes(aba) if isinstance(w, ctk.CTkButton)
            }
            alvos = {"mensagem": caixa, **{n: botoes[n] for n in ("Enviar / Agendar", "Tentar de novo", "Descartar")}}
            for nome, alvo in alvos.items():
                with self.subTest(tamanho, alvo=nome):
                    self.assertTrue(cabe_ou_rola(alvo, self.app), area_visivel(alvo, self.app))
            with self.subTest(tamanho, alvo="altura da mensagem"):
                self.assertGreaterEqual(caixa.winfo_height(), 140 * escala // 100)

    def test_exercicios_com_a_lista_aberta_mantem_as_tabelas(self) -> None:
        redimensiona(self.app, "1366x768", 120)
        self.app.show_exercises()
        tela = self.app._exercises_view
        self.escreve(tela.list_name_entry, "Finais de torre e peão")
        self.clica(t("exercises.list.action.save"))
        self.assertEqual([], self.erros)
        # 79 e 77 px antes de o botão dizer "Salvar alterações de ..."; com ele
        # dentro da faixa dos campos, cada campo ia para uma linha e sobravam 20.
        for nome, tabela in (("listas", tela.lists_tree), ("exercícios da lista", tela.items_tree)):
            with self.subTest(nome):
                self.assertGreaterEqual(tabela.winfo_height(), 75)
        botao = tela.list_save_label.button
        self.assertIn("Salvar alterações de Finais", botao.cget("text"))
        self.assertTrue(cabe_ou_rola(botao, self.app))
        self.assertLessEqual(botao._text_label.winfo_reqwidth(), botao._text_label.winfo_width())

    def test_ajuda_da_aba_avancado_nao_sai_cortada(self) -> None:
        self._torneio()
        for tamanho, escala in (("1366x768", 120), ("1024x700", 100)):
            redimensiona(self.app, tamanho, escala)
            self.app.show_tournament_settings()
            aba = self._aba("Avançado")
            for chave in ("section_help", "check_help"):
                texto = t(f"tournament_settings.dangerous.{chave}")
                rotulo = next(
                    w for w in descendentes(aba) if isinstance(w, ctk.CTkLabel) and w.cget("text") == texto
                )
                with self.subTest(tamanho, texto=chave):
                    self.assertLessEqual(rotulo.winfo_reqwidth(), area_visivel(rotulo, self.app)[0])
