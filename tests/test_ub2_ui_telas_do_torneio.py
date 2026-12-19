"""Ações do torneio que nenhum teste abria: entrada tardia, agenda, mata-mata e TRF."""
from __future__ import annotations

from pathlib import Path
from typing import Any
from unittest import mock

import pytest

from src.ui.screens.player_actions.controller import PlayerActionsController
from src.ui.screens.player_actions.late_entry import LateEntryDialog
from tests.support.janela import JanelaTestCase


@pytest.mark.gui
class TelasDoTorneioTest(JanelaTestCase):
    def _torneio(self, jogadores: int = 4, **dados: Any) -> int:
        torneio = self.app.tournament_service.create_tournament(
            {"name": "Aberto", "rounds_count": "3", "bye_points": "1", **dados}
        )
        for indice in range(jogadores):
            self.db.create_player(torneio, name=f"Jogador {indice + 1}", rating=2000 - indice)
        self.app._set_current_tournament(torneio)
        return torneio

    def _lista_fide(self) -> None:
        self.db.create_official_rating_snapshot_with_players(
            source="FIDE",
            list_date="2026-12-01",
            file_name="lista.txt",
            players=[{"external_id": "2100001", "fide_id": "2100001", "name": "Lima, Ana", "standard_rating": 2105,
                      "federation": "BRA"}],
        )

    # ---- Entrada tardia ---------------------------------------------------- #

    def test_busca_na_base_oficial_preenche_nome_e_rating(self) -> None:
        self._lista_fide()
        torneio = self._torneio()
        controlador = PlayerActionsController(self.db, self.app.pairing_service)
        dialogo = LateEntryDialog(self.app, controlador, torneio, on_done=lambda *_: None)
        self.addCleanup(dialogo.window.close)
        self.escreve(dialogo.official_id, "999")
        dialogo.lookup()
        self.assertIn("Nenhum jogador", dialogo.lookup_label.cget("text"))
        self.escreve(dialogo.official_id, "2100001")
        dialogo.lookup()
        self.assertEqual("2105", dialogo.rating.get())
        self.assertIn("Lima", dialogo.name.get())
        self.assertEqual("2100001", dialogo.payload()["fide_id"])

    # ---- Agenda ------------------------------------------------------------ #

    def test_preencher_agenda_respeita_o_dia_de_folga(self) -> None:
        self._torneio()
        self.app.show_tournament_settings()
        agenda = self.app._tournament_settings_view.schedule
        self.escreve(agenda.auto_entries["start_date"], "2027-01-10")
        self.escreve(agenda.auto_entries["first_time"], "09:00")
        agenda.same_day_check.deselect()
        agenda.refresh_rounds_per_day()
        self.escreve(agenda.auto_entries["rounds_per_day"], "1")
        agenda.rounds[1]["rest_day"].select()
        agenda.apply_auto_schedule()
        self.assertEqual([], self.erros)
        self.assertEqual(
            ["2027-01-10", "2027-01-12", "2027-01-13"], [agenda.rounds[n]["date"].get() for n in (1, 2, 3)]
        )
        self.assertEqual("09:00", agenda.rounds[3]["time"].get())

    def test_agenda_com_data_impossivel_e_recusada_sem_mexer_nas_rodadas(self) -> None:
        self._torneio()
        self.app.show_tournament_settings()
        agenda = self.app._tournament_settings_view.schedule
        antes = agenda.collect()
        self.escreve(agenda.auto_entries["start_date"], "31/02/2027")
        agenda.apply_auto_schedule()
        self.assertEqual(1, len(self.erros))
        self.assertEqual(antes, agenda.collect())

    # ---- Mata-mata --------------------------------------------------------- #

    def test_registrar_avanco_grava_quem_passou(self) -> None:
        torneio = self._torneio(2, rounds_count="1")
        self.db.save_tournament_settings(torneio, {"pairing_method": "knockout"})
        rodada = self.app.pairing_service.generate_next_round(torneio)
        (mesa,) = self.db.get_pairings_for_round(int(rodada["id"]))
        self.app.pairing_service.update_result(torneio, int(mesa["id"]), "1/2-1/2")
        self.app.pairing_service.close_round(torneio, int(rodada["id"]))
        self.app.current_round_id = int(rodada["id"])
        self.app.show_pairings()
        self.app.pairing_tree.selection_set(self.app.pairing_tree.get_children()[0])
        self.app._open_knockout_advancement_dialog()
        self.assertEqual([], self.erros)
        dialogo = next(w for w in self.app.winfo_children() if w.winfo_class() == "Toplevel")
        self.clica("Registrar", dialogo)
        self.assertEqual([], self.erros)
        self.assertIn("Avanço registrado.", self.avisos[-1])
        self.assertEqual(0, self.app.pairing_service.knockout_bracket(torneio)["pending"])

    # ---- Importar TRF ------------------------------------------------------ #

    def test_trf_exportado_volta_como_torneio_novo(self) -> None:
        torneio = self._torneio()
        servico = self.app.pairing_service
        rodada = servico.generate_next_round(torneio)
        for mesa in self.db.get_pairings_for_round(int(rodada["id"])):
            servico.update_result(torneio, int(mesa["id"]), "1-0")
        servico.close_round(torneio, int(rodada["id"]))
        arquivo = Path(self.temp_dir.name) / "aberto.trf"
        self.app.export_service.export_trf(torneio, arquivo)
        self.app.show_tournaments()
        with mock.patch("src.ui.screens.tournaments.view.filedialog.askopenfilename", return_value=str(arquivo)):
            self.app._tournament_list_view._import_trf()
        self.assertEqual([], self.erros)
        novo = self.app.current_tournament_id
        self.assertNotEqual(torneio, novo)
        self.assertEqual(4, len(self.db.list_players(novo)))
        self.assertEqual("closed", self.db.list_rounds(novo)[0]["status"])

    # ---- Cadastro a partir da base oficial --------------------------------- #

    def test_sair_do_campo_fide_so_completa_o_que_esta_vazio(self) -> None:
        self._lista_fide()
        self._torneio()
        self.app.show_players()
        tela = self.app._tournament_players_view
        self.escreve(tela.entries["name"], "Ana L.")
        self.escreve(tela.entries["fide_id"], "2100001")
        tela._autofill_from_official("fide_id")
        self.assertEqual([], self.erros)
        self.assertEqual("Ana L.", tela.entries["name"].get())
        self.assertIn("2105", {tela.entries[c].get() for c in ("rating", "international_rating")})
