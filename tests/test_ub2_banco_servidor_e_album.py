"""O servidor do QR não diz que subiu com a porta ocupada; o álbum respeita nomes e arquivos do usuário.

Antes: ``start()`` devolvia o endereço e a thread morria em seguida (10048): a
tela dizia "Servidor QR ativo" e o endereço morto ia impresso. O álbum gravava
``index.html`` por cima do que houvesse na pasta, e fotos com ``#`` ou ``%`` no
nome saíam com link quebrado.
"""
from __future__ import annotations

import re
import socket
import tempfile
import unittest
import urllib.request
from pathlib import Path
from unittest import mock
from urllib.parse import unquote, urlsplit

from src.core.database import Database
from src.services.constants import AppError
from src.services.ftp_publish import build_gallery_html
from src.services.photo_album_service import PhotoAlbumService
from src.services.qr_result_service import QRResultService
from src.services.result_server import LocalResultServer, _reserve_port


class _Base(unittest.TestCase):
    def setUp(self) -> None:
        pasta = tempfile.TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.raiz = Path(pasta.name)
        self.db = Database(self.raiz / "albericus.db", backup_dir=self.raiz / "b")


class PortaDoServidorTest(_Base):
    def _ocupar(self) -> int:
        ocupante = socket.socket()
        self.addCleanup(ocupante.close)
        ocupante.bind(("127.0.0.1", 0))
        ocupante.listen()
        return int(ocupante.getsockname()[1])

    def _servidor(self, porta: int, host: str = "127.0.0.1") -> LocalResultServer:
        servidor = LocalResultServer(QRResultService(self.db), host=host, port=porta)
        self.addCleanup(self._parar, servidor)
        return servidor

    @staticmethod
    def _parar(servidor: LocalResultServer) -> None:
        servidor.stop()
        if servidor._thread is not None:
            servidor._thread.join(10)

    def test_porta_ocupada_e_recusada_com_explicacao(self) -> None:
        porta = self._ocupar()
        with self.assertRaisesRegex(AppError, f"porta {porta}.*em uso"):
            self._servidor(porta).start()

    def test_portal_nao_fica_publicado_se_o_servidor_nao_subiu(self) -> None:
        servidor = self._servidor(self._ocupar())
        with self.assertRaises(AppError):
            servidor.publish_tournament(1, export_service=object())
        self.assertFalse(servidor.is_published(1))

    def test_porta_reservada_ja_aceita_conexao_antes_do_servidor_subir(self) -> None:
        reserva = _reserve_port("127.0.0.1", 0)
        self.addCleanup(reserva.close)
        with socket.create_connection(reserva.getsockname(), timeout=5) as cliente:
            self.assertEqual(reserva.getsockname(), cliente.getpeername())

    def test_endereco_devolvido_ja_responde_e_a_porta_liberada_serve(self) -> None:
        livre = socket.socket()
        livre.bind(("127.0.0.1", 0))
        porta = int(livre.getsockname()[1])
        servidor = self._servidor(porta)
        livre.listen()
        with self.assertRaises(AppError):
            servidor.start()
        livre.close()

        url = servidor.start()

        with urllib.request.urlopen(f"{url}/", timeout=10) as resposta:
            self.assertEqual(200, resposta.status)
        self.assertEqual(url, servidor.start(), "ligar de novo é o mesmo servidor")


class AlbumTest(_Base):
    def setUp(self) -> None:
        super().setUp()
        self.fotos = self.raiz / "fotos"
        self.fotos.mkdir()
        self.album = PhotoAlbumService(self.db)
        self.album.save_config({"host": "ftp.exemplo.com", "user": "u", "password": "p"})
        self.cliente = mock.Mock()

    def _publicar(self) -> dict:
        return self.album.publish_album(self.fotos, client_factory=lambda _config: self.cliente)

    def test_o_link_da_foto_leva_ao_arquivo_certo(self) -> None:
        nomes = ["mesa #1.jpg", "50%25 off.jpg", "quem?.jpg", "Ação & \"cia\".jpg"]
        pagina = build_gallery_html(nomes, "Fotos")
        pedidos = [unquote(urlsplit(src).path) for src in re.findall(r'src="([^"]*)"', pagina)]
        self.assertEqual(nomes, pedidos)

    def test_index_do_usuario_nao_e_trocado(self) -> None:
        (self.fotos / "a.jpg").write_bytes(b"jpg")
        pagina = self.fotos / "index.html"
        pagina.write_text("<h1>Site do torneio</h1>", encoding="utf-8")
        with self.assertRaisesRegex(AppError, "index.html"):
            self._publicar()
        self.assertEqual("<h1>Site do torneio</h1>", pagina.read_text(encoding="utf-8"))
        self.cliente.storbinary.assert_not_called()

    def test_publicar_de_novo_atualiza_a_galeria_inclusive_a_de_versao_anterior(self) -> None:
        (self.fotos / "a.jpg").write_bytes(b"jpg")
        self._publicar()
        pagina = self.fotos / "index.html"
        sem_marca = re.sub(r'  <meta name="generator"[^>]*>\n', "", pagina.read_text(encoding="utf-8"))
        pagina.write_text(sem_marca, encoding="utf-8")
        (self.fotos / "b.jpg").write_bytes(b"jpg")
        self.assertEqual(3, self._publicar()["total"])
        self.assertIn("b.jpg", pagina.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
