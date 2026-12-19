"""Diploma: o rodapé do modelo é impresso e o aluno sai com nome completo.

- A tela oferece o rodapé (local e período), o banco grava e ninguém o
  desenhava: o diploma saía sem dizer onde nem quando o torneio aconteceu.
- O diploma de aula saía sem sobrenome quando havia presença lançada.

Os dois defeitos foram achados na auditoria do PR #141, que nunca entrou.
"""
from __future__ import annotations

import contextlib
import unittest

from src.services.certificates.overlay import render_overlay
from src.services.certificates.palettes import resolve_palette
from src.services.certificates.renderer import (
    CertificateContent,
    RenderOptions,
    render_certificate,
)
from src.services.certificates.styles import CLASSIC, STYLE_PRESETS
from tests.support.core_service_base import CoreServiceTestCase

RODAPE = "Teresina-PI - 12/06/2026 a 14/06/2026"


class _SondaDeDesenho:
    """Superfície que só anota o texto desenhado — o resto é engolido."""

    width, height = 842.0, 595.0

    def __init__(self) -> None:
        self.textos: list[str] = []
        self.desenhos: dict[str, tuple[float, float, float]] = {}

    def __getattr__(self, _nome: str):
        def _nada(*_a, **_k) -> None:
            return None

        return _nada

    def text(self, x, y, texto, *, size=0.0, **_k) -> None:
        self.textos.append(str(texto))
        self.desenhos[str(texto)] = (x, y, size)

    @contextlib.contextmanager
    def alpha(self, *_a, **_k):
        yield


class RodapeDoDiplomaTest(unittest.TestCase):
    CONTEUDO = CertificateContent(
        title="Certificado",
        name="Ana",
        body="corpo",
        footer=RODAPE,
        signature_left="Organizacao",
        signature_right="Arbitragem",
        verification_code="ABC123",
    )

    def _textos(self, conteudo: CertificateContent) -> list[str]:
        sonda = _SondaDeDesenho()
        render_certificate(
            sonda,
            CLASSIC,
            resolve_palette("classic"),
            conteudo,
            RenderOptions(watermark_enabled=False),
        )
        return sonda.textos

    def test_rodape_sai_no_modo_gerado(self) -> None:
        self.assertIn(RODAPE, self._textos(self.CONTEUDO))

    def test_rodape_fica_entre_assinaturas_e_codigo(self) -> None:
        """Ordem de desenho: o rodapé é o penúltimo texto, antes do código."""
        textos = self._textos(self.CONTEUDO)
        self.assertLess(textos.index("Arbitragem"), textos.index(RODAPE))
        self.assertLess(
            textos.index(RODAPE),
            next(i for i, t in enumerate(textos) if t.startswith("Código ")),
        )

    def test_modelo_sem_rodape_nao_desenha_linha_vazia(self) -> None:
        import dataclasses

        textos = self._textos(dataclasses.replace(self.CONTEUDO, footer=""))
        self.assertNotIn("", textos)

    def test_rodape_sai_tambem_no_modo_imagem(self) -> None:
        sonda = _SondaDeDesenho()
        render_overlay(sonda, resolve_palette("classic"), self.CONTEUDO)
        self.assertIn(RODAPE, sonda.textos)


    def test_rodape_nao_encosta_na_assinatura_em_nenhum_estilo(self) -> None:
        """Nos estilos com faixa de xadrez a última linha sobe e caía sobre "Direção"."""
        for nome, estilo in STYLE_PRESETS.items():
            with self.subTest(estilo=nome):
                sonda = _SondaDeDesenho()
                render_certificate(
                    sonda, estilo, resolve_palette("classic"), self.CONTEUDO, RenderOptions(watermark_enabled=False)
                )
                _, y_assinatura, _ = sonda.desenhos["Organizacao"]
                _, y_rodape, corpo = sonda.desenhos[RODAPE]
                self.assertGreaterEqual(y_assinatura - y_rodape, corpo)

    def test_rodape_longo_encolhe_para_nao_encostar_no_codigo(self) -> None:
        import dataclasses

        longo = "Centro de Convenções Governador Dirceu Arcoverde, " + RODAPE
        sonda = _SondaDeDesenho()
        sonda.width, sonda.height = 595.0, 842.0
        render_certificate(
            sonda, CLASSIC, resolve_palette("classic"), dataclasses.replace(self.CONTEUDO, footer=longo),
            RenderOptions(watermark_enabled=False),
        )
        self.assertLess(sonda.desenhos[longo][2], 7)


class NomeNoDiplomaDeAulaTest(CoreServiceTestCase):
    """O mesmo aluno saía completo ou pela metade conforme houvesse presença."""

    def setUp(self) -> None:
        super().setUp()
        self.member_id = self.member_service.create_member(
            {"name": "Maria", "surname": "Albuquerque Costa", "status": "active"}
        )
        self.session_id = self.training_service.save_session(
            {"title": "Aula de finais", "date": "2026-06-10", "club_id": "1"}
        )

    def _nomes(self) -> list[str]:
        return [
            str(item.get("name") or "")
            for item in self.certificate_service.training_recipients(
                self.session_id, present_only=False
            )
        ]

    def test_sem_presenca_lancada_o_nome_sai_completo(self) -> None:
        self.assertIn("Maria Albuquerque Costa", self._nomes())

    def _lancar_presenca(self) -> None:
        self.training_service.record_attendance(
            self.session_id, [{"member_id": self.member_id, "status": "present"}]
        )

    def test_com_presenca_lancada_o_nome_continua_completo(self) -> None:
        """Era aqui que o sobrenome sumia."""
        self._lancar_presenca()
        self.assertIn("Maria Albuquerque Costa", self._nomes())

    def test_a_consulta_de_presenca_traz_o_sobrenome(self) -> None:
        self._lancar_presenca()
        linha = self.db.list_session_attendance(self.session_id)[0]
        self.assertEqual("Albuquerque Costa", linha["surname"])
