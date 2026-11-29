from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.templating import Jinja2Templates

from api.dependencies import get_current_user_id
from core.climate import calculate_temperature_change
from db.session import async_session_maker
from repositories.greenhouse_gas import (
    create_draft_greenhouse_gas,
    delete_greenhouse_gas,
    get_draft_greenhouse_gas,
    get_likes_counts,
    get_published_greenhouse_gases,
    publish_greenhouse_gas,
)


router = APIRouter()
templates = Jinja2Templates(directory="templates")

DEFAULT_IMAGE_URL = "/static/media/default-greenhouse.jpg"
DEFAULT_VIDEO_URL = "/static/media/default-greenhouse.mp4"


def get_media_url(
    value: str | None,
    default_url: str,
) -> str:
    if value and value.strip():
        return value

    return default_url


def serialize_greenhouse_gas(
    greenhouse_gas,
    likes_count: int = 0,
) -> dict:
    return {
        "id": greenhouse_gas.id,
        "name": greenhouse_gas.name,
        "formula": greenhouse_gas.formula,
        "global_warming_potential_100y": (
            greenhouse_gas.global_warming_potential_100y
        ),
        "short_description": greenhouse_gas.short_description,
        "status": greenhouse_gas.status,
        "image_url": get_media_url(
            greenhouse_gas.image_url,
            DEFAULT_IMAGE_URL,
        ),
        "video_url": get_media_url(
            greenhouse_gas.video_url,
            DEFAULT_VIDEO_URL,
        ),
        "concentration_ppm": greenhouse_gas.concentration_ppm,
        "temperature_change_c": greenhouse_gas.temperature_change_c,
        "likes_count": likes_count,
    }


# POST: УДАЛЕНИЕ
@router.post(
    "/greenhouse-gases/{greenhouse_gas_id}/delete",
)
async def delete_greenhouse_gas_request(
    greenhouse_gas_id: int,
    current_user_id: int = Depends(get_current_user_id),
):
    async with async_session_maker() as session:
        deleted = await delete_greenhouse_gas(
            session=session,
            greenhouse_gas_id=greenhouse_gas_id,
            creator_id=current_user_id,
        )

    if not deleted:
        raise HTTPException(
            status_code=404,
            detail=(
                "Парниковый газ не найден или не принадлежит "
                "текущему пользователю"
            ),
        )

    return JSONResponse(
        content={
            "message": "Парниковый газ удалён",
            "id": greenhouse_gas_id,
        }
    )


# GET: СТРАНИЦА СОЗДАНИЯ / ПУБЛИКАЦИИ
@router.get(
    "/greenhouse-gases/request",
    response_class=HTMLResponse,
)
async def get_greenhouse_gas_request(
    request: Request,
    current_user_id: int = Depends(get_current_user_id),
):
    async with async_session_maker() as session:
        draft = await get_draft_greenhouse_gas(
            session=session,
            creator_id=current_user_id,
        )

        published = await get_published_greenhouse_gases(
            session=session,
        )

    greenhouse_gas = None

    if draft is not None:
        greenhouse_gas = serialize_greenhouse_gas(draft)

    first_greenhouse_gas_id = (
        published[0].id if published else None
    )

    return templates.TemplateResponse(
        request=request,
        name="greenhouse_gas_request.html",
        context={
            "request": request,
            "greenhouse_gas": greenhouse_gas,
            "first_greenhouse_gas_id": first_greenhouse_gas_id,
        },
    )


# POST: СОЗДАНИЕ ЧЕРНОВИКА
@router.post(
    "/greenhouse-gases/request",
    response_class=HTMLResponse,
)
async def create_greenhouse_gas_request(
    request: Request,
    current_user_id: int = Depends(get_current_user_id),
):
    form = await request.form()
    name = str(form.get("name", "")).strip()

    if not name:
        raise HTTPException(
            status_code=400,
            detail="Название парникового газа не указано",
        )

    async with async_session_maker() as session:
        existing_draft = await get_draft_greenhouse_gas(
            session=session,
            creator_id=current_user_id,
        )

        if existing_draft is not None:
            greenhouse_gas = serialize_greenhouse_gas(
                existing_draft
            )

            published = await get_published_greenhouse_gases(
                session=session,
            )

            first_greenhouse_gas_id = (
                published[0].id if published else None
            )

            return templates.TemplateResponse(
                request=request,
                name="greenhouse_gas_request.html",
                context={
                    "request": request,
                    "greenhouse_gas": greenhouse_gas,
                    "first_greenhouse_gas_id": first_greenhouse_gas_id,
                },
            )

        draft = await create_draft_greenhouse_gas(
            session=session,
            name=name,
            image_url=DEFAULT_IMAGE_URL,
            video_url=DEFAULT_VIDEO_URL,
            creator_id=current_user_id,
        )

        published = await get_published_greenhouse_gases(
            session=session,
        )

    greenhouse_gas = serialize_greenhouse_gas(draft)

    first_greenhouse_gas_id = (
        published[0].id if published else None
    )

    return templates.TemplateResponse(
        request=request,
        name="greenhouse_gas_request.html",
        context={
            "request": request,
            "greenhouse_gas": greenhouse_gas,
            "first_greenhouse_gas_id": first_greenhouse_gas_id,
        },
    )


