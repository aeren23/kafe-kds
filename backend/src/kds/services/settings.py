"""Settings service for model parameters."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from kds.api.errors import AppError
from kds.data.dataset import ParametersSpec, load_seed_dataset
from kds.db.models import Setting

NUMERIC_SETTING_KEYS = {
    "service_level",
    "z",
    "holding_rate",
    "critical_margin",
    "abc_a",
    "abc_b",
    "days_per_year",
    "vat_rate",
    "cv",
    "review_period_days",
    "ma_min_days",
    "ma_max_days",
}
TEXT_SETTING_KEYS = {"order_policy"}
ALLOWED_ORDER_POLICIES = {"shelf_life_capped", "eoq"}


def default_parameters() -> ParametersSpec:
    """Load default parameters from seed JSON."""
    return load_seed_dataset().parameters


def get_param_bundle(session: Session) -> ParametersSpec:
    """Return effective model parameters (DB settings merged with defaults)."""
    defaults = default_parameters()
    rows = {row.key: row for row in session.scalars(select(Setting)).all()}

    def num(key: str, fallback: float) -> float:
        row = rows.get(key)
        return float(row.value) if row is not None and row.value is not None else fallback

    def txt(key: str, fallback: str) -> str:
        row = rows.get(key)
        return row.value_text if row is not None and row.value_text is not None else fallback

    return ParametersSpec(
        service_level=num("service_level", defaults.service_level),
        z=num("z", defaults.z),
        holding_rate=num("holding_rate", defaults.holding_rate),
        critical_margin=num("critical_margin", defaults.critical_margin),
        abc_a=num("abc_a", defaults.abc_a),
        abc_b=num("abc_b", defaults.abc_b),
        days_per_year=int(num("days_per_year", float(defaults.days_per_year))),
        vat_rate=num("vat_rate", defaults.vat_rate),
        cv=num("cv", defaults.cv),
        review_period_days=int(num("review_period_days", float(defaults.review_period_days))),
        ma_min_days=int(num("ma_min_days", float(defaults.ma_min_days))),
        ma_max_days=int(num("ma_max_days", float(defaults.ma_max_days))),
        order_policy=txt("order_policy", defaults.order_policy),
    )


def _validate_param_bundle(bundle: ParametersSpec) -> None:
    if not (0.0 < bundle.service_level < 1.0):
        raise AppError(422, "VALIDATION", "service_level (0, 1) aralığında olmalıdır.")
    if bundle.z <= 0.0:
        raise AppError(422, "VALIDATION", "z > 0 olmalıdır.")
    if bundle.holding_rate < 0.0:
        raise AppError(422, "VALIDATION", "holding_rate >= 0 olmalıdır.")
    if not (0.0 <= bundle.critical_margin < 1.0):
        raise AppError(422, "VALIDATION", "critical_margin [0, 1) aralığında olmalıdır.")
    if not (0.0 < bundle.abc_a < bundle.abc_b <= 1.0):
        raise AppError(422, "VALIDATION", "0 < abc_a < abc_b <= 1 koşulu sağlanmalıdır.")
    if bundle.days_per_year < 1:
        raise AppError(422, "VALIDATION", "days_per_year >= 1 olmalıdır.")
    if not (0.0 <= bundle.vat_rate < 1.0):
        raise AppError(422, "VALIDATION", "vat_rate [0, 1) aralığında olmalıdır.")
    if bundle.cv < 0.0:
        raise AppError(422, "VALIDATION", "cv >= 0 olmalıdır.")
    if bundle.review_period_days < 1:
        raise AppError(422, "VALIDATION", "review_period_days >= 1 olmalıdır.")
    if bundle.ma_min_days < 1 or bundle.ma_max_days < 1:
        raise AppError(422, "VALIDATION", "ma_min_days ve ma_max_days >= 1 olmalıdır.")
    if bundle.ma_min_days > bundle.ma_max_days:
        raise AppError(422, "VALIDATION", "ma_min_days <= ma_max_days olmalıdır.")
    if bundle.order_policy not in ALLOWED_ORDER_POLICIES:
        raise AppError(
            422,
            "VALIDATION",
            f"order_policy yalnızca {sorted(ALLOWED_ORDER_POLICIES)} olabilir.",
        )


def update_settings(session: Session, updates: dict[str, float | int | str]) -> ParametersSpec:
    """Persist setting updates and return the refreshed parameter bundle."""
    current = get_param_bundle(session)
    merged: dict[str, float | int | str] = {
        "service_level": current.service_level,
        "z": current.z,
        "holding_rate": current.holding_rate,
        "critical_margin": current.critical_margin,
        "abc_a": current.abc_a,
        "abc_b": current.abc_b,
        "days_per_year": current.days_per_year,
        "vat_rate": current.vat_rate,
        "cv": current.cv,
        "review_period_days": current.review_period_days,
        "ma_min_days": current.ma_min_days,
        "ma_max_days": current.ma_max_days,
        "order_policy": current.order_policy,
    }

    for key, val in updates.items():
        if key not in NUMERIC_SETTING_KEYS and key not in TEXT_SETTING_KEYS:
            raise AppError(422, "VALIDATION", f"Bilinmeyen ayar anahtarı: {key}")

        if key in TEXT_SETTING_KEYS:
            if not isinstance(val, str) or val not in ALLOWED_ORDER_POLICIES:
                raise AppError(
                    422,
                    "VALIDATION",
                    f"order_policy yalnızca {sorted(ALLOWED_ORDER_POLICIES)} olabilir.",
                )
            merged[key] = val
        else:
            if isinstance(val, bool) or not isinstance(val, (int, float)):
                raise AppError(422, "VALIDATION", f"{key} sayısal olmalıdır.")
            merged[key] = float(val)

    candidate = ParametersSpec(
        service_level=float(merged["service_level"]),
        z=float(merged["z"]),
        holding_rate=float(merged["holding_rate"]),
        critical_margin=float(merged["critical_margin"]),
        abc_a=float(merged["abc_a"]),
        abc_b=float(merged["abc_b"]),
        days_per_year=int(merged["days_per_year"]),
        vat_rate=float(merged["vat_rate"]),
        cv=float(merged["cv"]),
        review_period_days=int(merged["review_period_days"]),
        ma_min_days=int(merged["ma_min_days"]),
        ma_max_days=int(merged["ma_max_days"]),
        order_policy=str(merged["order_policy"]),
    )
    _validate_param_bundle(candidate)

    for key, val in updates.items():
        row = session.get(Setting, key)
        if row is None:
            row = Setting(key=key)
            session.add(row)
        if key in TEXT_SETTING_KEYS:
            row.value_text = str(val)
            row.value = None
        else:
            row.value = float(val)
            row.value_text = None

    session.commit()
    return get_param_bundle(session)
