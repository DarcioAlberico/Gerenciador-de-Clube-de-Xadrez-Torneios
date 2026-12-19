"""Diplomas migrada pela B-6 — estado, estilo e controlador, sem janela.

Defeitos que a migração corrigiu e que têm teste aqui:

- a prévia gravava sempre o mesmo arquivo no temporário (travado no Windows
  enquanto o leitor de PDF o tinha aberto);
- prévia e guia de arte rodavam na thread da UI;
- sem destinatário a contagem mostrava "list index out of range";
- "Peca de xadrez" e "Peao" sem acento.
"""
from __future__ import annotations

import ast
import unittest
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from src.services.constants import AppError
from src.ui.screens.certificates.controller import CertificatesController
from src.ui.screens.certificates.state import (
    ALL,
    SELECTED,
    TOP_N,
    TOP_N_BY_CATEGORY,
    CertificatesState,
    TemplateForm,
    categories_of,
    context_key,
    context_labels,
    context_payload,
    default_mode,
    export_message,
    history_context_label,
    issuance_row,
    mode_key,
    modes_for,
    recipient_row,
    require_source,
    source_caption,
    source_option_label,
    table_headings,
    template_for_type,
    template_texts,
    tournament_payload,
    verification_message,
)
from src.ui.screens.certificates.style import StyleMaps, style_maps, style_payload

PACOTE = Path(__file__).resolve().parents[1] / "src" / "ui" / "screens" / "certificates"


class ContextosModosTest(unittest.TestCase):
    def test_contexto_vai_e_volta(self) -> None:
        for chave, rotulo in context_labels().items():
            with self.subTest(chave=chave):
                self.assertEqual(chave, context_key(rotulo))
        self.assertEqual("tournament", context_key("???"))

    def test_modos_por_contexto(self) -> None:
        self.assertEqual(["Todos", "Top N geral", "Top N por categoria", "Selecionados na lista"], modes_for("tournament"))
        self.assertEqual(["Todos", "Selecionados na lista"], modes_for("members"))
        self.assertEqual(TOP_N_BY_CATEGORY, mode_key("Top N por categoria"))
        self.assertEqual(ALL, mode_key("???"))

    def test_modo_padrao_segue_o_tipo(self) -> None:
        self.assertEqual(ALL, default_mode("tournament", "participation"))
        self.assertEqual(TOP_N, default_mode("tournament", "overall_award"))
        self.assertEqual(TOP_N_BY_CATEGORY, default_mode("tournament", "category_award"))
        self.assertEqual(TOP_N, default_mode("ranking", "internal_ranking"))
        self.assertEqual(ALL, default_mode("event", "event_participation"))

    def test_rotulos_que_mudam_com_o_contexto(self) -> None:
        self.assertEqual("Torneio", source_caption("tournament"))
        self.assertEqual("Origem", source_caption("members"))
        self.assertEqual(("#", "Nome", "Turma", "Presença", "Status"), table_headings("training"))
        self.assertEqual("Aula", history_context_label("training"))
        self.assertEqual("outro", history_context_label("outro"))


