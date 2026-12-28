"""Import every model module here so Alembic can see all tables."""

from app.modules.assistant import models as assistant_models
from app.modules.audit import models as audit_models
from app.modules.auth import models as auth_models
from app.modules.billing import models as billing_models
from app.modules.cards import models as cards_models
from app.modules.care import models as care_models
from app.modules.education import models as education_models
from app.modules.lab import models as lab_models
from app.modules.pharmacy import models as pharmacy_models
from app.modules.readings import models as readings_models
from app.modules.records import models as records_models

__all__ = [
    "assistant_models",
    "audit_models",
    "auth_models",
    "billing_models",
    "cards_models",
    "care_models",
    "education_models",
    "lab_models",
    "pharmacy_models",
    "readings_models",
    "records_models",
]