# POST: ПУБЛИКАЦИЯ
@router.post(
    "/greenhouse-gases/publish",
    response_class=HTMLResponse,
)
async def publish_greenhouse_gas_request(
    request: Request,
    current_user_id: int = Depends(get_current_user_id),
):
    form = await request.form()

    formula = str(form.get("formula", "")).strip()

    short_description = str(
        form.get("short_description", "")
    ).strip()

    global_warming_potential_raw = form.get(
        "global_warming_potential_100y"
    )

    concentration_raw = form.get("concentration")

    if (
        global_warming_potential_raw is None
        or not str(global_warming_potential_raw).strip()
    ):
        raise HTTPException(
            status_code=400,
            detail="Необходимо указать GWP100",
        )

    try:
        global_warming_potential = float(
            global_warming_potential_raw
        )
    except (TypeError, ValueError):
        raise HTTPException(
            status_code=400,
            detail="Некорректное значение GWP100",
        )

    if (
        concentration_raw is None
        or not str(concentration_raw).strip()
    ):
        raise HTTPException(
            status_code=400,
            detail="Необходимо указать концентрацию",
        )

    try:
        concentration = float(concentration_raw)
    except (TypeError, ValueError):
        raise HTTPException(
            status_code=400,
            detail="Некорректное значение концентрации",
        )

    try:
        temperature_change = calculate_temperature_change(
            concentration_ppm=concentration,
            global_warming_potential_100y=(
                global_warming_potential
            ),
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc

    async with async_session_maker() as session:
        draft = await get_draft_greenhouse_gas(
            session=session,
            creator_id=current_user_id,
        )

        if draft is None:
            raise HTTPException(
                status_code=404,
                detail="Черновик парникового газа не найден",
            )

        published = await publish_greenhouse_gas(
            session=session,
            greenhouse_gas_id=draft.id,
            formula=formula or None,
            short_description=short_description or None,
            global_warming_potential_100y=(
                global_warming_potential
            ),
            concentration_ppm=concentration,
            temperature_change_c=temperature_change,
        )

    if published is None:
        raise HTTPException(
            status_code=404,
            detail="Черновик парникового газа не найден",
        )

    greenhouse_gas = serialize_greenhouse_gas(published)

    return templates.TemplateResponse(
        request=request,
        name="greenhouse_gas.html",
        context={
            "request": request,
            "greenhouse_gas": greenhouse_gas,
        },
    )


# GET: КАТАЛОГ
@router.get(
    "/greenhouse-gases/catalog",
    response_class=HTMLResponse,
)
async def get_greenhouse_gas_catalog(
    request: Request,
    concentration: float | None = Query(default=None),
    current_user_id: int = Depends(get_current_user_id),
):
    async with async_session_maker() as session:
        all_published = await get_published_greenhouse_gases(
            session=session,
        )

        published = await get_published_greenhouse_gases(
            session=session,
            concentration=concentration,
        )

        likes_counts = await get_likes_counts(
            session=session,
            greenhouse_gas_ids=[
                greenhouse_gas.id
                for greenhouse_gas in published
            ],
        )

    prepared = [
        serialize_greenhouse_gas(
            greenhouse_gas,
            likes_counts.get(greenhouse_gas.id, 0),
        )
        for greenhouse_gas in published
    ]

    first_greenhouse_gas_id = (
        all_published[0].id if all_published else None
    )

    return templates.TemplateResponse(
        request=request,
        name="greenhouse_gas_catalog.html",
        context={
            "request": request,
            "greenhouse_gases": prepared,
            "concentration_filter": concentration,
            "filter_applied": concentration is not None,
            "first_greenhouse_gas_id": first_greenhouse_gas_id,
        },
    )


# GET: ЛЕНТА / КОНКРЕТНЫЙ ГАЗ
@router.get(
    "/greenhouse-gases/{greenhouse_gas_id}",
    response_class=HTMLResponse,
)
async def get_greenhouse_gas(
    request: Request,
    greenhouse_gas_id: int,
    go_next: bool = Query(default=False, alias="next"),
    current_user_id: int = Depends(get_current_user_id),
):
    async with async_session_maker() as session:
        published = await get_published_greenhouse_gases(
            session=session,
        )

        likes_counts = await get_likes_counts(
            session=session,
            greenhouse_gas_ids=[
                greenhouse_gas.id
                for greenhouse_gas in published
            ],
        )

    current_index = next(
        (
            index
            for index, greenhouse_gas in enumerate(published)
            if greenhouse_gas.id == greenhouse_gas_id
        ),
        None,
    )

    if current_index is None:
        raise HTTPException(
            status_code=404,
            detail="Парниковый газ не найден",
        )

    if go_next:
        next_index = current_index + 1

        if next_index >= len(published):
            next_index = 0

        greenhouse_gas = published[next_index]
    else:
        greenhouse_gas = published[current_index]

    prepared = serialize_greenhouse_gas(
        greenhouse_gas,
        likes_counts.get(greenhouse_gas.id, 0),
    )

    return templates.TemplateResponse(
        request=request,
        name="greenhouse_gas.html",
        context={
            "request": request,
            "greenhouse_gas": prepared,
        },
    )