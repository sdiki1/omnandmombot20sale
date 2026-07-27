import asyncio
import hashlib
import hmac
import logging
import re
import secrets
import sqlite3
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated
from uuid import uuid4

from aiogram import Bot
from fastapi import (
    Depends,
    FastAPI,
    File,
    Form,
    HTTPException,
    Request,
    UploadFile,
    status,
)
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app.config import Settings
from app.database import Database
from app.admin_web.worker import BroadcastWorker

settings = Settings()  # type: ignore[call-arg]
if (
    not settings.admin_username
    or not settings.admin_password
    or settings.admin_password == "replace_with_a_long_random_password"
):
    raise RuntimeError("ADMIN_USERNAME and ADMIN_PASSWORD must be configured")

logging.basicConfig(level=settings.log_level.upper())
db = Database(settings.database_path)
bot = Bot(settings.bot_token)
worker = BroadcastWorker(db, bot)
security = HTTPBasic()
base_dir = Path(__file__).parent
templates = Jinja2Templates(directory=base_dir / "templates")
media_dir = settings.admin_media_path
MAX_UPLOAD_SIZE = 50 * 1024 * 1024
ALLOWED_MEDIA = {
    "image/jpeg": ("photo", ".jpg"),
    "image/png": ("photo", ".png"),
    "image/webp": ("photo", ".webp"),
    "video/mp4": ("video", ".mp4"),
    "video/quicktime": ("video", ".mov"),
    "application/pdf": ("document", ".pdf"),
}
AUDIENCE_SEGMENTS = {
    "all": "Все пользователи",
    "no_phone": "Не отправили номер телефона",
    "no_child": "Отправили телефон, но не данные ребёнка",
    "no_promo": "Указали ребёнка, но не получили промокод",
    "registered": "Получили промокод",
}
REFERRAL_SLUG_RE = re.compile(r"^[a-z0-9_-]{1,48}$")
bot_username = settings.bot_username.removeprefix("@") if settings.bot_username else None


def require_admin(
    credentials: Annotated[HTTPBasicCredentials, Depends(security)],
) -> str:
    username_ok = secrets.compare_digest(
        credentials.username.encode(), settings.admin_username.encode()
    )
    password_ok = secrets.compare_digest(
        credentials.password.encode(), settings.admin_password.encode()
    )
    if not (username_ok and password_ok):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials",
            headers={"WWW-Authenticate": "Basic"},
        )
    return credentials.username


def csrf_token() -> str:
    return hmac.new(
        settings.admin_password.encode(),
        b"omnandmom-admin-broadcast",
        hashlib.sha256,
    ).hexdigest()


def verify_csrf(token: str) -> None:
    if not secrets.compare_digest(token, csrf_token()):
        raise HTTPException(status_code=403, detail="Invalid CSRF token")


@asynccontextmanager
async def lifespan(_: FastAPI):
    global bot_username
    media_dir.mkdir(parents=True, exist_ok=True)
    await db.initialize()
    await db.recover_running_broadcasts()
    if not bot_username:
        try:
            bot_username = (await bot.get_me()).username
        except Exception:
            logging.getLogger(__name__).warning(
                "Could not detect bot username; set BOT_USERNAME manually",
                exc_info=True,
            )
    task = asyncio.create_task(worker.run())
    try:
        yield
    finally:
        worker.stop()
        task.cancel()
        await bot.session.close()


app = FastAPI(title="OM&MOM Admin", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=base_dir / "static"), name="static")


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/", response_class=HTMLResponse)
async def dashboard(
    request: Request, _: Annotated[str, Depends(require_admin)]
) -> HTMLResponse:
    return templates.TemplateResponse(
        request,
        "dashboard.html",
        {
            "stats": await db.dashboard_stats(),
            "referrals": await db.referral_stats(),
            "broadcasts": await db.broadcasts(),
            "segment_labels": AUDIENCE_SEGMENTS,
        },
    )


