"""Create one fake user per role, a demo patient profile and one consent,
and a demo doctor profile with a few open slots (all is_synthetic = true).

Run from the repo root:
    SEED_PASSWORD='choose-a-long-password' PYTHONPATH=backend \
        uv run python -m app.scripts.seed

The password comes from the environment, never from code. Safe to run twice.
"""

import os
import sys
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import database
from app.core.timeutil import utcnow
from app.db import models  # noqa: F401
from app.modules.auth.roles import Role
from app.modules.auth.service import get_user_by_email, register_user
from app.modules.care.models import AvailabilitySlot, DoctorProfile
from app.modules.education.models import (
    Course,
    Lecture,
    Question,
    QuestionTag,
    Tag,
)
from app.modules.lab.models import LabTest, ReferenceRange
from app.modules.pharmacy.models import Drug, InteractionRule
from app.modules.pharmacy.service import pair_key
from app.modules.records.models import Consent, PatientProfile, Scope

DEMO_DOMAIN = "demo.example"


def seed_users(db: Session, password: str) -> int:
    """Create missing demo users. Returns how many were created."""
    created = 0
    for role in Role:
        email = f"{role.value.replace('_', '-')}@{DEMO_DOMAIN}"
        if get_user_by_email(db, email) is not None:
            continue
        register_user(
            db,
            email=email,
            password=password,
            full_name=f"Demo {role.value.replace('_', ' ').title()}",
            role=role.value,
            is_synthetic=True,
        )
        created += 1
    return created


def seed_records(db: Session) -> int:
    """Give the demo patient a fake profile and share it with the demo doctor."""
    patient = get_user_by_email(db, f"patient@{DEMO_DOMAIN}")
    doctor = get_user_by_email(db, f"doctor@{DEMO_DOMAIN}")
    if patient is None or doctor is None:
        return 0
    created = 0
    profile = db.scalar(
        select(PatientProfile).where(PatientProfile.user_id == patient.id)
    )
    if profile is None:
        profile = PatientProfile(
            user_id=patient.id,
            allergies="Synthetic demo allergy: none known",
            surgeries="Synthetic demo: none",
            medical_history="Synthetic demo record. Not a real patient.",
            medication_history="Synthetic demo: none",
            is_synthetic=True,
        )
        db.add(profile)
        db.flush()
        created += 1
    has_consent = db.scalar(
        select(Consent).where(
            Consent.patient_id == profile.id, Consent.grantee_user_id == doctor.id
        )
    )
    if has_consent is None:
        db.add(
            Consent(
                patient_id=profile.id,
                grantee_user_id=doctor.id,
                scope=Scope.READ.value,
                expires_at=utcnow() + timedelta(days=30),
                is_synthetic=True,
            )
        )
        created += 1
    db.commit()
    return created


def seed_care(db: Session) -> int:
    """Give the demo doctor a fake profile and three open slots."""
    doctor = get_user_by_email(db, f"doctor@{DEMO_DOMAIN}")
    if doctor is None:
        return 0
    created = 0
    profile = db.scalar(select(DoctorProfile).where(DoctorProfile.user_id == doctor.id))
    if profile is None:
        profile = DoctorProfile(
            user_id=doctor.id,
            specialty="General practice (synthetic)",
            is_synthetic=True,
        )
        db.add(profile)
        db.flush()
        created += 1
    has_slots = db.scalar(
        select(AvailabilitySlot).where(AvailabilitySlot.doctor_id == profile.id)
    )
    if has_slots is None:
        first = utcnow().replace(hour=9, minute=0, second=0, microsecond=0) + timedelta(
            days=2
        )
        for index in range(3):
            start = first + timedelta(minutes=30 * index)
            db.add(
                AvailabilitySlot(
                    doctor_id=profile.id,
                    starts_at=start,
                    ends_at=start + timedelta(minutes=30),
                    is_synthetic=True,
                )
            )
            created += 1
    db.commit()
    return created


SYNTHETIC_SOURCE = "Synthetic demo data (not medical advice)"
DEMO_TEXT = "Synthetic demo text. Not real medical information."

