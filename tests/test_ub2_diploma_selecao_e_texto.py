"""Diploma: quem recebe, o que cada variável vira e o que a arte importada mostra."""
from __future__ import annotations

import unittest

from src.services.certificates.overlay import render_overlay
from src.services.certificates.palettes import resolve_palette
from src.services.certificates.renderer import CertificateContent
from src.services.certificates.selection import awarded, category_positions, only
from src.services.certificates.shapes import chess_strip_border
from src.services.certificates.surface import DrawingSurface
from src.services.certificates.variables import fill_plain, fill_template

CLASSIFICACAO = [
    {"player_id": 1, "position": 1, "category": "Sub-12", "categories": "Sub-12; Feminino"},
    {"player_id": 2, "position": 2, "category": "Adulto", "categories": "Adulto"},
    {"player_id": 3, "position": 3, "category": "Sub-12", "categories": "Sub-12"},
    {"player_id": 4, "position": 4, "category": "Feminino", "categories": "Feminino"},
]


class QuemRecebeTest(unittest.TestCase):
    def _ids(self, categoria: str = "", **filtro: object) -> list[int]:
        posicoes = category_positions(CLASSIFICACAO, categoria)
        filtro = {"top_limit": 0, "by_category": False, **filtro}
        return [item["player_id"] for item in awarded(CLASSIFICACAO, posicoes, **filtro)]

    def test_filtros(self) -> None:
        for esperado, argumentos in (
            ([1, 2, 3, 4], {}),
            ([1, 2], {"top_limit": 2}),
            ([1, 2, 4], {"top_limit": 1, "by_category": True}),
            ([1, 4], {"categoria": "Feminino"}),
            ([1], {"categoria": "Feminino", "top_limit": 2}),
            ([1, 4], {"categoria": "Feminino", "top_limit": 2, "by_category": True}),
        ):
            with self.subTest(argumentos):
                self.assertEqual(esperado, self._ids(**argumentos))

    def test_posicao_em_cada_categoria(self) -> None:
        self.assertEqual({1: 1, 2: 1, 3: 2, 4: 1}, category_positions(CLASSIFICACAO, ""))
        self.assertEqual({1: 1, 4: 2}, category_positions(CLASSIFICACAO, "Feminino"))

    def test_marcados_na_tela(self) -> None:
        self.assertEqual([2, 4], [item["player_id"] for item in only(CLASSIFICACAO, {4, 2, 99})])


class VariaveisTest(unittest.TestCase):
    ANA = {"name": "Ana & Rui", "tournament": "Aberto", "member_type": "aluno", "position": 0}

    def test_troca_e_escapa(self) -> None:
        self.assertEqual("&lt;b&gt;Ana &amp; Rui<br/>Aberto", fill_template("<b>{nome}\n{torneio}", self.ANA))
        self.assertEqual("<b>Ana & Rui Aberto", fill_plain("<b>{nome}\n{torneio}", self.ANA))

    def test_sem_valor_fica_em_branco_e_ponto_vale_zero(self) -> None:
        self.assertEqual("||0", fill_plain("{clube}|{posicao_numero}|{pontos}", self.ANA))

    def test_aspas_saem_como_aspas(self) -> None:
        self.assertEqual('O "Gambito" de "Ana"', fill_template('O "Gambito" de {nome}', {"name": '"Ana"'}))

    def test_tipo_prefere_o_rotulo(self) -> None:
        self.assertEqual("aluno", fill_plain("{tipo}", self.ANA))
        self.assertEqual("Aluno", fill_plain("{tipo}", {**self.ANA, "type_label": "Aluno"}))

    def test_variavel_desconhecida_e_nome_com_chaves_saem_como_estao(self) -> None:
        self.assertEqual("{idade} {torneio}", fill_plain("{idade} {nome}", {**self.ANA, "name": "{torneio}"}))


class _Papel(DrawingSurface):
    width, height = 842.0, 595.0

    def __init__(self) -> None:
        self.textos: dict[str, tuple[float, float, str]] = {}
        self.retangulos: list[tuple[float, float, float, float, str]] = []
        self.imagens: list[object] = []

    def text(self, x, y, text, *, anchor="start", **_estilo) -> None:
        self.textos[text] = (x, y, anchor)

    def rect(self, x, y, w, h, *, fill=None, **_estilo) -> None:
        self.retangulos.append((x, y, w, h, fill))

    def image(self, image, *_posicao, **_estilo) -> None:
        self.imagens.append(image)


class ArteImportadaTest(unittest.TestCase):
    CAMPOS = CertificateContent(
        intro="Certificamos que", name="Ana Souza", body="participou do Aberto", footer="Teresina",
        signature_left="Organização", signature_right="Arbitragem", verification_code="ABC123",
    )

    def _desenhar(self, campos: CertificateContent, imagem: object | None = None) -> _Papel:
        papel = _Papel()
        render_overlay(papel, resolve_palette("classic"), campos, imagem)
        return papel

    def test_todos_os_campos_por_cima_da_arte(self) -> None:
        arte = object()
        papel = self._desenhar(self.CAMPOS, arte)
        self.assertEqual([arte], papel.imagens)
        self.assertEqual(
            {"Certificamos que", "Ana Souza", "participou do Aberto", "Teresina", "Organização", "Arbitragem",
             "Código ABC123"},
            set(papel.textos),
        )
        altura = {texto: y for texto, (_x, y, _ancora) in papel.textos.items()}
        self.assertGreater(altura["Certificamos que"], altura["Ana Souza"])
        self.assertGreater(altura["Ana Souza"], altura["participou do Aberto"])
        self.assertGreater(altura["participou do Aberto"], altura["Organização"])
        self.assertGreater(altura["Organização"], altura["Teresina"])
        self.assertLess(papel.textos["Organização"][0], papel.textos["Arbitragem"][0])

    def test_campo_vazio_nao_ocupa_lugar(self) -> None:
        papel = self._desenhar(CertificateContent(name="Ana"))
        self.assertEqual({"Ana"}, set(filter(None, papel.textos)))
        self.assertEqual([], papel.imagens)

    def test_texto_longo_quebra_em_linhas(self) -> None:
        papel = self._desenhar(CertificateContent(name="Ana", body=" ".join(f"palavra{n}" for n in range(60))))
        alturas = [y for texto, (_x, y, _a) in papel.textos.items() if texto != "Ana"]
        self.assertGreater(len(alturas), 1)
        self.assertEqual(len(alturas), len(set(alturas)), "duas linhas no mesmo lugar")


class FaixaDeXadrezTest(unittest.TestCase):
    def test_moldura_alterna_as_cores_nos_quatro_lados(self) -> None:
        papel = _Papel()
        chess_strip_border(papel, 10, 20, 40, 30, 10, "preta", "branca")
        casas = {(x, y): cor for x, y, _w, _h, cor in papel.retangulos}
        self.assertEqual({(x, y) for x in (10, 20, 30, 40) for y in (20, 30, 40)} - {(20, 30), (30, 30)}, set(casas))
        for (x, y), cor in casas.items():
            with self.subTest(casa=(x, y)):
                for vizinha in ((x + 10, y), (x, y + 10)):
                    if vizinha in casas:
                        self.assertNotEqual(cor, casas[vizinha])


if __name__ == "__main__":
    unittest.main()
