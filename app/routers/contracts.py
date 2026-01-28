from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from ..database import get_db
from ..schemas import ContractSwitchRequest, ContractSwitchResponse, LotBase
from ..services import switch_service
from ..models import Lot

router = APIRouter(
    prefix="/contracts",
    tags=["contracts"]
)

@router.post("/switch", response_model=ContractSwitchResponse)
def switch_contract(request: ContractSwitchRequest, db: Session = Depends(get_db)):
    return switch_service.switch_contract_logic(db, request)

@router.get("/available-lots", response_model=list[LotBase])
def get_available_lots(db: Session = Depends(get_db)):
    return db.query(Lot).filter(Lot.status == "available").all()
