"""Settings router."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from kds.api.deps import get_db
from kds.api.rounding import r_rate
from kds.api.schemas.settings import SettingsOut, SettingsUpdate
from kds.data.dataset import ParametersSpec
from kds.services.settings import get_param_bundle, update_settings

router = APIRouter(prefix="/settings", tags=["settings"])


def _to_out(p: ParametersSpec) -> SettingsOut:
    return SettingsOut(
        service_level=r_rate(p.service_level),
        z=r_rate(p.z),
        holding_rate=r_rate(p.holding_rate),
        critical_margin=r_rate(p.critical_margin),
        abc_a=r_rate(p.abc_a),
        abc_b=r_rate(p.abc_b),
        days_per_year=p.days_per_year,
        vat_rate=r_rate(p.vat_rate),
        cv=r_rate(p.cv),
        review_period_days=p.review_period_days,
        ma_min_days=p.ma_min_days,
        ma_max_days=p.ma_max_days,
        order_policy=p.order_policy,  # type: ignore[arg-type]
    )


@router.get("", response_model=SettingsOut)
def get_settings_endpoint(db: Session = Depends(get_db)) -> SettingsOut:
    """Return current model parameters."""
    return _to_out(get_param_bundle(db))


@router.put("", response_model=SettingsOut)
def update_settings_endpoint(
    payload: SettingsUpdate, db: Session = Depends(get_db)
) -> SettingsOut:
    """Update model parameters."""
    updates = payload.model_dump(exclude_none=True)
    return _to_out(update_settings(db, updates))
