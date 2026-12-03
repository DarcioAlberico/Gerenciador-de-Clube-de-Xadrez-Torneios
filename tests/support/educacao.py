"""Cenário pedagógico para os testes de caracterização da educação (ub-mode).

Banco temporário de verdade e os serviços como a tela os usa: escola, turmas,
nível, lista de treino, aluno e exercício criados pelos serviços públicos.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from src.core.database import Database
from src.core.services import (
    ClubService,
    ExerciseService,
    LearningLevelService,
    MemberService,
    TrainingService,
)


@dataclass
class Escola:
    db: Database
    clubes: ClubService
    niveis: LearningLevelService
    membros: MemberService
    aulas: TrainingService
    exercicios: ExerciseService
    escola_id: int
    turma_id: int
    outra_turma_id: int
    outra_escola_id: int
    turma_da_outra_escola_id: int
    nivel_id: int

    def lista(self, **campos: object) -> int:
        dados = {"club_id": self.escola_id, "name": "Lista de garfos", "status": "ready", **campos}
        return self.exercicios.save_training_list(dados)

    def exercicio(self, **campos: object) -> int:
        dados = {"club_id": self.escola_id, "title": "Mate em 1", **campos}
        return self.exercicios.save_exercise(dados)

    def aluno(self, nome: str = "Aluno Tático") -> int:
        return self.membros.create_member(
            {"name": nome, "club_id": self.escola_id, "member_type": "aluno", "status": "active"}
        )

    def aula(self, **campos: object) -> int:
        dados = {"club_id": self.escola_id, "title": "Aula de táticas", **campos}
        return self.aulas.save_session(dados)


def montar_escola(pasta: Path) -> Escola:
    db = Database(pasta / "albericus.db", backup_dir=pasta / "backups")
    clubes = ClubService(db)
    niveis = LearningLevelService(db)
    escola_id = clubes.save_profile({"name": "Escola Tática", "kind": "school"}, club_id=None)
    outra_escola_id = clubes.save_profile({"name": "Outra Escola", "kind": "school"}, club_id=None)
    return Escola(
        db=db,
        clubes=clubes,
        niveis=niveis,
        membros=MemberService(db),
        aulas=TrainingService(db),
        exercicios=ExerciseService(db),
        escola_id=escola_id,
        turma_id=clubes.save_class({"club_id": escola_id, "name": "Turma A"}),
        outra_turma_id=clubes.save_class({"club_id": escola_id, "name": "Turma B"}),
        outra_escola_id=outra_escola_id,
        turma_da_outra_escola_id=clubes.save_class({"club_id": outra_escola_id, "name": "Turma X"}),
        nivel_id=niveis.create_level({"name": "Tática Básica", "display_order": 7}),
    )
