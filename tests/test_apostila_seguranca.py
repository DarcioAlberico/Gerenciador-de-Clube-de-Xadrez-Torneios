"""Apostila e biblioteca: o HTML trata o texto do professor como texto, e quem grava precisa de permissão.

Achado da RG2 (Fase 6, "fora do escopo, anotado"):

- ``export_collection_html`` (e ``export_to_html``, o de um item só) montava o
  HTML por f-string com título, descrição, enunciado, solução e o caminho da
  imagem como vieram. Um ``<script>`` digitado no enunciado rodava no navegador
  de quem abrisse a apostila, e um apóstrofo no caminho da imagem saía do
  atributo ``src``. O PDF já escapava desde o RG2-41.
- ``save_collection``/``delete_collection`` (e ``save_item``, ``delete_item``,
  ``record_history``) gravavam direto pela conexão, sem ``@requires`` — e a
  varredura do RG2-04 não via, porque só reconhecia escrita pelos métodos do
  ``db``. Agora ela também reconhece ``INSERT``/``UPDATE``/``DELETE`` em SQL.
"""
from __future__ import annotations

from html.parser import HTMLParser
from pathlib import Path

from src.core.operator import Operator
from src.services.constants import AppError
from src.services.education_service import LibraryService
from tests.support.core_service_base import CoreServiceTestCase

MARCACAO = 'Peão < bispo & cavalo <script>alert("x")</script> <b>forte</b>'
IMAGEM = "capa.png' onerror='alert(1)"


class _Leitor(HTMLParser):
    """Guarda as tags, os atributos e o texto visível de um HTML."""

    def __init__(self) -> None:
        super().__init__()
        self.tags: list[str] = []
        self.atributos: list[tuple[str, str | None]] = []
        self.texto: list[str] = []

    def handle_starttag(self, tag, attrs):
        self.tags.append(tag)
        self.atributos.extend(attrs)

    def handle_data(self, data):
        self.texto.append(data)


def ler(arquivo: Path) -> _Leitor:
    leitor = _Leitor()
    leitor.feed(arquivo.read_text(encoding="utf-8"))
    return leitor


class HtmlDaApostilaTest(CoreServiceTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.biblioteca = LibraryService(self.db)
        self.item = self.biblioteca.save_item(
            {
                "title": "Tema <i>1",
                "content": MARCACAO,
                "solution": "1. e4 & <img src=x onerror=alert(2)>",
                "author": "Prof. <u>A</u>",
                "phase": "abertura <s>",
                "level": "1 & 2",
                "cover_image": IMAGEM,
            }
        )
        self.biblioteca.save_collection({"name": "Apostila <h1>A", "description": MARCACAO, "items": [self.item]})
        (colecao,) = self.biblioteca.list_collections()
        self.colecao = int(colecao["id"])

    def _confere(self, arquivo: Path) -> str:
        leitor = ler(arquivo)
        self.assertNotIn("script", leitor.tags)
        self.assertNotIn("onerror", [nome for nome, _ in leitor.atributos])
        self.assertNotIn("u", leitor.tags)
        texto = "".join(leitor.texto)
        self.assertIn('Peão < bispo & cavalo <script>alert("x")</script> <b>forte</b>', texto)
        self.assertIn("Tema <i>1", texto)
        # O caminho da imagem continua sendo o valor do src — inteiro, sem virar outro atributo.
        self.assertIn(("src", IMAGEM), leitor.atributos)
        return texto

    def test_apostila_do_aluno_e_do_professor(self) -> None:
        for aluno in (True, False):
            with self.subTest(aluno=aluno):
                pasta = Path(self.temp_dir.name) / ("aluno" if aluno else "professor")
                pasta.mkdir()
                texto = self._confere(self.biblioteca.export_collection_html(self.colecao, pasta, for_student=aluno))
                self.assertIn("Apostila <h1>A", texto)
                if not aluno:
                    self.assertIn("1. e4 & <img src=x onerror=alert(2)>", texto)

    def test_item_avulso(self) -> None:
        texto = self._confere(self.biblioteca.export_to_html(self.item, Path(self.temp_dir.name)))
        self.assertIn("Prof. <u>A</u>", texto)
        self.assertIn("abertura <s>", texto)
        self.assertIn("1. e4 & <img src=x onerror=alert(2)>", texto)


class PermissaoDaBibliotecaTest(CoreServiceTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.biblioteca = LibraryService(self.db)
        self.item = self.biblioteca.save_item({"title": "Mate em 1"})
        self.biblioteca.save_collection({"name": "Apostila", "items": [self.item]})
        (colecao,) = self.biblioteca.list_collections()
        self.colecao = int(colecao["id"])

    def _como(self, papel: str) -> None:
        self.db.set_operator(Operator(user_id=9, name=f"u_{papel}", role=papel))

    def test_visitante_nao_grava_nem_apaga(self) -> None:
        self._como("viewer")
        for chamada in (
            lambda: self.biblioteca.save_item({"title": "Outro"}),
            lambda: self.biblioteca.save_item({"title": "Trocado"}, self.item),
            lambda: self.biblioteca.delete_item(self.item),
            lambda: self.biblioteca.save_collection({"name": "Nova", "items": []}),
            lambda: self.biblioteca.save_collection({"name": "Trocada", "items": []}, self.colecao),
            lambda: self.biblioteca.delete_collection(self.colecao),
            lambda: self.biblioteca.record_history(1, collection_id=self.colecao),
        ):
            with self.subTest(chamada=chamada), self.assertRaisesRegex(AppError, "Permissão negada"):
                chamada()
        self.assertEqual(["Mate em 1"], [i["title"] for i in self.biblioteca.list_items()])
        self.assertEqual(["Apostila"], [c["name"] for c in self.biblioteca.list_collections()])
        self.assertEqual([], self.biblioteca.list_history())
        self.assertTrue(self.db.list_audit_logs(action="permission_denied"))

    def test_professor_grava_e_apaga(self) -> None:
        self._como("teacher")
        self.biblioteca.save_collection({"name": "Apostila 2", "items": [self.item]}, self.colecao)
        self.assertEqual(["Apostila 2"], [c["name"] for c in self.biblioteca.list_collections()])
        self.biblioteca.delete_collection(self.colecao)
        self.biblioteca.delete_item(self.item)
        self.assertEqual([], self.biblioteca.list_collections())
        self.assertEqual([], self.biblioteca.list_items())
