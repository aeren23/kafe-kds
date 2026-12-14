"""CSV data import and export router (G12)."""

from fastapi import APIRouter, Depends, File, UploadFile
from fastapi.responses import Response
from sqlalchemy.orm import Session

from kds.api.deps import get_db
from kds.api.schemas.dashboard import ImportSalesOut
from kds.services import exports as exp_svc
from kds.services import imports as imp_svc

router = APIRouter(prefix="/data", tags=["data"])


@router.post("/import/sales", response_model=ImportSalesOut)
async def import_sales(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
) -> ImportSalesOut:
    """Import synthetic/historical sales CSV (date, product_code, quantity) in lenient mode."""
    raw = await file.read()
    res = imp_svc.import_sales_csv(db, raw)
    return ImportSalesOut(
        rows_processed=res.rows_processed,
        sales_created=res.sales_created,
        total_units_sold=res.total_units_sold,
        unmet_records_count=res.unmet_records_count,
        unmet_by_ingredient=res.unmet_by_ingredient,
    )


@router.get("/export/{dataset}")
def export_dataset(dataset: str, db: Session = Depends(get_db)) -> Response:
    """Export requested dataset as downloadable CSV."""
    filename, content = exp_svc.export_dataset_csv(db, dataset)
    return Response(
        content=content.encode("utf-8-sig"),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
