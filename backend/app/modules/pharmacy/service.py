"""Drug search, alternatives and the interaction checker. No HTTP here.

Safety rules (SAFETY_RULES.md): a dose is never returned unless the drug's data
is verified, and every answer carries its verification status. "No interaction
found" only means the database has no rule: it is never proof of safety.
"""

import uuid
from itertools import combinations

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.modules.pharmacy.models import Drug, InteractionRule, Severity, Verification
from app.modules.pharmacy.schemas import (
    DOSE_HIDDEN,
    DrugOut,
    DrugSummary,
    Finding,
    InteractionResult,
)

RANK = {
    Severity.NONE.value: 0,
    Severity.MINOR.value: 1,
    Severity.MODERATE.value: 2,
    Severity.SEVERE.value: 3,
}


def normalize(ingredient: str) -> str:
    return ingredient.strip().lower()


def pair_key(first: str, second: str) -> tuple[str, str]:
    a, b = normalize(first), normalize(second)
    return (a, b) if a <= b else (b, a)


def _out(drug: Drug) -> DrugOut:
    verified = drug.verification_status == Verification.VERIFIED.value
    return DrugOut(
        id=drug.id,
        brand=drug.brand,
        active_ingredient=drug.active_ingredient,
        strength=drug.strength,
        form=drug.form,
        manufacturer=drug.manufacturer,
        indications=drug.indications,
        contraindications=drug.contraindications,
        dose_guidance=drug.dose_guidance if verified else None,
        dose_guidance_note=None
        if verified or drug.dose_guidance is None
        else DOSE_HIDDEN,
        source=drug.source,
        verification_status=drug.verification_status,  # type: ignore[arg-type]
    )


def _summary(drug: Drug) -> DrugSummary:
    return DrugSummary(
        id=drug.id,
        brand=drug.brand,
        active_ingredient=drug.active_ingredient,
        strength=drug.strength,
        verification_status=drug.verification_status,  # type: ignore[arg-type]
    )


def search(db: Session, query: str, *, limit: int, offset: int) -> list[DrugOut]:
    term = f"%{query.strip().lower()}%"
    stmt = (
        select(Drug)
        .where(
            or_(
                Drug.brand.ilike(term),
                Drug.active_ingredient.ilike(term),
            )
        )
        .order_by(Drug.brand, Drug.strength, Drug.id)
        .limit(limit)
        .offset(offset)
    )
    return [_out(drug) for drug in db.scalars(stmt).all()]


def _get(db: Session, drug_id: uuid.UUID) -> Drug:
    drug = db.get(Drug, drug_id)
    if drug is None:
        raise AppError(404, "NOT_FOUND", "Drug not found.")
    return drug


def read(db: Session, drug_id: uuid.UUID) -> DrugOut:
    return _out(_get(db, drug_id))


def alternatives(db: Session, drug_id: uuid.UUID) -> list[DrugOut]:
    """Other drugs with the same active ingredient and the same strength."""
    drug = _get(db, drug_id)
    rows = db.scalars(
        select(Drug)
        .where(
            Drug.active_ingredient == drug.active_ingredient,
            Drug.strength == drug.strength,
            Drug.id != drug.id,
        )
        .order_by(Drug.brand, Drug.id)
    ).all()
    return [_out(row) for row in rows]


def check_interactions(db: Session, drug_ids: list[uuid.UUID]) -> InteractionResult:
    drugs = [_get(db, drug_id) for drug_id in drug_ids]
    ingredients = {d.active_ingredient for d in drugs}
    rules = db.scalars(
        select(InteractionRule).where(
            InteractionRule.ingredient_a.in_(ingredients),
            InteractionRule.ingredient_b.in_(ingredients),
        )
    ).all()
    by_pair = {(r.ingredient_a, r.ingredient_b): r for r in rules}

    findings: list[Finding] = []
    for first, second in combinations(drugs, 2):
        rule = by_pair.get(pair_key(first.active_ingredient, second.active_ingredient))
        if rule is None:
            findings.append(
                Finding(
                    drug_a=_summary(first),
                    drug_b=_summary(second),
                    severity="none",
                    description=(
                        "No interaction found in this database. That is not proof "
                        "that the combination is safe."
                    ),
                    source="No rule in database",
                    verification_status="unverified",
                )
            )
        else:
            findings.append(
                Finding(
                    drug_a=_summary(first),
                    drug_b=_summary(second),
                    severity=rule.severity,  # type: ignore[arg-type]
                    description=rule.description,
                    source=rule.source,
                    verification_status=rule.verification_status,  # type: ignore[arg-type]
                )
            )
    findings.sort(key=lambda f: -RANK[f.severity])
    overall = max((f.severity for f in findings), key=lambda s: RANK[s])
    all_verified = all(d.verification_status == "verified" for d in drugs) and all(
        f.verification_status == "verified" for f in findings
    )
    return InteractionResult(
        drugs=[_summary(d) for d in drugs],
        findings=findings,
        overall_severity=overall,
        verification_status="verified" if all_verified else "unverified",
    )
