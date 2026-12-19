"""Biblioteca pedagógica: exportar, importar PGN e avisar repetição.

O campo do acervo se chama "FEN / PGN", mas a exportação só lia FEN: item
cadastrado em PGN saía na apostila como "Erro ao renderizar tabuleiro".
"""
from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

from pypdf import PdfReader

from src.services.constants import AppError
from src.services.library import LibraryService
from src.services.library.diagram import board_of
from tests.support.core_service_base import CoreServiceTestCase

MATE = "6k1/5ppp/8/8/8/8/8/R6K w - - 0 1"
PROBLEMA = f'[Event "Final"]\n[FEN "{MATE}"]\n[SetUp "1"]\n\n1. Ra8# *\n'
PARTIDA = '[Event "Aberto"]\n[White "Ana"]\n[Black "Rui"]\n\n1. e4 e5 2. Nf3 $1 Nc6 3. Bb5 $3 a6 *\n'


class BibliotecaTest(CoreServiceTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.biblioteca = LibraryService(self.db)
        self.pasta = Path(self.temp_dir.name)

    def _apostila(self, *itens: int, nome: str = "Apostila") -> int:
        self.biblioteca.save_collection({"name": nome, "items": list(itens)})
        return int(self.biblioteca.list_collections()[0]["id"])

    # ---- Diagrama ---------------------------------------------------------- #

    def test_problema_em_pgn_mostra_a_posicao_inicial(self) -> None:
        self.assertEqual(MATE, board_of(PROBLEMA).fen())

    def test_partida_em_pgn_mostra_onde_ela_chegou(self) -> None:
        self.assertEqual("r1bqkbnr/1ppp1ppp/p1n5/1B2p3", board_of(PARTIDA).board_fen()[:28])

    def test_lances_sem_cabecalho_tambem_sao_pgn(self) -> None:
        self.assertEqual("rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR", board_of("1. e4").board_fen())

    def test_item_em_pgn_sai_com_tabuleiro(self) -> None:
        item = self.biblioteca.save_item({"title": "Mate em 1", "fen_pgn": PROBLEMA})
        apostila = self._apostila(item)
        for arquivo in (
            self.biblioteca.export_to_html(item, self.pasta),
            self.biblioteca.export_collection_html(apostila, self.pasta),
        ):
            with self.subTest(arquivo=arquivo.name):
                html = arquivo.read_text(encoding="utf-8")
                self.assertIn("<svg", html)
                self.assertNotIn("Erro ao renderizar", html)
        pdf = PdfReader(self.biblioteca.export_collection_pdf(apostila, self.pasta))
        self.assertNotIn("Erro ao renderizar", pdf.pages[0].extract_text())

    def test_posicao_ilegivel_avisa_e_nao_derruba_a_apostila(self) -> None:
        item = self.biblioteca.save_item({"title": "Antigo"})
        with self.db.connect() as conexao:
            conexao.execute("UPDATE library_items SET fen_pgn = 'rabisco' WHERE id = ?", (item,))
        apostila = self._apostila(item)
        html = self.biblioteca.export_collection_html(apostila, self.pasta).read_text(encoding="utf-8")
        self.assertIn("Erro ao renderizar", html)
        pdf = PdfReader(self.biblioteca.export_collection_pdf(apostila, self.pasta))
        self.assertIn("Erro ao renderizar", pdf.pages[0].extract_text())

    # ---- Apostila ---------------------------------------------------------- #

    def test_item_sem_solucao_avisa_no_gabarito_so_do_professor(self) -> None:
        apostila = self._apostila(self.biblioteca.save_item({"title": "Estudo"}))
        professor = self.biblioteca.export_collection_html(apostila, self.pasta, for_student=False)
        self.assertIn("Sem solução cadastrada.", professor.read_text(encoding="utf-8"))
        aluno = self.biblioteca.export_collection_html(apostila, self.pasta, for_student=True)
        self.assertNotIn("Gabarito", aluno.read_text(encoding="utf-8"))

    def test_pdf_traz_descricao_enunciado_numero_e_gabarito(self) -> None:
        item = self.biblioteca.save_item(
            {"title": "Torre", "content": "Brancas jogam", "fen_pgn": MATE, "solution": "Ta8 mate"}
        )
        self.biblioteca.save_collection({"name": "Mates", "description": "Aula de terça", "items": [item]})
        apostila = int(self.biblioteca.list_collections()[0]["id"])
        paginas = PdfReader(self.biblioteca.export_collection_pdf(apostila, self.pasta, for_student=False)).pages
        for trecho in ("Aula de terça", "1. Torre", "Brancas jogam"):
            self.assertIn(trecho, paginas[0].extract_text())
        self.assertIn("1. Torre", paginas[1].extract_text())
        self.assertIn("Ta8 mate", paginas[1].extract_text())

    def test_arquivo_diz_para_quem_e_e_de_qual_apostila(self) -> None:
        apostila = self._apostila(self.biblioteca.save_item({"title": "Estudo"}), nome="Final: torre")
        for exportar, extensao in (
            (self.biblioteca.export_collection_html, "html"),
            (self.biblioteca.export_collection_pdf, "pdf"),
        ):
            with self.subTest(extensao=extensao):
                self.assertEqual(
                    f"Apostila_Final__torre_Aluno_{apostila}.{extensao}", exportar(apostila, self.pasta).name
                )
                self.assertEqual(
                    f"Apostila_Final__torre_Professor_{apostila}.{extensao}",
                    exportar(apostila, self.pasta, for_student=False).name,
                )

    def test_salvar_de_novo_edita_o_mesmo_item(self) -> None:
        item = self.biblioteca.save_item({"title": "Antes"})
        self.assertEqual(item, self.biblioteca.save_item({"title": "Depois"}, item))
        self.assertEqual(["Depois"], [linha["title"] for linha in self.biblioteca.list_items()])

    def test_itens_saem_na_ordem_da_apostila(self) -> None:
        b = self.biblioteca.save_item({"title": "B"})
        a = self.biblioteca.save_item({"title": "A"})
        apostila = self._apostila(b, a)
        self.assertEqual([b, a], (self.biblioteca.get_collection(apostila) or {})["items"])
        html = self.biblioteca.export_collection_html(apostila, self.pasta).read_text(encoding="utf-8")
        self.assertLess(html.index("1. B"), html.index("2. A"))

    def test_apostila_vazia_ou_inexistente_e_recusada(self) -> None:
        vazia = self._apostila()
        for exportar in (self.biblioteca.export_collection_html, self.biblioteca.export_collection_pdf):
            with self.subTest(exportar=exportar.__name__):
                with self.assertRaisesRegex(AppError, "vazia"):
                    exportar(vazia, self.pasta)
                with self.assertRaisesRegex(AppError, "não encontrada"):
                    exportar(999, self.pasta)
        with self.assertRaisesRegex(AppError, "Item não encontrado"):
            self.biblioteca.export_to_html(999, self.pasta)

    # ---- Importação -------------------------------------------------------- #

    def test_cada_lance_marcado_vira_um_exercicio(self) -> None:
        self.assertEqual(2, self.biblioteca.import_pgn(PARTIDA))
        itens = self.biblioteca.list_items()
        self.assertEqual({"Lance correto: Nf3", "Lance correto: Bb5"}, {i["solution"] for i in itens})
        self.assertEqual({"Aberto - Lance Tático"}, {i["title"] for i in itens})
        self.assertEqual({"Ana vs Rui"}, {i["author"] for i in itens})
        antes_do_cavalo = next(i for i in itens if "Nf3" in i["solution"])
        self.assertTrue(antes_do_cavalo["fen_pgn"].startswith("rnbqkbnr/pppp1ppp/8/4p3/4P3/8"))

    def test_partida_sem_marca_nem_posicao_nao_vira_item(self) -> None:
        self.assertEqual(0, self.biblioteca.import_pgn("1. e4 e5 2. Nf3 *\n"))

    def test_posicao_ilegal_no_meio_nao_deixa_importacao_pela_metade(self) -> None:
        sem_reis = '[Event "Ruim"]\n[FEN "8/8/8/8/8/8/8/8 w - - 0 1"]\n[SetUp "1"]\n\n*\n'
        with self.assertRaises(AppError):
            self.biblioteca.import_pgn(PROBLEMA + "\n" + sem_reis)
        self.assertEqual([], self.biblioteca.list_items())

    # ---- Filtros ----------------------------------------------------------- #

    def test_filtros_do_acervo(self) -> None:
        self.biblioteca.save_item({"title": "Torre", "phase": "endgame", "level": "basic", "theme": "torre"})
        self.biblioteca.save_item({"title": "Garfo", "phase": "middlegame", "tags": "cavalo", "item_type": "text"})
        for filtros, esperado in (
            ({}, ["Garfo", "Torre"]),
            ({"phase": "endgame"}, ["Torre"]),
            ({"theme": "torre"}, ["Torre"]),
            ({"level": "basic"}, ["Torre"]),
            ({"item_type": "text"}, ["Garfo"]),
            ({"search": "caval"}, ["Garfo"]),
            ({"search": "torr", "phase": "middlegame"}, []),
        ):
            with self.subTest(filtros=filtros):
                self.assertEqual(esperado, [i["title"] for i in self.biblioteca.list_items(**filtros)])

    # ---- Repetição --------------------------------------------------------- #

    def test_repeticao_por_item_e_por_apostila(self) -> None:
        turma = self.db.create_class(1, "Turma A")
        outra = self.db.create_class(1, "Turma B")
        a, b, c = (self.biblioteca.save_item({"title": nome}) for nome in "ABC")
        primeira = self._apostila(a, b, nome="Primeira")
        self.biblioteca.record_history(turma, collection_id=primeira)
        self.biblioteca.record_history(outra, item_id=c)
        segunda = self._apostila(c, b, nome="Segunda")

        self.assertEqual(["B"], self.biblioteca.check_repetition(turma, collection_id=segunda))
        self.assertEqual(["A"], self.biblioteca.check_repetition(turma, item_id=a))
        self.assertEqual([], self.biblioteca.check_repetition(turma, item_id=c))
        self.assertEqual(["C"], self.biblioteca.check_repetition(outra, collection_id=segunda))
        self.assertEqual([], self.biblioteca.check_repetition(turma))

    def test_envio_antigo_nao_conta_como_repeticao(self) -> None:
        turma = self.db.create_class(1, "Turma A")
        item = self.biblioteca.save_item({"title": "A"})
        self.biblioteca.record_history(turma, item_id=item)
        for dias, esperado in ((183, ["A"]), (184, [])):
            with self.subTest(dias=dias):
                with self.db.connect() as conexao:
                    quando = (date.today() - timedelta(days=dias)).isoformat()
                    conexao.execute("UPDATE library_history SET sent_date = ?", (quando,))
                self.assertEqual(esperado, self.biblioteca.check_repetition(turma, item_id=item))