@app.get("/users", response_class=HTMLResponse)
async def users(
    request: Request,
    _: Annotated[str, Depends(require_admin)],
    page: int = 1,
) -> HTMLResponse:
    page = max(page, 1)
    per_page = 100
    total = await db.admin_user_count()
    return templates.TemplateResponse(
        request,
        "users.html",
        {
            "users": await db.admin_users(per_page, (page - 1) * per_page),
            "page": page,
            "pages": max(1, (total + per_page - 1) // per_page),
            "total": total,
        },
    )


@app.get("/broadcasts/new", response_class=HTMLResponse)
async def new_broadcast(
    request: Request, _: Annotated[str, Depends(require_admin)]
) -> HTMLResponse:
    return templates.TemplateResponse(
        request,
        "broadcast.html",
        {
            "csrf": csrf_token(),
            "segments": AUDIENCE_SEGMENTS,
            "referral_links": await db.referral_links(),
        },
    )


@app.get("/referrals", response_class=HTMLResponse)
async def referrals(
    request: Request, _: Annotated[str, Depends(require_admin)]
) -> HTMLResponse:
    return templates.TemplateResponse(
        request,
        "referrals.html",
        {
            "csrf": csrf_token(),
            "links": await db.referral_links(),
            "bot_username": bot_username,
        },
    )


@app.post("/referrals")
async def create_referral(
    _: Annotated[str, Depends(require_admin)],
    csrf: Annotated[str, Form()],
    name: Annotated[str, Form()],
    slug: Annotated[str, Form()] = "",
) -> RedirectResponse:
    verify_csrf(csrf)
    name = name.strip()
    slug = slug.strip().lower() or f"ref_{secrets.token_hex(4)}"
    if not 1 <= len(name) <= 100:
        raise HTTPException(400, "Название должно содержать от 1 до 100 символов")
    if not REFERRAL_SLUG_RE.fullmatch(slug):
        raise HTTPException(
            400,
            "Код может содержать только a-z, 0-9, дефис и подчёркивание",
        )
    try:
        await db.create_referral_link(slug, name)
    except sqlite3.IntegrityError as exc:
        raise HTTPException(400, "Реферальный код уже существует") from exc
    return RedirectResponse("/referrals", status_code=303)


@app.post("/referrals/{slug}/toggle")
async def toggle_referral(
    slug: str,
    _: Annotated[str, Depends(require_admin)],
    csrf: Annotated[str, Form()],
    active: Annotated[int, Form()],
) -> RedirectResponse:
    verify_csrf(csrf)
    if not await db.set_referral_link_active(slug, bool(active)):
        raise HTTPException(404, "Referral link not found")
    return RedirectResponse("/referrals", status_code=303)


@app.get("/users/{platform}/{user_id}", response_class=HTMLResponse)
async def user_details(
    platform: str,
    user_id: int,
    request: Request,
    _: Annotated[str, Depends(require_admin)],
) -> HTMLResponse:
    if platform not in {"telegram", "vk"}:
        raise HTTPException(404, "Platform not found")
    user = await db.admin_user(user_id, platform)
    if user is None:
        raise HTTPException(404, "User not found")
    return templates.TemplateResponse(
        request,
        "user_details.html",
        {
            "user": user,
            "events": await db.user_events(user_id, platform=platform),
        },
    )


@app.post("/broadcasts")
async def create_broadcast(
    _: Annotated[str, Depends(require_admin)],
    csrf: Annotated[str, Form()],
    text: Annotated[str, Form()] = "",
    audience_source: Annotated[str, Form()] = "",
    audience_segment: Annotated[str, Form()] = "all",
    button_text: Annotated[str, Form()] = "",
    button_url: Annotated[str, Form()] = "",
    media: UploadFile | None = File(default=None),
) -> RedirectResponse:
    verify_csrf(csrf)
    text = text.strip()
    button_text = button_text.strip()
    button_url = button_url.strip()
    if not text and (media is None or not media.filename):
        raise HTTPException(400, "Text or media is required")
    if bool(button_text) != bool(button_url):
        raise HTTPException(400, "Button text and URL must be filled together")
    if button_url and not button_url.startswith(("https://", "http://")):
        raise HTTPException(400, "Button URL must start with http:// or https://")

    media_type: str | None = None
    media_path: str | None = None
    if media and media.filename:
        media_config = ALLOWED_MEDIA.get(media.content_type or "")
        if not media_config:
            raise HTTPException(400, "Unsupported media type")
        content = await media.read(MAX_UPLOAD_SIZE + 1)
        if len(content) > MAX_UPLOAD_SIZE:
            raise HTTPException(400, "File is larger than 50 MB")
        media_type, extension = media_config
        destination = media_dir / f"{uuid4().hex}{extension}"
        destination.write_bytes(content)
        media_path = str(destination)

    known_sources = {link.slug for link in await db.referral_links()}
    source = (
        audience_source
        if audience_source in known_sources or audience_source == "undefined"
        else None
    )
    segment = (
        audience_segment if audience_segment in AUDIENCE_SEGMENTS else "all"
    )
    await db.create_broadcast(
        text,
        media_type,
        media_path,
        button_text or None,
        button_url or None,
        source,
        segment,
    )
    return RedirectResponse("/", status_code=303)
