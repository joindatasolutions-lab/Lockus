"""Asignacion parcial: cada unidad y su atribucion se guardan en un SAVEPOINT."""

from datetime import UTC, datetime
from typing import Literal, Self
from uuid import UUID

from psycopg.errors import ExclusionViolation
from pydantic import AwareDatetime, BaseModel, Field, model_validator
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from lockus.core.problems import Problem
from lockus.db.models.customers import Customer
from lockus.domain.clients import assignments
from lockus.domain.clients.common import find
from lockus.domain.clients.schemas import AssignmentCreate, Input
from lockus.security.rbac import TenantContext


class BulkAssignmentCreate(Input):
    unit_ids: list[UUID] = Field(min_length=1, max_length=500)
    valid_from: AwareDatetime = Field(default_factory=lambda: datetime.now(UTC))

    @model_validator(mode="after")
    def unique_units(self) -> Self:
        if len(set(self.unit_ids)) != len(self.unit_ids):
            raise ValueError("Duplicate units")
        return self


class AssignedUnit(BaseModel):
    unit_id: UUID
    assignment_id: UUID


class SkippedUnit(BaseModel):
    unit_id: UUID
    code: Literal["unit_not_found", "overlaps_existing_assignment"]


class BulkAssignmentResult(BaseModel):
    assigned: list[AssignedUnit]
    skipped: list[SkippedUnit]


def create(
    db: Session,
    context: TenantContext,
    customer_id: UUID,
    actor_id: UUID,
    data: BulkAssignmentCreate,
) -> BulkAssignmentResult:
    find(db, context, Customer, customer_id)
    result = BulkAssignmentResult(assigned=[], skipped=[])
    payload = AssignmentCreate(customer_id=customer_id, valid_from=data.valid_from)
    # Orden estable de bloqueos para evitar deadlocks entre lotes concurrentes.
    for unit_id in sorted(data.unit_ids):
        try:
            with db.begin_nested():
                row = assignments.create(db, context, unit_id, actor_id, payload)
                assigned = AssignedUnit(unit_id=unit_id, assignment_id=row.id)
            result.assigned.append(assigned)
        except Problem as error:
            if error.status != 404 or error.code != "not_found":
                raise
            result.skipped.append(SkippedUnit(unit_id=unit_id, code="unit_not_found"))
        except IntegrityError as error:
            if not (
                isinstance(error.orig, ExclusionViolation)
                and error.orig.diag.constraint_name == "com_asignaciones_unidades_sin_solapes"
            ):
                raise
            result.skipped.append(SkippedUnit(unit_id=unit_id, code="overlaps_existing_assignment"))
    return result
