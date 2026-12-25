"""Roda um comando numa área de trabalho OCULTA do Windows.

Os testes ``gui`` e as capturas de tela abrem janelas de verdade. Rodados por
aqui, elas nascem numa área de trabalho à parte (``CreateDesktop``): existem,
são desenhadas e recebem eventos, mas nunca aparecem na tela nem roubam o foco
de quem está usando o computador. Os processos filhos herdam a área e a
prioridade de CPU, que fica abaixo do normal. Com o computador muito ocupado,
essa prioridade quase para o comando (o disco responde umas 17 vezes mais
devagar): use ``--prioridade normal`` e menos processos ao mesmo tempo.

Uso:
    uv run --extra dev python scripts/hidden_desktop.py python -m pytest -m gui
    uv run --extra dev python scripts/hidden_desktop.py --timeout 900 python tools/ui_shot.py

A saída e o código de retorno são os do comando. Se o executor morrer ou o
tempo acabar, o comando e todos os filhos morrem junto (job object).
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import uuid

CODIGO_TEMPO_ESGOTADO = 124


def _handles_herdaveis() -> list:
    """Entrada, saída e erro deste processo, em cópias que o filho pode herdar."""
    import msvcrt

    import win32api
    import win32con

    processo = win32api.GetCurrentProcess()
    with open("NUL", encoding="utf-8") as nulo:
        origens = [msvcrt.get_osfhandle(nulo.fileno())]
        for fluxo in (sys.stdout, sys.stderr):
            fluxo.flush()
            origens.append(msvcrt.get_osfhandle(fluxo.fileno()))
        return [
            win32api.DuplicateHandle(processo, origem, processo, 0, True, win32con.DUPLICATE_SAME_ACCESS)
            for origem in origens
        ]


def _job_que_mata_os_filhos():
    import win32job

    job = win32job.CreateJobObject(None, "")
    limites = win32job.QueryInformationJobObject(job, win32job.JobObjectExtendedLimitInformation)
    limites["BasicLimitInformation"]["LimitFlags"] |= win32job.JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
    win32job.SetInformationJobObject(job, win32job.JobObjectExtendedLimitInformation, limites)
    return job


def rodar(comando: list[str], timeout: float | None = None, prioridade: str = "baixa") -> int:
    """Roda ``comando`` na área oculta, espera e devolve o código de retorno."""
    import win32con
    import win32event
    import win32job
    import win32process
    import win32service

    classe = {
        "baixa": win32process.BELOW_NORMAL_PRIORITY_CLASS,
        "normal": win32process.NORMAL_PRIORITY_CLASS,
    }[prioridade]
    executavel = shutil.which(comando[0])
    if executavel is None:
        raise FileNotFoundError(comando[0])

    nome = f"albericus_oculta_{uuid.uuid4().hex[:8]}"
    area = win32service.CreateDesktop(nome, 0, win32con.GENERIC_ALL, None)
    job = _job_que_mata_os_filhos()
    try:
        inicio = win32process.STARTUPINFO()
        inicio.lpDesktop = nome
        inicio.dwFlags = win32con.STARTF_USESTDHANDLES
        inicio.hStdInput, inicio.hStdOutput, inicio.hStdError = _handles_herdaveis()
        # Suspenso até entrar no job: nenhum neto escapa antes disso.
        processo, linha, _, _ = win32process.CreateProcess(
            None,
            subprocess.list2cmdline([executavel, *comando[1:]]),
            None,
            None,
            True,
            win32con.CREATE_SUSPENDED | win32con.CREATE_NO_WINDOW | classe,
            None,
            None,
            inicio,
        )
        win32job.AssignProcessToJobObject(job, processo)
        win32process.ResumeThread(linha)
        espera = win32event.INFINITE if timeout is None else int(timeout * 1000)
        if win32event.WaitForSingleObject(processo, espera) == win32event.WAIT_TIMEOUT:
            print(f"hidden_desktop: tempo esgotado ({timeout:g}s)", file=sys.stderr)
            return CODIGO_TEMPO_ESGOTADO
        return win32process.GetExitCodeProcess(processo)
    finally:
        job.Close()
        area.CloseDesktop()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Roda um comando numa área de trabalho oculta do Windows.")
    parser.add_argument("--timeout", type=float, default=None, help="segundos até desistir (padrão: sem limite)")
    parser.add_argument("--prioridade", choices=("baixa", "normal"), default="baixa", help="prioridade de CPU")
    parser.add_argument("comando", nargs=argparse.REMAINDER)
    args = parser.parse_args(argv)
    if not args.comando:
        parser.error("diga o comando a rodar")
    if sys.platform != "win32":
        parser.error("só existe no Windows; no Linux use xvfb-run")
    return rodar(args.comando, args.timeout, args.prioridade)


if __name__ == "__main__":
    raise SystemExit(main())