# (brand, active ingredient, strength, form). All names are invented.
DEMO_DRUGS = [
    ("Alphamed 100", "alpharin", "100 mg", "tablet"),
    ("Alphamed 200", "alpharin", "200 mg", "tablet"),
    ("Alphafast 100", "alpharin", "100 mg", "tablet"),
    ("Betazol 50", "betazol", "50 mg", "tablet"),
    ("Betazol 100", "betazol", "100 mg", "tablet"),
    ("Zolbeta 50", "betazol", "50 mg", "tablet"),
    ("Gammavir 250", "gammavir", "250 mg", "tablet"),
    ("Gammavir Syrup", "gammavir", "250 mg/5 ml", "syrup"),
    ("Deltacin 500", "deltacin", "500 mg", "capsule"),
    ("Delta-C 500", "deltacin", "500 mg", "capsule"),
    ("Epsilomide 10", "epsilomide", "10 mg", "tablet"),
    ("Epsilo 10", "epsilomide", "10 mg", "tablet"),
    ("Zetapril 5", "zetapril", "5 mg", "tablet"),
    ("Zetapril 10", "zetapril", "10 mg", "tablet"),
    ("Thetamed 20", "thetamed", "20 mg", "tablet"),
    ("Iotanex 75", "iotanex", "75 mg", "capsule"),
    ("Kappadone 5", "kappadone", "5 mg", "tablet"),
    ("Kappadone 10", "kappadone", "10 mg", "tablet"),
    ("Lambdarin 400", "lambdarin", "400 mg", "tablet"),
    ("Mutavir 150", "mutavir", "150 mg", "tablet"),
    ("Nuzole 25", "nuzole", "25 mg", "tablet"),
    ("Nuzo-Fast 25", "nuzole", "25 mg", "tablet"),
    ("Xipril 40", "xipril", "40 mg", "tablet"),
    ("Omicrin 1 g", "omicrin", "1 g", "sachet"),
]

# (ingredient, ingredient, severity). alpharin + gammavir has no rule on purpose.
DEMO_RULES = [
    ("alpharin", "betazol", "severe"),
    ("alpharin", "deltacin", "moderate"),
    ("betazol", "epsilomide", "moderate"),
    ("gammavir", "zetapril", "minor"),
    ("deltacin", "thetamed", "severe"),
    ("epsilomide", "kappadone", "minor"),
    ("lambdarin", "zetapril", "moderate"),
    ("iotanex", "mutavir", "severe"),
    ("nuzole", "xipril", "minor"),
    ("kappadone", "omicrin", "minor"),
]


def seed_pharmacy(db: Session) -> int:
    """Invented drugs and interaction rules, all unverified and synthetic."""
    created = 0
    for brand, ingredient, strength, form in DEMO_DRUGS:
        exists = db.scalar(
            select(Drug).where(Drug.brand == brand, Drug.strength == strength)
        )
        if exists is None:
            db.add(
                Drug(
                    brand=brand,
                    active_ingredient=ingredient,
                    strength=strength,
                    form=form,
                    manufacturer="Synthetic Pharma (invented)",
                    indications=DEMO_TEXT,
                    contraindications=DEMO_TEXT,
                    dose_guidance="Synthetic demo dose text. Never use as a real dose.",
                    source=SYNTHETIC_SOURCE,
                    verification_status="unverified",
                    is_synthetic=True,
                )
            )
            created += 1
    for first, second, severity in DEMO_RULES:
        a, b = pair_key(first, second)
        known_rule = db.scalar(
            select(InteractionRule).where(
                InteractionRule.ingredient_a == a, InteractionRule.ingredient_b == b
            )
        )
        if known_rule is None:
            db.add(
                InteractionRule(
                    ingredient_a=a,
                    ingredient_b=b,
                    severity=severity,
                    description=(
                        f"Synthetic demo rule ({severity}). Invented for the demo; "
                        "not real medical information."
                    ),
                    source=SYNTHETIC_SOURCE,
                    verification_status="unverified",
                    is_synthetic=True,
                )
            )
            created += 1
    db.commit()
    return created


# code, name, unit, then (sex, age_min, age_max, low, high, critical_low, critical_high)
DEMO_LAB: list[
    tuple[str, str, str, list[tuple[str, int, int, float, float, float, float]]]
] = [
    ("GLU", "Fasting glucose", "mg/dL", [("any", 18, 120, 70, 99, 40, 400)]),
    (
        "HGB",
        "Hemoglobin",
        "g/dL",
        [
            ("male", 18, 120, 13.5, 17.5, 7, 20),
            ("female", 18, 120, 12.0, 15.5, 7, 20),
            ("any", 0, 17, 11.0, 15.5, 7, 20),
        ],
    ),
    ("WBC", "White blood cells", "10^3/uL", [("any", 0, 120, 4.0, 11.0, 2.0, 30.0)]),
    (
        "CREA",
        "Creatinine",
        "mg/dL",
        [
            ("male", 18, 120, 0.7, 1.3, 0.2, 7.0),
            ("female", 18, 120, 0.6, 1.1, 0.2, 7.0),
        ],
    ),
    ("K", "Potassium", "mmol/L", [("any", 0, 120, 3.5, 5.0, 2.5, 6.5)]),
]
LAB_SOURCE = (
    "Synthetic teaching values, not a clinical reference (invented for the demo)"
)


