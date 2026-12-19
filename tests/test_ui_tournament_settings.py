"""Configuração do torneio migrada pela B-6 — validação e campos, sem janela.

Defeitos que a migração corrigiu e que têm teste aqui:

- aceleração personalizada lia com ``float()``: "0,5" com vírgula era recusado;
- "Preencher agenda" com rodadas inválidas mostrava "invalid literal for int()";
- textos sem acento ("o máximo ... e 3 rodada(s)", "anterior a data inicial", "3o lugar");
- o cabeçalho "Por equipes" saía vazio e os campos de equipe caíam sob "Byes solicitados".
"""
from __future__ import annotations

import ast
import unittest
from pathlib import Path
from types import SimpleNamespace

from src.services.constants import TOURNAMENT_FLAG_FIELDS, AppError
from src.ui.screens.tournament_settings.state import (
    FieldError,
    acceleration_defaults,
    custom_acceleration,
    flag_keys,
    flag_labels,
    general_sections,
    official_sections,
    regulation_overrides,
    repetition_warning,
    schedule_rounds,
    scope_ids,
    validate_bye_points,
    validate_dates,
    validate_rounds,
)

PACOTE = Path(__file__).resolve().parents[1] / "src" / "ui" / "screens" / "tournament_settings"


class RotulosTest(unittest.TestCase):
    """Os testes de tela acham os campos pelo texto: os rótulos não podem mudar."""

    def test_rotulos_que_os_testes_de_tela_procuram(self) -> None:
        rotulos = {rotulo for _, campos in general_sections() + official_sections() for _, rotulo, _ in campos}
        for esperado in ("Rodadas", "Data inicial", "Data final", "Organizador", "Taxa rating FIDE por inscrito"):
            with self.subTest(rotulo=esperado):
                self.assertIn(esperado, rotulos)

    def test_caixas_de_permissao(self) -> None:
        self.assertNotIn("allow_dangerous_changes", flag_keys(TOURNAMENT_FLAG_FIELDS))
        self.assertEqual("Disputa de 3º lugar no mata-mata", flag_labels()["knockout_third_place"])


class ValidacaoTest(unittest.TestCase):
    def test_rodadas(self) -> None:
        self.assertEqual(7, validate_rounds(" 7 "))
        for invalido in ("", "0", "-1", "2,5", "sete"):
            with self.subTest(texto=invalido), self.assertRaises(FieldError) as erro:
                validate_rounds(invalido)
            self.assertEqual("rounds_count", erro.exception.field)

    def test_pontos_do_bye(self) -> None:
        for valido in ("", "0", "0,5", "0.5", "1"):
            with self.subTest(texto=valido):
                validate_bye_points(valido)
        for invalido in ("-1", "meio"):
            with self.subTest(texto=invalido), self.assertRaises(FieldError):
                validate_bye_points(invalido)

    def test_datas_fora_de_ordem(self) -> None:
        inicio, fim = SimpleNamespace(valor="2026-05-10"), SimpleNamespace(valor="2026-05-01")
        with self.assertRaisesRegex(FieldError, "anterior à data inicial"):
            validate_dates(inicio, fim)
        validate_dates(fim, inicio)
        validate_dates(None, fim)  # campo vazio ou só ano: nada a comparar

    def test_aviso_de_repeticao_so_no_suico_com_rodadas_demais(self) -> None:
        campo, toast = repetition_warning("swiss", 4, 5)
        self.assertEqual("Máximo sem repetição: 3 rodada(s).", campo)
        self.assertIn("adversário é 3 rodada(s)", toast)
        self.assertIsNone(repetition_warning("swiss", 4, 3))
        self.assertIsNone(repetition_warning("round_robin", 4, 9))
        self.assertIsNone(repetition_warning("swiss", 1, 9))

    def test_erro_de_campo_e_erro_de_negocio(self) -> None:
        self.assertTrue(issubclass(FieldError, AppError))


