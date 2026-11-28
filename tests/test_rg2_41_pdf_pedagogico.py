"""RG2-41 — o texto do professor entra no PDF da apostila como texto, não como marcação.

Antes: título, descrição, enunciado e solução iam direto ao ``Paragraph`` do
ReportLab, que lê marcação. "Peão < bispo & cavalo" derrubava a exportação
("paraparser: syntax error"), e um ``<font>``/``<link>`` digitado mudava o PDF.

Agora: o texto passa por ``xml.sax.saxutils.escape`` antes; a marcação que é do
próprio programa (o negrito do número, o itálico da fase) continua.
"""
from __future__ import annotations

from pathlib import Path

from pypdf import PdfReader

from src.services.education_service import LibraryService
from tests.support.core_service_base import CoreServiceTestCase

TEXTO = 'Peão < bispo & cavalo > torre <link href="http://x">clique</link>'


class ApostilaComSimbolosTest(CoreServiceTestCase):
    def test_simbolos_do_professor_saem_como_texto(self) -> None:
        biblioteca = LibraryService(self.db)
        item = biblioteca.save_item({"title": "Tema <b>1", "content": TEXTO, "solution": "1. e4 & 2. d4"})
        biblioteca.save_collection({"name": "Apostila <i>A", "description": TEXTO, "items": [item]})
        (colecao,) = biblioteca.list_collections()

        for aluno in (True, False):
            with self.subTest(aluno=aluno):
                pasta = Path(self.temp_dir.name) / ("aluno" if aluno else "professor")
                pasta.mkdir()
                arquivo = biblioteca.export_collection_pdf(int(colecao["id"]), pasta, for_student=aluno)
                texto = "\n".join(pagina.extract_text() or "" for pagina in PdfReader(arquivo).pages)
                self.assertIn("Peão < bispo & cavalo > torre", texto)
                self.assertIn('<link href="http://x">', texto)
                self.assertIn("Tema <b>1", texto)
                self.assertIn("Apostila <i>A", texto)
        self.assertIn("1. e4 & 2. d4", texto)
