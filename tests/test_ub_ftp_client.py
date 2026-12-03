"""``make_ftp_client`` (CRAP 73,0): da configuração salva à sessão FTP aberta.

Nenhum teste abre conexão de verdade. A parte que decide — host, porta, TLS,
modo passivo — é conferida direto no que ela devolve; a parte que conversa com
o servidor é conferida com um ``ftplib.FTP`` falso que só anota os comandos,
para fixar a ordem que o protocolo exige (``prot_p`` só depois do login).
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from src.core.database import Database
from src.services import ftp_publish
from src.services.photo_album_service import PhotoAlbumService


class _FtpFalso:
    """Anota cada comando, como ``ftplib.FTP`` os receberia, sem rede."""

    tls = False

    def __init__(self) -> None:
        self.comandos: list[tuple[Any, ...]] = []

    def connect(self, host: str, port: int, timeout: float) -> None:
        self.comandos.append(("connect", host, port, timeout))

    def login(self, user: str, password: str) -> None:
        self.comandos.append(("login", user, password))

    def prot_p(self) -> None:
        self.comandos.append(("prot_p",))

    def set_pasv(self, passive: bool) -> None:
        self.comandos.append(("set_pasv", passive))

    def voidcmd(self, command: str) -> str:
        self.comandos.append(("voidcmd", command))
        return "200 OK"

    def quit(self) -> None:
        self.comandos.append(("quit",))


class _FtpTlsFalso(_FtpFalso):
    tls = True


@pytest.fixture
def ftp_falso(monkeypatch: pytest.MonkeyPatch) -> list[_FtpFalso]:
    """Troca as classes do ``ftplib`` pelas falsas; a lista guarda os clientes criados."""
    criados: list[_FtpFalso] = []

    def fabrica(classe: type[_FtpFalso]):
        def nova() -> _FtpFalso:
            cliente = classe()
            criados.append(cliente)
            return cliente

        return nova

    monkeypatch.setattr(ftp_publish.ftplib, "FTP", fabrica(_FtpFalso))
    monkeypatch.setattr(ftp_publish.ftplib, "FTP_TLS", fabrica(_FtpTlsFalso))
    return criados


class TestConfiguracaoDaConexao:
    def test_sem_host_e_recusado(self) -> None:
        with pytest.raises(ValueError, match="host FTP"):
            ftp_publish.make_ftp_client({"host": "   ", "port": 21})

    @pytest.mark.parametrize(
        ("porta", "esperada"),
        [(2121, 2121), ("2121", 2121), (None, 21), ("", 21), ("abc", 21), (0, 21)],
    )
    def test_porta_ilegivel_ou_ausente_e_a_21(self, ftp_falso, porta, esperada) -> None:
        ftp_publish.make_ftp_client({"host": "ftp.exemplo.com", "port": porta})

        (cliente,) = ftp_falso
        assert cliente.comandos[0] == ("connect", "ftp.exemplo.com", esperada, 30)

    def test_sem_tls_entra_com_usuario_e_senha_em_modo_passivo(self, ftp_falso) -> None:
        cliente = ftp_publish.make_ftp_client({"host": " ftp.exemplo.com ", "user": "u", "password": "s"})

        assert cliente is ftp_falso[0]
        assert not cliente.tls
        assert cliente.comandos == [
            ("connect", "ftp.exemplo.com", 21, 30),
            ("login", "u", "s"),
            ("set_pasv", True),
        ]

    def test_com_tls_protege_o_canal_de_dados_depois_do_login(self, ftp_falso) -> None:
        cliente = ftp_publish.make_ftp_client(
            {"host": "ftp.exemplo.com", "user": "u", "password": "s", "use_tls": True, "passive": False}
        )

        assert cliente.tls
        assert cliente.comandos == [
            ("connect", "ftp.exemplo.com", 21, 30),
            ("login", "u", "s"),
            ("prot_p",),
            ("set_pasv", False),
        ]

    def test_sem_usuario_entra_com_texto_vazio(self, ftp_falso) -> None:
        cliente = ftp_publish.make_ftp_client({"host": "h", "user": None, "password": None})

        assert ("login", "", "") in cliente.comandos

    def test_fabrica_injetada_recebe_a_config_e_dispensa_o_ftplib(self, ftp_falso) -> None:
        config = {"host": "", "port": "abc"}
        recebida: list[dict] = []

        cliente = ftp_publish.make_ftp_client(config, lambda cfg: recebida.append(cfg) or "cliente")

        assert cliente == "cliente"
        assert recebida == [config]
        assert ftp_falso == []


class TestTestarConexaoPeloServico:
    def test_config_salva_com_tls_abre_sessao_protegida_e_fecha(self, tmp_path: Path, ftp_falso) -> None:
        servico = PhotoAlbumService(Database(tmp_path / "albericus.db", backup_dir=tmp_path / "backups"))
        servico.save_config(
            {"host": "ftp.exemplo.com", "port": 990, "user": "u", "password": "segredo", "use_tls": True}
        )

        assert servico.test_connection() is True

        (cliente,) = ftp_falso
        assert cliente.tls
        assert cliente.comandos == [
            ("connect", "ftp.exemplo.com", 990, 30),
            ("login", "u", "segredo"),
            ("prot_p",),
            ("set_pasv", True),
            ("voidcmd", "NOOP"),
            ("quit",),
        ]


class TestConfiguracaoLidaSemRede:
    def test_config_vira_conexao_decidida(self) -> None:
        assert ftp_publish.ftp_settings(
            {"host": " h ", "port": "2121", "user": "u", "password": "s", "use_tls": 1, "passive": 0}
        ) == ftp_publish.FtpSettings(host="h", port=2121, user="u", password="s", use_tls=True, passive=False)

    def test_senha_nao_aparece_quando_a_conexao_e_impressa(self) -> None:
        texto = repr(ftp_publish.ftp_settings({"host": "h", "password": "segredo-ftp"}))

        assert "segredo-ftp" not in texto
        assert "host='h'" in texto