class DestinatariosTest(unittest.TestCase):
    def test_payload_do_torneio_por_modo(self) -> None:
        todos = tournament_payload("participation", ALL, "Sub-12", "3", [7])
        self.assertEqual((0, None, False, ""), (todos["top_n"], todos["player_ids"], todos["by_category"], todos["category"]))
        top = tournament_payload("overall_award", TOP_N, "Sub-12", "3", [])
        self.assertEqual(("3", "", False), (top["top_n"], top["category"], top["by_category"]))
        por_categoria = tournament_payload("category_award", TOP_N_BY_CATEGORY, "Sub-12", "2", [])
        self.assertEqual(("2", "Sub-12", True), (
            por_categoria["top_n"], por_categoria["category"], por_categoria["by_category"]
        ))
        self.assertEqual([7, 9], tournament_payload("participation", SELECTED, "", "", [7, 9])["player_ids"])
        with self.assertRaises(AppError):
            tournament_payload("participation", SELECTED, "", "", [])

    def test_payload_dos_outros_contextos(self) -> None:
        self.assertEqual({"member_ids": None, "class_id": None}, context_payload("members", ALL, [1], None, "", ""))
        self.assertEqual([1], context_payload("members", SELECTED, [1], None, "", "")["member_ids"])
        self.assertEqual(4, context_payload("training", ALL, [], 4, "", "")["session_id"])
        self.assertEqual(5, context_payload("event", ALL, [], 5, "", "")["event_id"])
        ranking = context_payload("ranking", TOP_N, [], None, "Sub-12", "3")
        self.assertEqual(("Sub-12", "3"), (ranking["category"], ranking["top_n"]))
        self.assertEqual(0, context_payload("ranking", ALL, [], None, "", "3")["top_n"])
        with self.assertRaises(AppError):
            context_payload("training", ALL, [], None, "", "")
        with self.assertRaises(AppError):
            context_payload("members", SELECTED, [], None, "", "")
        with self.assertRaises(AppError):
            context_payload("tournament", ALL, [], 1, "", "")

    def test_origem_obrigatoria_explica_qual(self) -> None:
        with self.assertRaisesRegex(AppError, "torneio"):
            require_source(None, "tournament")
        with self.assertRaisesRegex(AppError, "evento"):
            require_source(0, "event")
        self.assertEqual(3, require_source(3, "training"))

    def test_linhas_e_rotulos(self) -> None:
        self.assertEqual("2026-03-10 - Aula 1 (#4)", source_option_label({"id": 4, "title": "Aula 1", "session_date": "2026-03-10"}, "title", "session_date"))
        self.assertEqual("Registro 9 (#9)", source_option_label({"id": 9}, "name"))
        self.assertEqual((1, "Ana", "B", 1500, "Ativo"), recipient_row("members", 1, {"name": "Ana", "class_name": "B", "rating": 1500, "status": "Ativo"}))
        self.assertEqual((2, "Rui", "Sub-12", 1600, 8), recipient_row("ranking", 9, {"position": 2, "name": "Rui", "category": "Sub-12", "rating": 1600, "games": 8}))
        self.assertEqual(["Absoluto", "sub-12"], categories_of([{"category": "sub-12"}, {"category": "Absoluto"}, {"category": " "}]))


class MensagensModeloTest(unittest.TestCase):
    EMISSAO = {"issued_at": "2026-03-10", "recipient_name": "Ana", "context_type": "event",
               "verification_code": "ALB-1", "revoked": 0, "source_title": "Festival"}

    def test_historico_e_verificacao(self) -> None:
        self.assertEqual(("2026-03-10", "Ana", "Evento", "ALB-1", "Válido"), issuance_row(self.EMISSAO))
        self.assertEqual("Revogado", issuance_row({**self.EMISSAO, "revoked": 1})[4])
        texto = verification_message(self.EMISSAO)
        self.assertIn("Código: ALB-1", texto)
        self.assertIn("Origem: Festival", texto)

    def test_mensagem_de_exportacao_resume_os_codigos(self) -> None:
        texto = export_message({"exported": 5, "path": "x.pdf", "verification_codes": ["A", "B", "C", "D"]})
        self.assertIn("5 diploma(s) exportados", texto)
        self.assertIn("Códigos: A, B, C...", texto)
        self.assertNotIn("Códigos", export_message({"exported": 0, "path": "x.pdf"}))

    def test_modelo_ida_e_volta(self) -> None:
        textos = template_texts({"name": "M", "title_font_size": None})
        self.assertEqual(("M", "#1E3A8A", "0.18", "", "18"), (
            textos["name"], textos["primary_color"], textos["background_opacity"], textos["title_font_size"],
            textos["body_font_size"],
        ))
        payload = TemplateForm({"name": " M "}, body=" Texto \n", certificate_type="event_participation",
                               style={"style_preset": "modern"}).payload()
        self.assertEqual(("M", "Texto", "event_participation", "modern", 1), (
            payload["name"], payload["body_template"], payload["certificate_type"], payload["style_preset"], payload["active"]
        ))

    def test_modelo_por_tipo(self) -> None:
        modelos = [{"id": 1, "certificate_type": "participation"}, {"id": 2, "certificate_type": "event_participation"}]
        self.assertEqual(2, template_for_type(modelos, "event_participation")["id"])
        self.assertEqual(1, template_for_type(modelos, "internal_ranking")["id"])
        self.assertIsNone(template_for_type([], "participation"))
        estado = CertificatesState(templates=[{"id": 1, "name": "A"}])
        self.assertEqual(1, estado.template_by_name("A")["id"])
        self.assertIsNone(estado.template_by_name("B"))


