"""
Page router for the Jinja2 frontend — serves both dashboard and
notifications page.
"""

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

router = APIRouter(tags=["pages"])
templates = Jinja2Templates(directory="app/templates")


@router.get("/", response_class=HTMLResponse)
async def dashboard(request: Request) -> HTMLResponse:
    """Render the main dashboard page."""
    return templates.TemplateResponse(
        "index.html",
        {"request": request, "title": "Real-Time Order Management"},
    )


@router.get("/notifications", response_class=HTMLResponse)
async def notifications_page(request: Request) -> HTMLResponse:
    """Render the activity log / notifications page."""
    return templates.TemplateResponse(
        "notifications.html",
        {"request": request, "title": "Activity Log | OrderSync"},
    )