class AceleracaoTest(unittest.TestCase):
    def test_aceita_virgula_decimal(self) -> None:
        self.assertEqual("custom:rounds=2;bonus=1.0;upper=0.5", custom_acceleration("2", "1", "0,5"))
        self.assertEqual("custom:rounds=3;bonus=0.5;upper=1.0", custom_acceleration("3", "0.5", "1"))

    def test_recusas(self) -> None:
        for rodadas, bonus, topo, trecho in (
            ("x", "1", "0,5", "números válidos"),
            ("0", "1", "0,5", "ao menos 1 rodada"),
            ("2", "0", "0,5", "bônus"),
            ("2", "1", "1,5", "fração do topo"),
            ("2", "1", "0", "fração do topo"),
        ):
            with self.subTest(valores=(rodadas, bonus, topo)), self.assertRaisesRegex(FieldError, trecho):
                custom_acceleration(rodadas, bonus, topo)

    def test_campos_mostram_virgula(self) -> None:
        self.assertEqual({"rounds": "2", "bonus": "1", "upper": "0,5"}, acceleration_defaults({}))
        self.assertEqual({"rounds": "3", "bonus": "1,5", "upper": "0,25"},
                         acceleration_defaults({"round_count": 3, "bonus": 1.5, "upper_fraction": 0.25}))


class EscopoRegulamentoAgendaTest(unittest.TestCase):
    def test_escopo_zera_o_que_nao_pede(self) -> None:
        self.assertEqual((None, None), scope_ids("open", 3, 4))
        self.assertEqual((3, None), scope_ids("club", 3, 4))
        self.assertEqual((3, 4), scope_ids("class", 3, 4))
        with self.assertRaisesRegex(AppError, "clube"):
            scope_ids("club", None, None)
        with self.assertRaisesRegex(AppError, "turma"):
            scope_ids("class", 3, None)

    def test_regulamento_em_branco_vale_o_perfil(self) -> None:
        self.assertEqual({"cbx": {"k_new": "40"}}, regulation_overrides({"k_new": " 40 ", "k_top": "  "}))

    def test_rodadas_da_agenda_explicam_em_vez_de_quebrar(self) -> None:
        self.assertEqual(5, schedule_rounds("5", 7))
        self.assertEqual(7, schedule_rounds("", 7))
        with self.assertRaisesRegex(AppError, "número de rodadas"):
            schedule_rounds("sete", 7)


class EstruturaTest(unittest.TestCase):
    def test_fachada_continua_expondo_o_que_o_app_usa(self) -> None:
        from src.ui.screens.tournament_settings_ui import TournamentSettingsMixin

        for nome in ("show_tournament_settings", "_settings_tab", "_settings_stack",
                     "_confirm_configuration", "_build_dangerous_changes_section"):
            with self.subTest(metodo=nome):
                self.assertTrue(callable(getattr(TournamentSettingsMixin, nome)))

    def test_estado_e_controlador_nao_importam_tk(self) -> None:
        for nome in ("state.py", "controller.py"):
            with self.subTest(arquivo=nome):
                self.assertNotIn("tkinter", (PACOTE / nome).read_text(encoding="utf-8"))

    def test_secao_de_equipes_vem_depois_dos_byes(self) -> None:
        """O cabeçalho "Por equipes" saía vazio, antes de "Byes solicitados"."""
        arvore = ast.parse((PACOTE / "rules.py").read_text(encoding="utf-8"))
        chaves = [
            no.args[0].value for no in ast.walk(arvore)
            if isinstance(no, ast.Call) and getattr(no.func, "id", "") == "t"
            and no.args and isinstance(no.args[0], ast.Constant)
            and no.args[0].value in ("tournament_settings.section.requested_byes", "tournament_settings.section.teams",
                                     "tournament_settings.field.team_boards_count")
        ]
        self.assertEqual(
            ["tournament_settings.section.requested_byes", "tournament_settings.section.teams"],
            [c for c in chaves if "section" in c],
        )


if __name__ == "__main__":
    unittest.main()
