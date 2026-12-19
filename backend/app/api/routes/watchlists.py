from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.api.service import indicator_card
from app.db import get_db
from app.models import Indicator, Watchlist, WatchlistItem

router = APIRouter(prefix="/watchlists", tags=["watchlists"])

ASSET_TYPES = {"stock", "etf", "index", "commodity", "rate", "fx", "indicator"}


class WatchlistIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    description: str | None = None


class ItemIn(BaseModel):
    asset_type: str
    symbol: str = Field(min_length=1, max_length=50)
    label: str | None = None
    notes: str | None = None
    indicator_key: str | None = None


def _wl(db: Session, w: Watchlist, with_data: bool) -> dict:
    items = []
    for it in w.items:
        d = {"id": it.id, "asset_type": it.asset_type, "symbol": it.symbol, "label": it.label, "notes": it.notes,
             "indicator_key": it.indicator.key if it.indicator else None}
        if with_data:
            if it.indicator:
                d["data"] = indicator_card(db, it.indicator, spark_years=1)
            else:
                d["data"] = None
                d["data_note"] = ("Price history for individual stocks and ETFs needs a market-data source, which is not "
                                  "integrated yet (see DATA_SOURCES.md). The item is saved and will populate once it is.")
        items.append(d)
    return {"id": w.id, "name": w.name, "description": w.description, "items": items}


def _load(db: Session, wid: int) -> Watchlist:
    w = db.scalar(select(Watchlist).options(selectinload(Watchlist.items).selectinload(WatchlistItem.indicator)).where(Watchlist.id == wid))
    if not w:
        raise HTTPException(404, "Watchlist not found")
    return w


@router.get("")
def list_watchlists(db: Session = Depends(get_db)):
    ws = db.scalars(select(Watchlist).options(selectinload(Watchlist.items).selectinload(WatchlistItem.indicator)).order_by(Watchlist.id)).all()
    return [_wl(db, w, with_data=False) for w in ws]


@router.post("", status_code=201)
def create(body: WatchlistIn, db: Session = Depends(get_db)):
    w = Watchlist(name=body.name, description=body.description)
    db.add(w)
    db.commit()
    return _wl(db, _load(db, w.id), False)


@router.get("/{wid}")
def get(wid: int, db: Session = Depends(get_db)):
    return _wl(db, _load(db, wid), True)


@router.delete("/{wid}", status_code=204)
def delete(wid: int, db: Session = Depends(get_db)):
    db.delete(_load(db, wid))
    db.commit()


@router.post("/{wid}/items", status_code=201)
def add_item(wid: int, body: ItemIn, db: Session = Depends(get_db)):
    w = _load(db, wid)
    if body.asset_type not in ASSET_TYPES:
        raise HTTPException(400, f"asset_type must be one of {sorted(ASSET_TYPES)}")
    ind = None
    if body.indicator_key:
        ind = db.scalar(select(Indicator).where(Indicator.key == body.indicator_key))
        if not ind:
            raise HTTPException(400, f"Unknown indicator '{body.indicator_key}'")
    item = WatchlistItem(watchlist_id=w.id, asset_type=body.asset_type, symbol=body.symbol.upper(), label=body.label,
                         notes=body.notes, indicator_id=ind.id if ind else None, position=len(w.items))
    db.add(item)
    db.commit()
    return _wl(db, _load(db, wid), True)


@router.delete("/{wid}/items/{item_id}", status_code=204)
def remove_item(wid: int, item_id: int, db: Session = Depends(get_db)):
    it = db.get(WatchlistItem, item_id)
    if not it or it.watchlist_id != wid:
        raise HTTPException(404, "Item not found")
    db.delete(it)
    db.commit()
