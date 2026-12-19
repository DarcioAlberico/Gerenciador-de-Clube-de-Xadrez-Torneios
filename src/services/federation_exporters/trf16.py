from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from src.domain.fide_player import effective_federation, fide_rating
from src.services.constants import AppError, FINAL_RESULTS, RESULT_POINTS, player_pairing_name
from src.services import friendly_mode
from src.services.results_registry import is_played_result
from src.services.federation_exporters.base import FederationExportFormat
from src.services.federation_exporters.trf16_records import (
    BLACK_FIRST,
    WHITE_FIRST,
    duplicate_fide_ids,
    initial_color,
    pending_result_cells,
    reciprocity_errors,
    record_xxc,
    record_xxe,
    record_xxr,
    submission_message,
)
from src.services.federation_exporters.trf25_records import record_250
from src.services.pairing.constraints import seeding_order
from src.services.pairing.standings_cut import players_as_of_round
from src.services.pairing.acceleration import (
    acceleration_spec,
    baku_acceleration_blocks,
    baku_initial_field,
    scheme_emits_250,
    scheme_is_baku,
    upper_share_size,
)


def write_trf_file(file_path: str | Path, content: str) -> None:
    """Grava o TRF num temporário ao lado e troca: o arquivo anterior nunca fica pela metade."""
    destino = Path(file_path)
    temporario = destino.with_name(f".{destino.name}.tmp")
    try:
        temporario.write_text(content, encoding="utf-8", newline="")
        os.replace(temporario, destino)
    finally:
        temporario.unlink(missing_ok=True)


@dataclass(frozen=True)
class _ValidationInput:
    """O que as regras de validação do TRF16 olham."""

    tournament_id: int
    tournament: dict[str, Any]
    settings: dict[str, Any]
    players: list[dict[str, Any]]
    rounds: list[dict[str, Any]]


_REQUIRED_TOURNAMENT_FIELDS = (
    ("location", "cidade/local"),
    ("start_date", "data de início"),
    ("end_date", "data de término"),
    ("time_control", "ritmo de jogo"),
)

# Problemas de cadastro do jogador, na ordem do relatório: primeiro o que
# falta, depois o que está preenchido fora do formato.
_PLAYER_PROBLEMS = (
    "FIDE ID",
    "data de nascimento",
    "federação",
    "rating FIDE",
    "FIDE ID numérico",
    "data de nascimento válida",
    "federação FIDE com 3 letras",
)


def _filled(value: Any) -> bool:
    return bool(str(value or "").strip())