class EstiloTest(unittest.TestCase):
    def test_rotulos_com_acento(self) -> None:
        mapas = style_maps()
        self.assertIn("Peça de xadrez", mapas.watermark)
        self.assertIn("Peão", mapas.piece)
        self.assertNotIn("Peca de xadrez", mapas.watermark)

    def test_payload_e_volta(self) -> None:
        mapas = style_maps()
        payload = style_payload(
            mapas,
            {"watermark": "Peça de xadrez", "piece": "Torre", "kind": "Imagem com campos"},
            {"seal_enabled": True, "watermark_enabled": False},
            " logo.png ",
        )
        self.assertEqual(("piece", "rook", "image_overlay", 1, 0, 0, "logo.png", "classic"), (
            payload["watermark_kind"], payload["watermark_piece"], payload["template_kind"], payload["seal_enabled"],
            payload["watermark_enabled"], payload["medal_by_placement"], payload["watermark_image_path"],
            payload["style_preset"],
        ))
        self.assertEqual("Torre", StyleMaps.label_for(mapas.piece, "rook", "knight"))
        self.assertEqual("Cavalo", StyleMaps.label_for(mapas.piece, "???", "knight"))


class _Servico:
    def preview_template_recipient(self, template: dict[str, Any], recipient: dict[str, Any]) -> dict[str, str]:
        return {"title": f"Diploma de {recipient['name']}"}

    def update_template(self, template_id: int, payload: dict[str, Any]) -> None:
        self.atualizado = template_id

    def verify_issuance(self, code: str) -> dict[str, Any]:
        return {"verification_code": code}


class ControllerTest(unittest.TestCase):
    def setUp(self) -> None:
        self.servico = _Servico()
        self.controller = CertificatesController(
            SimpleNamespace(db=None, certificate_service=self.servico, pairing_service=None)
        )

    def test_contagem_sem_destinatario_explica_em_vez_de_quebrar(self) -> None:
        with self.assertRaisesRegex(AppError, "Nenhum destinatário"):
            self.controller.preview_title({}, [])
        self.assertEqual("Diploma de Ana", self.controller.preview_title({}, [{"name": "Ana"}]))

    def test_salvar_exige_modelo_e_codigo_exige_texto(self) -> None:
        with self.assertRaises(AppError):
            self.controller.save_template(None, {})
        self.assertEqual(3, self.controller.save_template(3, {}))
        with self.assertRaises(AppError):
            self.controller.verify("  ")
        self.assertEqual("ALB-1", self.controller.verify(" ALB-1 ")["verification_code"])

    def test_origem_de_membros_e_ranking_e_unica(self) -> None:
        self.assertEqual([("Todos os membros", 0)], self.controller.sources("members"))
        self.assertEqual([("Todos os membros", 0)], self.controller.sources("ranking"))


class EstruturaTest(unittest.TestCase):
    def _chamadas(self, nome: str) -> list[ast.Call]:
        arvore = ast.parse((PACOTE / nome).read_text(encoding="utf-8"))
        return [no for no in ast.walk(arvore) if isinstance(no, ast.Call)]

    def test_fachada_continua_compondo_a_tela(self) -> None:
        from src.ui.screens.settings_certificates_ui import SettingsCertificatesMixin

        self.assertTrue(callable(SettingsCertificatesMixin.show_certificates))

    def test_trabalhos_de_arquivo_rodam_fora_e_travam_o_botao(self) -> None:
        fundos = [c for c in self._chamadas("view.py") if getattr(c.func, "attr", "") == "_run_background"]
        self.assertEqual(4, len(fundos))  # gerar PDF, prévia, guia de arte, verificador
        for chamada in fundos:
            self.assertIn("busy_widget", [k.arg for k in chamada.keywords])

    def test_previa_usa_arquivo_proprio(self) -> None:
        nomes = {getattr(c.func, "attr", "") for c in self._chamadas("view.py")}
        self.assertIn("mkstemp", nomes)
        literais = {
            no.value for no in ast.walk(ast.parse((PACOTE / "view.py").read_text(encoding="utf-8")))
            if isinstance(no, ast.Constant) and isinstance(no.value, str) and no.value.startswith("previa_diploma")
        }
        self.assertEqual({"previa_diploma_"}, literais)  # só o prefixo; o nome fixo antigo saiu

    def test_estado_e_controlador_nao_importam_tk(self) -> None:
        for nome in ("state.py", "controller.py"):
            with self.subTest(arquivo=nome):
                self.assertNotIn("tkinter", (PACOTE / nome).read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
