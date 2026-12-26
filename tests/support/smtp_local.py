"""Um servidor SMTP de mentira em 127.0.0.1, para testar o envio sem rede.

Fala o mínimo do protocolo, sem TLS (quem testa troca ``SMTP.starttls`` por
nada), e anota conexões e destinatários. Pode ficar mudo, como a porta 465 fica
para quem não fala TLS, cair na N-ésima mensagem ou recusar tudo depois da cota.
"""
from __future__ import annotations

import socket
import threading
from contextlib import suppress


class SmtpLocal:
    def __init__(self, *, mudo: bool = False, cai_na: int = 0, recusa: tuple[str, ...] = (), cota: int = 0) -> None:
        self.mudo = mudo
        self.cai_na = cai_na
        self.recusa = recusa
        self.cota = cota
        self.conexoes = 0
        self.entregues: list[str] = []
        self._abertas: list[socket.socket] = []
        self._porta = socket.create_server(("127.0.0.1", 0))
        self.port = int(self._porta.getsockname()[1])
        threading.Thread(target=self._aceita, daemon=True).start()

    def close(self) -> None:
        for aberta in (self._porta, *self._abertas):
            with suppress(OSError):
                aberta.close()

    def _aceita(self) -> None:
        with suppress(OSError):
            while True:
                conexao, _origem = self._porta.accept()
                self.conexoes += 1
                self._abertas.append(conexao)
                if not self.mudo:
                    threading.Thread(target=self._atende, args=(conexao,), daemon=True).start()

    def _atende(self, conexao: socket.socket) -> None:
        with suppress(OSError):
            conexao.sendall(b"220 local\r\n")
            destino = ""
            leitor = conexao.makefile("rb")
            while linha := leitor.readline():
                comando = linha.decode("ascii", "replace").strip()
                verbo = comando.split(" ")[0].upper()
                resposta = "250 ok"
                if verbo == "RCPT":
                    destino = comando.split("<")[1].split(">")[0]
                    if destino in self.recusa:
                        resposta = "550 caixa inexistente"
                elif verbo == "DATA":
                    if self.cai_na and len(self.entregues) + 1 >= self.cai_na:
                        self.cai_na = 0
                        conexao.shutdown(socket.SHUT_RDWR)
                        return
                    conexao.sendall(b"354 manda\r\n")
                    while leitor.readline() not in (b".\r\n", b""):
                        pass
                    if self.cota and len(self.entregues) >= self.cota:
                        resposta = "550 5.4.5 Daily user sending limit exceeded"
                    else:
                        self.entregues.append(destino)
                elif verbo == "QUIT":
                    resposta = "221 tchau"
                conexao.sendall(f"{resposta}\r\n".encode())
                if verbo == "QUIT":
                    conexao.close()
                    return
