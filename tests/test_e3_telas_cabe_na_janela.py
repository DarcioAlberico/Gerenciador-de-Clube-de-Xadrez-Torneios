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
from tests.support.rodada_aberta import rodada_individual, rodada_por_equipes, torneio


@pytest.mark.gui
class CabeNaJanelaTest(JanelaTestCase):
    def _torneio(self) -> None:
        self.app._set_current_tournament(torneio(self.app))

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
                        # 1 px é o arredondamento do botão, que acontece com espaço de sobra.
                        self.assertLessEqual(rotulo.winfo_reqwidth(), rotulo.winfo_width() + 1, "rótulo cortado")

    def test_resultados_do_painel_se_alcancam_e_a_tabela_aparece(self) -> None:
        """"0F-1F" e "0F-0F" ficavam atrás das "Ações rápidas" ou abaixo da janela."""
        individual, equipes = rodada_individual(self.app), rodada_por_equipes(self.app)
        esperados = {"1-0", "1/2", "0-1", "Limpar", "1F-0F", "0F-1F", "0F-0F"}
        for tamanho, escala in (("1366x768", 100), ("1366x768", 120), ("1024x700", 100), ("1280x760", 100)):
            redimensiona(self.app, tamanho, escala)
            for aberto, rotulos in ((individual, esperados | {"Adiar", "Retomar"}), (equipes, esperados)):
                self.app._set_current_tournament(aberto)
                self.app.show_arbitration_panel()
                self.app.update()
                botoes = {
                    w.cget("text"): w
                    for w in descendentes(self.app.content)
                    if isinstance(w, ctk.CTkButton)
                }
                self.assertLessEqual(rotulos, set(botoes))
                for rotulo in sorted(rotulos):
                    with self.subTest(tamanho, escala=escala, torneio=aberto, botao=rotulo):
                        self.assertTrue(cabe_ou_rola(botoes[rotulo], self.app), area_visivel(botoes[rotulo], self.app))
                with self.subTest(tamanho, escala=escala, torneio=aberto, alvo="tabela"):
                    tabela = self.app.arbitration_pending_tree
                    cabe_ou_rola(tabela, self.app)  # rola até ela
                    terceira = tabela.bbox(tabela.get_children()[2])
                    self.assertTrue(terceira)
                    self.assertGreaterEqual(area_visivel(tabela, self.app)[1], terceira[1] + terceira[3])
                    for nomes in ("white", "black"):
                        self.assertGreaterEqual(tabela.column(nomes, "width"), 120, nomes)
                with self.subTest(tamanho, escala=escala, torneio=aberto, alvo="busca"):
                    busca = self.app.arbitration_pending_query_entry
                    self.assertTrue(cabe_ou_rola(busca, self.app))
                    no_ponto = self.app.winfo_containing(busca.winfo_rootx() + 20, busca.winfo_rooty() + 10)
                    self.assertTrue(str(no_ponto).startswith(str(busca)), f"coberta por {no_ponto}")

    def test_remontar_o_painel_nao_volta_a_rolagem_ao_topo(self) -> None:
        """A atualização automática e cada resultado lançado remontam a tela."""
        redimensiona(self.app, "1366x768", 120)
        self.app._set_current_tournament(rodada_individual(self.app))
        self.app.show_arbitration_panel()
        self.app.update()

        def rolagens() -> list[float]:
            colunas = (self.app.arbitration_actions_panel, self.app.arbitration_pending_panel)
            return [coluna._parent_canvas.yview()[0] for coluna in colunas]

        for coluna in (self.app.arbitration_actions_panel, self.app.arbitration_pending_panel):
            coluna._parent_canvas.yview_moveto(1.0)
        self.app.update()
        antes = rolagens()
        self.assertGreater(min(antes), 0)
        self.app._arbitration_auto_refresh()._tick()
        self.app.update()
        for esperado, atual in zip(antes, rolagens(), strict=True):
            self.assertAlmostEqual(esperado, atual, places=2)
        self.app._save_arbitration_panel_result("")
        self.app.update()
        self.assertGreater(min(rolagens()), 0)
        self.app.show_players()
        self.app.show_arbitration_panel()  # aberto de outra tela, começa do alto
        self.app.update()
        self.assertEqual([0, 0], rolagens())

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
