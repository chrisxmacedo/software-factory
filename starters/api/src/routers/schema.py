from fastapi import APIRouter, Request, status
from fastapi.responses import JSONResponse

router = APIRouter(tags=["discovery"])


@router.get(
    "/schema",
    status_code=status.HTTP_200_OK,
    summary="OpenAPI schema",
    description=(
        "Returns the full OpenAPI schema for this API as JSON. "
        "AI agents and clients can use this endpoint to self-discover "
        "all available operations, parameters, and response shapes at runtime."
    ),
    include_in_schema=True,
    response_class=JSONResponse,
    responses={200: {"description": "The OpenAPI schema document"}},
    openapi_extra={
        "x-agent-hints": {
            "idempotent": True,
            "auth_required": False,
            "use_for": "Discover operations, parameters and response shapes at runtime",
        }
    },
)
async def get_schema(request: Request) -> JSONResponse:
    return JSONResponse(request.app.openapi())
