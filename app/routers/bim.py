"""3D site view (dummy BIM): the building, item markers, camera coverage and 3D routes."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException

from app.services import bim

router = APIRouter(prefix="/api/bim")


@router.get("")
def get_model():
    return {"model": bim.model(), "items": bim.items()}


@router.get("/items")
def get_items():
    return {"items": bim.items()}


@router.get("/route")
def get_route(to: str, src: str = "GATE-1"):
    r = bim.route3d(to, src)
    if not r:
        raise HTTPException(404, f"No route to {to}")
    return r


@router.get("/focus")
def get_focus(camera: str):
    f = bim.focus_for_camera(camera)
    if not f:
        raise HTTPException(404, f"Unknown camera {camera}")
    return f