class TRF16Exporter:
    format = FederationExportFormat(
        code="trf16",
        label="Chess-Results/TRF16",
        extension="trf",
    )

    def __init__(self, export_service: Any) -> None:
        self.export_service = export_service
        self.db = export_service.db

    def export(
        self,
        tournament_id: int,
        file_path: str | Path,
        *,
        submission: bool = False,
    ) -> list[str]:
        """Gera o TRF16. `submission=True` recusa arquivo com pendência crítica.

        No modo normal o arquivo sai com avisos — e o que o árbitro usa durante o
        evento. No modo submissão ele NÃO sai: resultado pendente, FIDE ID
        repetido ou mesa que não confere entre as duas linhas 001 viram uma lista
        de pendências, porque a federação recusaria o arquivo depois do envio
        (FED-03).
        """
        conteudo, players = self._render(tournament_id, up_to_round=None)
        warnings = self.validate(tournament_id)
        problemas = self._file_problems(conteudo, players)
        if submission and friendly_mode.played_as_friendly(self.db, tournament_id):
            # MA-06: o torneio amistoso flexibiliza entrada, rodada e atraso;
            # não vai para rating da federação.
            problemas = [friendly_mode.RATING_REFUSAL, *problemas]
        if submission and problemas:
            raise AppError(submission_message(problemas))
        warnings = [*warnings, *problemas]

        write_trf_file(file_path, conteudo)
        return warnings

    def render(self, tournament_id: int, *, up_to_round: int | None = None) -> str:
        """O conteúdo do TRF16, sem avisos e sem arquivo.

        E o que o motor de desempate recebe — e, pelo hash, a chave do cache
        dele (RGS-36). `up_to_round` corta as células nas rodadas do cálculo
        (`-n`): resultado digitado na rodada em aberto não muda o desempate.
        """
        return self._render(tournament_id, up_to_round=up_to_round)[0]

    def players(self, tournament_id: int, *, up_to_round: int | None = None) -> list[dict[str, Any]]:
        """Os jogadores do arquivo, na ordem do número inicial (índice 0 = n. 1).

        Quem lê o resultado do motor (desempate, pareamento) traduz o número do
        TRF por esta lista — a mesma que `render` numera.
        """
        tournament = self.db.get_tournament(tournament_id) or {}
        rounds = self._rounds(tournament_id, up_to_round)
        return self._players(
            tournament_id,
            self.db.get_tournament_settings(tournament_id) or {},
            self.export_service._trf_pairings_by_round(tournament, rounds),
            up_to_round,
        )

    def _rounds(self, tournament_id: int, up_to_round: int | None) -> list[dict[str, Any]]:
        rounds = sorted(self.db.list_rounds(tournament_id), key=lambda round_data: round_data["number"])
        if up_to_round is not None:
            rounds = [round_data for round_data in rounds if int(round_data["number"]) <= up_to_round]
        return rounds

    def _players(
        self,
        tournament_id: int,
        settings: dict[str, Any],
        pairings_by_round: dict[int, list[dict[str, Any]]],
        up_to_round: int | None,
    ) -> list[dict[str, Any]]:
        """Número inicial (start-rank) = ordem inicial do torneio (RGS-13).

        E o número de pareamento que o Gacrux lê. No retrato da rodada N
        (`up_to_round`), só quem existia nela (RGS-10, `standings_cut`): o
        entrante tardio inscrito depois de N não entra no desempate de N.
        """
        players = self.db.list_players(tournament_id, active_only=False)
        if up_to_round is not None:
            players = players_as_of_round(
                players,
                self.db.list_player_status_events(tournament_id),
                [
                    {**pairing, "round_number": number}
                    for number, pairings in pairings_by_round.items()
                    for pairing in pairings
                ],
                int(up_to_round),
            )
        return seeding_order(players, settings)

    def _render(
        self, tournament_id: int, *, up_to_round: int | None
    ) -> tuple[str, list[dict[str, Any]]]:
        tournament = self.db.get_tournament(tournament_id)
        if not tournament:
            raise AppError("Selecione um torneio válido.")

        settings = self.db.get_tournament_settings(tournament_id) or {}
        rounds = self._rounds(tournament_id, up_to_round)
        schedule = {
            int(item["round_number"]): str(item.get("date") or "").strip()
            for item in self.db.list_round_schedule(tournament_id)
        }
        is_team_tournament = tournament.get("competition_type") == "team"
        pairings_by_round = self.export_service._trf_pairings_by_round(tournament, rounds)
        players = self._players(tournament_id, settings, pairings_by_round, up_to_round)
        player_id_to_start_rank = {int(player["id"]): index for index, player in enumerate(players, start=1)}
        standings_by_player = self.export_service._trf_player_standings(
            tournament, players, up_to_round
        )
        # Dois números DIFERENTES, e de propósito (FED-03):
        #  - `round_count` (células de rodada) = o que JÁ ACONTECEU. Emitir
        #    célula de rodada futura faz o motor FIDE tratar o jogador como já
        #    resolvido naquela rodada e não parear ninguém;
        #  - `declared_rounds` (142/XXR e o calendário de datas) = o total do
        #    TORNEIO, que é o que o motor precisa saber para, por exemplo,
        #    reconhecer a última rodada.
        # O TRF25 usava o total configurado também nas células — era essa a
        # divergência entre os dois arquivos do mesmo torneio.
        round_count = max([int(round_data["number"]) for round_data in rounds], default=0)
        declared_rounds = max(int(tournament.get("rounds_count") or 0), round_count)
        teams = self.db.list_teams(tournament_id, active_only=False) if is_team_tournament else []

        service = self.export_service
        linha = service._trf_tournament_line
        evento = record_xxe(settings.get("fide_event_id"))
        linhas = self.header_lines(
            tournament_id,
            tournament,
            settings,
            players,
            teams if is_team_tournament else None,
            event_line=f"{evento}\r\n" if evento else "",
        )
        linhas.append(linha("142", str(declared_rounds)))
        # Extensões do dialeto TRF16 (FED-03): quem lê TRF16 espera `XXR`, e não
        # o `142`, que é registro TRF25.
        linhas.append(f"{record_xxr(declared_rounds)}\r\n")
        # Antes da R1, a cor gravada no torneio (RGS-14) — a que a R1 vai usar.
        cor_gravada = BLACK_FIRST if str(settings.get("initial_color") or "").upper() == "B" else WHITE_FIRST
        linhas.append(
            f"{record_xxc(initial_color(pairings_by_round.get(1, []), player_id_to_start_rank, cor_gravada))}\r\n"
        )
        aceleracao = self._acceleration_record_250(players, settings, declared_rounds, pairings_by_round)
        if aceleracao:
            linhas.append(aceleracao)
        linhas.append(service._trf_round_dates_line(declared_rounds, schedule))
        linhas.extend(
            service._trf_player_line(
                player,
                player_id_to_start_rank,
                standings_by_player,
                pairings_by_round,
                round_count,
                settings,
            )
            for player in players
        )
        linhas.extend(
            service._trf_team_line(team, player_id_to_start_rank) for team in teams
        )

        return "".join(linhas), players

    def header_lines(
        self,
        tournament_id: int,
        tournament: dict[str, Any],
        settings: dict[str, Any],
        players: list[dict[str, Any]],
        teams: list[dict[str, Any]] | None,
        *,
        event_line: str = "",
    ) -> list[str]:
        """Registros 012 a 122 — os mesmos no TRF16 e no TRF25 (RG2-29).

        O TRF25 montava a sua cópia, que divergiu: torneio individual saía com
        ``082 0`` e o 102 sem o FIDE ID do árbitro. ``teams`` é ``None`` no torneio
        individual: o 082 é o número de EQUIPES, e "082 0" descreve um torneio por
        equipes com zero equipes (FED-03). ``event_line`` é o XXE do dialeto TRF16.
        """
        service = self.export_service
        linha = service._trf_tournament_line
        linhas: list[str] = [
            linha("012", tournament["name"]),
            linha("022", tournament.get("location", "")),
            linha("032", settings.get("federation", "")),
            linha("042", service._trf_date(tournament.get("start_date"), long_year=True)),
            linha("052", service._trf_date(tournament.get("end_date"), long_year=True)),
            linha("062", str(len(players))),
            linha("072", str(sum(1 for player in players if fide_rating(player) > 0))),
        ]
        if teams is not None:
            linhas.append(linha("082", str(len(teams))))
        linhas.append(linha("092", service._trf_tournament_type(tournament, settings)))
        if event_line:
            linhas.append(event_line)
        linhas.append(linha("102", service._trf_chief_arbiter_text(tournament_id, settings)))
        linhas.extend(
            linha("112", deputy)
            for deputy in service._trf_deputy_arbiter_texts(tournament_id, settings)
        )
        linhas.append(linha("122", tournament.get("time_control", "")))
        return linhas

    @staticmethod
    def _file_problems(content: str, players: list[dict[str, Any]]) -> list[str]:
        """Pendências que só o ARQUIVO PRONTO revela (FED-03).

        Reciprocidade entre as duas linhas 001 de cada mesa, resultado pendente e
        FIDE ID repetido: as três coisas que fazem a federação recusar a
        submissão depois do envio.
        """
        linhas = content.splitlines()
        return [
            *reciprocity_errors(linhas),
            *pending_result_cells(linhas),
            *duplicate_fide_ids(players),
        ]

    @staticmethod
    def _acceleration_record_250(
        players: list[dict[str, Any]],
        settings: dict[str, Any],
        declared_rounds: int = 0,
        pairings_by_round: dict[int, list[dict[str, Any]]] | None = None,
    ) -> str | None:
        """Registro 250 — aceleração de pareamento, individual (§5.1).

        Emite só para esquemas que somam bônus de verdade (classico/custom). O
        spec vem da coluna `acceleration_method`: `bonus` por jogador nas rodadas
        `1..round_count`, aplicado ao topo `upper_fraction` do campo — exatamente
        o que o motor aplica em `pairing/acceleration.py`.

        Fica aqui, e não só no TRF25, porque é o registro que a implementação de
        referência LÊ (o `XXA` do dialeto TRF16 quebra o parser dela — ver
        `trf16_records`). Baku (FIDE C.04.7, RGS-30) sai em blocos de
        `baku_acceleration_blocks` — a mesma conta do pareamento — sobre o GA, que
        vai do n. 1 ao ultimo dele; `declared_rounds` e o total do torneio e
        `pairings_by_round` prova quem estava na R1.
        """
        method = str(settings.get("acceleration_method") or "none")
        if scheme_is_baku(method):
            mesas = [
                {**pairing, "round_number": number}
                for number, pairings in (pairings_by_round or {}).items()
                for pairing in pairings
            ]
            total, late_above = baku_initial_field(
                [int(player["id"]) for player in players],
                [int(player["id"]) for player in players_as_of_round(players, [], mesas, 1)],
            )
            blocks = baku_acceleration_blocks(total, declared_rounds, late_above)
            return "".join(
                record_250(0.0, vp, first_round, last_round, [first, last])
                for vp, first_round, last_round, first, last in blocks
            ) or None
        if not scheme_emits_250(method):
            return None
        spec = acceleration_spec(method)
        upper = upper_share_size(len(players), spec.get("upper_fraction", 0.5))
        round_count = int(spec.get("round_count", 0) or 0)
        bonus = float(spec.get("bonus", 0.0) or 0.0)
        if upper <= 0 or round_count <= 0 or bonus <= 0:
            return None
        return record_250(0.0, bonus, 1, round_count, [1, upper])

    def validate(self, tournament_id: int) -> list[str]:
        """Pendências do TRF16, na ordem em que o árbitro as lê.

        Recusa (``AppError``) o que não tem como exportar; o resto é uma lista de
        regras, cada uma devolvendo as suas pendências.
        """
        data = self._validation_input(tournament_id)
        rules = (
            self._friendly_warnings,
            self._tournament_field_warnings,
            self._federation_warnings,
            self._fide_event_warnings,
            self._chief_arbiter_warnings,
            self._initial_order_warnings,
            self._round_warnings,
            self._special_result_warnings,
            self._missing_round_date_warnings,
            self._invalid_round_date_warnings,
            self._tournament_date_warnings,
            self._player_warnings,
        )
        return [warning for rule in rules for warning in rule(data)]

    def _validation_input(self, tournament_id: int) -> _ValidationInput:
        """Dados da validação; recusa torneio inexistente, sem jogadores, sem nome ou sem equipes."""
        tournament = self.db.get_tournament(tournament_id)
        if not tournament:
            raise AppError("Selecione um torneio válido.")
        players = self.db.list_players(tournament_id, active_only=False)
        if not players:
            raise AppError("Cadastre jogadores antes de exportar para Chess-Results/TRF16.")
        if not str(tournament.get("name") or "").strip():
            raise AppError("Informe o nome do torneio antes de exportar para Chess-Results/TRF16.")
        if tournament.get("competition_type") == "team" and not self.db.list_teams(tournament_id, active_only=False):
            raise AppError("Cadastre equipes antes de exportar um TRF16 por equipes.")
        return _ValidationInput(
            tournament_id=tournament_id,
            tournament=tournament,
            settings=self.db.get_tournament_settings(tournament_id) or {},
            players=players,
            rounds=self.db.list_rounds(tournament_id),
        )

    def _friendly_warnings(self, data: _ValidationInput) -> list[str]:
        if friendly_mode.played_as_friendly(self.db, data.tournament_id):
            return [friendly_mode.RATING_REFUSAL]
        return []

    @staticmethod
    def _tournament_field_warnings(data: _ValidationInput) -> list[str]:
        return [
            f"Torneio sem {label}."
            for field, label in _REQUIRED_TOURNAMENT_FIELDS
            if not str(data.tournament.get(field) or "").strip()
        ]

    def _federation_warnings(self, data: _ValidationInput) -> list[str]:
        federation = str(data.settings.get("federation") or "").strip()
        if not federation:
            return ["Torneio sem federação FIDE."]
        if not self.export_service._trf_valid_federation_code(federation):
            return ["Federação FIDE do torneio deve ter 3 letras."]
        return []

    @staticmethod
    def _fide_event_warnings(data: _ValidationInput) -> list[str]:
        fide_rated = str(data.settings.get("tournament_profile") or "").strip() == "fide"
        if fide_rated and not str(data.settings.get("fide_event_id") or "").strip():
            return ["Torneio FIDE-rated sem FIDE Event-ID."]
        return []

    def _chief_arbiter_warnings(self, data: _ValidationInput) -> list[str]:
        if self.export_service._trf_chief_arbiter(data.tournament_id, data.settings):
            return []
        return ["Torneio sem árbitro-chefe."]

    @staticmethod
    def _initial_order_warnings(data: _ValidationInput) -> list[str]:
        if str(data.settings.get("initial_order") or "").strip() != "manual":
            return []
        return [
            "Ordem inicial “Manual” não tem onde ser gravada: a numeração do TRF e o "
            "emparceiramento seguem o rating principal."
        ]

    def _round_warnings(self, data: _ValidationInput) -> list[str]:
        warnings: list[str] = []
        if not data.rounds:
            warnings.append("Torneio sem rodadas geradas; jogadores serão exportados sem resultados.")
        open_rounds = [
            str(round_data["number"])
            for round_data in data.rounds
            if str(round_data.get("status") or "") != "closed"
        ]
        if open_rounds:
            warnings.append(f"Rodadas ainda não fechadas: {', '.join(open_rounds)}.")
        pending_rounds = self.export_service._trf_pending_result_rounds(data.tournament, data.rounds)
        if pending_rounds:
            warnings.append(f"Rodadas com resultados pendentes/incompletos: {', '.join(pending_rounds)}.")
        return warnings

    def _special_result_warnings(self, data: _ValidationInput) -> list[str]:
        return self._result_status_warnings(data.tournament_id, data.tournament, data.rounds)

    def _round_dates(self, tournament_id: int) -> dict[int, str]:
        """Data de cada rodada no calendário (vazia quando não marcada)."""
        return {
            int(item["round_number"]): str(item.get("date") or "").strip()
            for item in self.db.list_round_schedule(tournament_id)
        }

    def _missing_round_date_warnings(self, data: _ValidationInput) -> list[str]:
        dates = self._round_dates(data.tournament_id)
        rounds_count = int(data.tournament.get("rounds_count") or 0)
        missing = [str(number) for number in range(1, rounds_count + 1) if not dates.get(number)]
        return [f"Rodadas sem data no calendário: {', '.join(missing)}."] if missing else []

    def _invalid_round_date_warnings(self, data: _ValidationInput) -> list[str]:
        invalid = [
            str(number)
            for number, date_value in self._round_dates(data.tournament_id).items()
            if date_value and not self.export_service._trf_date_is_valid(date_value)
        ]
        return [f"Rodadas com data inválida no calendário: {', '.join(invalid)}."] if invalid else []

    def _tournament_date_warnings(self, data: _ValidationInput) -> list[str]:
        return [
            f"Torneio com {label} inválida."
            for field, label in (("start_date", "data de início"), ("end_date", "data de término"))
            if _filled(data.tournament.get(field))
            and not self.export_service._trf_date_is_valid(data.tournament.get(field))
        ]

    def _player_warnings(self, data: _ValidationInput) -> list[str]:
        """Uma linha por problema (na ordem de ``_PLAYER_PROBLEMS``) com os nomes de quem o tem."""
        problems = [
            (player_pairing_name(player), self._player_problems(player, data.settings))
            for player in data.players
        ]
        return [
            warning
            for problem in _PLAYER_PROBLEMS
            for warning in self.export_service._trf_missing_field_warnings(
                problem, [name for name, found in problems if problem in found]
            )
        ]

    def _player_problems(self, player: dict[str, Any], settings: dict[str, Any]) -> set[str]:
        """O que falta (ou está errado) no cadastro FIDE de um jogador.

        Campo vazio é "falta"; preenchido e fora do formato é "inválido" — nunca os dois.
        """
        service = self.export_service
        fide_id = str(player.get("fide_id") or "").strip()
        birth_date = player.get("birth_date")
        federation = effective_federation(player, settings)
        checks = {
            "FIDE ID": not fide_id,
            "FIDE ID numérico": bool(fide_id) and not fide_id.isdigit(),
            "data de nascimento": not _filled(birth_date),
            "data de nascimento válida": _filled(birth_date) and not service._trf_date_is_valid(birth_date),
            "federação": not federation,
            "federação FIDE com 3 letras": bool(federation) and not service._trf_valid_federation_code(federation),
            "rating FIDE": fide_rating(player) <= 0,
        }
        return {problem for problem, found in checks.items() if found}

    def validation_report_rows(self, tournament_id: int) -> list[list[object]]:
        tournament = self.db.get_tournament(tournament_id)
        if not tournament:
            raise AppError("Selecione um torneio válido.")
        rounds = self.db.list_rounds(tournament_id)
        summary = self.result_summary(tournament_id, tournament, rounds)
        rows: list[list[object]] = [
            ["Resumo", "Partidas jogadas", summary["played"]],
            ["Resumo", "Byes", summary["byes"]],
            ["Resumo", "WO", summary["forfeits"]],
            ["Resumo", "Dupla ausência", summary["double_absences"]],
            ["Resumo", "Não emparceirados", summary["unpaired"]],
        ]
        rows.extend(["Pendência", warning, ""] for warning in self.validate(tournament_id))
        return rows

    def _result_status_warnings(
        self,
        tournament_id: int,
        tournament: dict[str, Any],
        rounds: list[dict[str, Any]],
    ) -> list[str]:
        summary = self.result_summary(tournament_id, tournament, rounds)
        warnings: list[str] = []
        if summary["byes"]:
            warnings.append(f"TRF16 contém {summary['byes']} bye(s).")
        if summary["forfeits"]:
            warnings.append(f"TRF16 contém {summary['forfeits']} resultado(s) por W.O.")
        if summary["double_absences"]:
            warnings.append(f"TRF16 contém {summary['double_absences']} dupla(s) ausência(s).")
        if summary["unpaired"]:
            warnings.append(f"TRF16 contém {summary['unpaired']} jogador(es) não emparceirado(s) em rodadas geradas.")
        return warnings

    def result_summary(
        self,
        tournament_id: int,
        tournament: dict[str, Any],
        rounds: list[dict[str, Any]],
    ) -> dict[str, int]:
        summary = {
            "played": 0,
            "byes": 0,
            "forfeits": 0,
            "double_absences": 0,
            "pending": 0,
            "unpaired": 0,
        }
        if tournament.get("competition_type") == "team":
            for round_data in rounds:
                for match in self.db.list_team_matches_for_round(int(round_data["id"])):
                    if match.get("is_bye"):
                        summary["byes"] += 1
                        continue
                    for board in self.db.list_team_boards(int(match["id"])):
                        self._count_result(summary, str(board.get("result") or ""), is_bye=False)
            return summary

        active_player_ids = {
            int(player["id"])
            for player in self.db.list_players(tournament_id, active_only=True)
        }
        for round_data in rounds:
            paired_player_ids: set[int] = set()
            for pairing in self.db.get_pairings_for_round(int(round_data["id"])):
                is_bye = bool(pairing.get("is_bye"))
                white_id = int(pairing.get("white_player_id") or 0)
                black_id = int(pairing.get("black_player_id") or 0)
                if white_id:
                    paired_player_ids.add(white_id)
                if black_id:
                    paired_player_ids.add(black_id)
                self._count_result(summary, str(pairing.get("result") or ""), is_bye=is_bye)
            summary["unpaired"] += len(active_player_ids - paired_player_ids)
        return summary

    @staticmethod
    def _count_result(summary: dict[str, int], result: str, *, is_bye: bool) -> None:
        if is_bye:
            summary["byes"] += 1
            return
        # Resultado por decisão do árbitro conta como PARTIDA JOGADA (ARB-02):
        # a mesa aconteceu, só não é ratavel. Somar com o W.O. diria ao árbitro
        # que houve uma ausência que não houve.
        if is_played_result(result):
            summary["played"] += 1
        elif result in {"1F-0F", "0F-1F"}:
            summary["forfeits"] += 1
        elif result == "0F-0F":
            summary["double_absences"] += 1
        elif not result or result not in FINAL_RESULTS or result not in RESULT_POINTS:
            summary["pending"] += 1