def seed_lab(db: Session) -> int:
    """Invented lab tests and ranges, all unverified and synthetic."""
    created = 0
    for code, name, unit, bands in DEMO_LAB:
        test = db.scalar(select(LabTest).where(LabTest.code == code))
        if test is None:
            test = LabTest(
                code=code,
                name=name,
                unit=unit,
                source=LAB_SOURCE,
                verification_status="unverified",
                is_synthetic=True,
            )
            db.add(test)
            db.flush()
            created += 1
        for sex, age_min, age_max, low, high, crit_low, crit_high in bands:
            known = db.scalar(
                select(ReferenceRange).where(
                    ReferenceRange.test_id == test.id,
                    ReferenceRange.sex == sex,
                    ReferenceRange.age_min_years == age_min,
                    ReferenceRange.age_max_years == age_max,
                )
            )
            if known is None:
                db.add(
                    ReferenceRange(
                        test_id=test.id,
                        sex=sex,
                        age_min_years=age_min,
                        age_max_years=age_max,
                        low=low,
                        high=high,
                        critical_low=crit_low,
                        critical_high=crit_high,
                        source=LAB_SOURCE,
                        verification_status="unverified",
                        is_synthetic=True,
                    )
                )
                created += 1
    db.commit()
    return created


# Every course, lecture and question is about invented things, on purpose.
DEMO_COURSES = [
    ("Invented Anatomy 101", ["Zorvian", "Quellic", "Brimic"]),
    ("Invented Pharmacology 101", ["Alpharin", "Betazol", "Gammavir"]),
]
DEMO_COLOURS = ["blue", "green", "red", "yellow"]
# 15 per course: 10 published, 3 reviewed, 2 draft.
DEMO_STATUSES = ["published"] * 10 + ["reviewed"] * 3 + ["draft"] * 2


def seed_education(db: Session) -> int:
    """2 courses, 6 lectures, 30 questions. All synthetic and fictional."""
    created = 0
    tag = db.scalar(select(Tag).where(Tag.name == "synthetic"))
    if tag is None:
        tag = Tag(name="synthetic", is_synthetic=True)
        db.add(tag)
        db.flush()
    for title, topics in DEMO_COURSES:
        if db.scalar(select(Course).where(Course.title == title)) is not None:
            continue
        course = Course(title=title, description=DEMO_TEXT, is_synthetic=True)
        db.add(course)
        db.flush()
        created += 1
        for position, topic in enumerate(topics, start=1):
            db.add(
                Lecture(
                    course_id=course.id,
                    position=position,
                    title=f"The {topic} system (fictional)",
                    content=DEMO_TEXT,
                    source=SYNTHETIC_SOURCE,
                    is_synthetic=True,
                )
            )
            created += 1
        for number, status in enumerate(DEMO_STATUSES):
            correct = number % len(DEMO_COLOURS)
            topic = topics[number % len(topics)]
            question = Question(
                course_id=course.id,
                text=(
                    f"Demo question {number + 1}: in the fictional {topic} model, "
                    f"which colour is card {number + 1}? "
                    f"(The card says {DEMO_COLOURS[correct]}.)"
                ),
                options=list(DEMO_COLOURS),
                correct_index=correct,
                explanation=f"The card says {DEMO_COLOURS[correct]}. Invented.",
                source=SYNTHETIC_SOURCE,
                difficulty=number % 3 + 1,
                review_status=status,
                is_synthetic=True,
            )
            db.add(question)
            db.flush()
            db.add(QuestionTag(question_id=question.id, tag_id=tag.id))
            created += 1
    db.commit()
    return created


def main() -> None:
    password = os.getenv("SEED_PASSWORD", "")
    if len(password) < 8:
        sys.exit("Set SEED_PASSWORD (at least 8 characters) before seeding.")
    if database.engine is None:
        sys.exit("DATABASE_URL is not set.")
    with Session(database.engine) as db:
        created = seed_users(db, password)
        records = seed_records(db)
        care = seed_care(db)
        pharmacy = seed_pharmacy(db)
        lab = seed_lab(db)
        education = seed_education(db)
    print(
        f"Seeded {created} synthetic user(s), {records} record item(s), "
        f"{care} care item(s), {pharmacy} pharmacy item(s), {lab} lab item(s) "
        f"and {education} education item(s)."
    )


if __name__ == "__main__":
    main()
