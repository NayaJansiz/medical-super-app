"""CSV drug import. No HTTP here.

Imported rows are always unverified (so their dose is never shown) and flagged
synthetic. A file-level problem rejects the whole file; a bad row is reported
and the good rows still go in. Cell contents are never logged or audited.
"""

import csv
import io
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.modules.audit import service as audit
from app.modules.auth.models import User
from app.modules.pharmacy.models import Drug, Verification
from app.modules.pharmacy.schemas import ImportResult, RowError
from app.modules.pharmacy.service import normalize

MAX_BYTES = 2 * 1024 * 1024
MAX_ROWS = 1000
REQUIRED = ("brand", "active_ingredient", "strength", "form", "source")
OPTIONAL = ("manufacturer", "indications", "contraindications", "dose_guidance")

LongText = Annotated[str, Field(max_length=2000)] | None


class DrugRow(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    brand: str = Field(min_length=1, max_length=120)
    active_ingredient: str = Field(min_length=1, max_length=120)
    strength: str = Field(min_length=1, max_length=40)
    form: str = Field(min_length=1, max_length=40)
    source: str = Field(min_length=1, max_length=200)
    manufacturer: Annotated[str, Field(max_length=120)] | None = None
    indications: LongText = None
    contraindications: LongText = None
    dose_guidance: LongText = None

    @field_validator("*")
    @classmethod
    def _no_nul(cls, value: str | None) -> str | None:
        # PostgreSQL cannot store NUL; catch it here instead of failing the insert.
        if value is not None and "\x00" in value:
            raise ValueError("contains a NUL character")
        return value or None


def _bad_file(code: str, message: str) -> AppError:
    return AppError(400, code, message)


def _parse(content: bytes) -> list[list[str]]:
    if len(content) > MAX_BYTES:
        raise _bad_file("FILE_TOO_LARGE", "The file is larger than 2 MB.")
    try:
        text = content.decode("utf-8-sig")  # Excel adds a byte order mark
        records = list(csv.reader(io.StringIO(text, newline=""), strict=True))
    except (UnicodeDecodeError, csv.Error):
        raise _bad_file("INVALID_CSV", "The file is not a UTF-8 CSV file.") from None
    if not records:
        raise _bad_file("INVALID_CSV", "The file is empty.")
    header = [name.strip().lower() for name in records[0]]
    missing = [name for name in REQUIRED if name not in header]
    unknown = [name for name in header if name not in REQUIRED + OPTIONAL]
    if missing or unknown or len(set(header)) != len(header):
        raise _bad_file(
            "INVALID_HEADER",
            f"Required columns: {', '.join(REQUIRED)}. "
            f"Optional: {', '.join(OPTIONAL)}. No others, no repeats.",
        )
    if len(records) - 1 > MAX_ROWS:
        raise _bad_file("TOO_MANY_ROWS", f"The file has more than {MAX_ROWS} rows.")
    return [header, *records[1:]]


def _key(brand: str, strength: str) -> tuple[str, str]:
    return brand.strip().casefold(), strength.strip().casefold()


def import_drugs(
    db: Session, actor: User, content: bytes, *, dry_run: bool
) -> ImportResult:
    header, *records = _parse(content)
    seen = {
        _key(brand, strength)
        for brand, strength in db.execute(select(Drug.brand, Drug.strength)).all()
    }
    drugs: list[Drug] = []
    errors: list[RowError] = []
    skipped = 0
    # Row numbers match a spreadsheet: the header is row 1.
    for number, cells in enumerate(records, start=2):
        if not any(cell.strip() for cell in cells):
            continue
        if len(cells) != len(header):
            errors.append(RowError(row=number, message="Wrong number of columns."))
            continue
        try:
            row = DrugRow.model_validate(dict(zip(header, cells, strict=True)))
        except ValidationError as error:
            message = "; ".join(
                f"{err['loc'][0]}: {err['msg']}" for err in error.errors()
            )
            errors.append(RowError(row=number, message=message))
            continue
        key = _key(row.brand, row.strength)
        if key in seen:
            skipped += 1
            continue
        seen.add(key)
        values = row.model_dump()
        values["active_ingredient"] = normalize(row.active_ingredient)
        drugs.append(
            Drug(
                **values,
                verification_status=Verification.UNVERIFIED.value,
                is_synthetic=True,
            )
        )

    audit.log(
        db,
        actor_id=actor.id,
        action="drug.import.dry_run" if dry_run else "drug.import",
        resource_type="drug",
        detail=f"created={len(drugs)} skipped={skipped} errors={len(errors)}",
    )
    if not dry_run:
        db.add_all(drugs)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise AppError(
            409, "CONFLICT", "The drug list changed during the import. Try again."
        ) from None
    return ImportResult(created=len(drugs), skipped=skipped, errors=errors)
