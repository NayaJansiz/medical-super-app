"""Which readings need attention. Fixed rules, never a model.

The limits come from published guidance, and a clinician must confirm them
before real patients use the app (Gate G3):
- blood pressure above 180 or above 120: "severe hypertension", AHA/ACC 2025
- blood sugar below 70 mg/dL: hypoglycemia, ADA Standards of Care 2026
- blood sugar above 250 mg/dL: level 2 hyperglycemia, ADA (a sensor range,
  used here for single readings)
- more than 2 kg gained within 3 days: a heart failure warning sign,
  heartfailurematters.org (European Society of Cardiology)

A reading without a flag is not "normal". Nothing here may say so.
"""

import uuid
from collections.abc import Sequence
from datetime import timedelta
from enum import StrEnum

from app.core.timeutil import as_utc
from app.modules.readings.models import Kind, Reading

SYSTOLIC_ABOVE = 180
DIASTOLIC_ABOVE = 120
SUGAR_BELOW = 70
SUGAR_ABOVE = 250
WEIGHT_GAIN_KG = 2
WEIGHT_GAIN_WITHIN = timedelta(days=3)


class Flag(StrEnum):
    PRESSURE_VERY_HIGH = "pressure_very_high"
    SUGAR_LOW = "sugar_low"
    SUGAR_VERY_HIGH = "sugar_very_high"
    WEIGHT_GAIN = "weight_gain"


def flag_of(reading: Reading, others: Sequence[Reading]) -> Flag | None:
    """`others` are the same patient's readings; weight is compared with them."""
    match reading.kind:
        case Kind.BLOOD_PRESSURE:
            lower = reading.diastolic or 0
            if reading.value > SYSTOLIC_ABOVE or lower > DIASTOLIC_ABOVE:
                return Flag.PRESSURE_VERY_HIGH
        case Kind.BLOOD_SUGAR:
            if reading.value < SUGAR_BELOW:
                return Flag.SUGAR_LOW
            if reading.value > SUGAR_ABOVE:
                return Flag.SUGAR_VERY_HIGH
        case Kind.WEIGHT:
            if any(_gained(earlier, reading) for earlier in others):
                return Flag.WEIGHT_GAIN
    return None


def _gained(earlier: Reading, reading: Reading) -> bool:
    if earlier.kind != Kind.WEIGHT:
        return False
    apart = as_utc(reading.measured_at) - as_utc(earlier.measured_at)
    # Rounded, because 72.1 - 70.1 is a little more than 2 for a computer.
    gain = round(reading.value - earlier.value, 1)
    return timedelta(0) < apart <= WEIGHT_GAIN_WITHIN and gain > WEIGHT_GAIN_KG


def flags(readings: Sequence[Reading]) -> dict[uuid.UUID, Flag | None]:
    return {reading.id: flag_of(reading, readings) for reading in readings}
