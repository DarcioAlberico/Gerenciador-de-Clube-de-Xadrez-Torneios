"""Biblioteca pedagógica: acervo, apostilas, histórico de envio e importação de PGN.

- [`service.py`](service.py): o que a tela chama; grava no banco e nos arquivos;
- [`diagram.py`](diagram.py): do texto FEN/PGN ao tabuleiro desenhado (puro);
- [`html.py`](html.py): as páginas HTML (puro);
- [`pdf.py`](pdf.py): a apostila em PDF;
- [`pgn_items.py`](pgn_items.py): de um PGN aos itens do acervo (puro).
"""
from src.services.library.service import LibraryService

__all__ = ["LibraryService"]
