import re
from secrets import compare_digest
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from fastapi.responses import Response

from backend.app.models.schemas import (
    DecisionResponse,
    HealthResponse,
    ManagerActionRequest,
    StartDecisionRequest,
)
from backend.app.services.workflow_service import (
    DecisionNotFoundError,
    InvalidDecisionTransitionError,
    WorkflowService,
)
from src.config import settings
from src.sensor import get_sensor_health_snapshot


router = APIRouter(prefix="/api/v1", tags=["decisions"])


def require_owner(
    authorization: Annotated[str | None, Header()] = None,
    x_advisor_owner: Annotated[str | None, Header()] = None,
) -> str:
    secret = settings.advisor_api_secret
    expected = f"Bearer {secret}".encode()
    if not secret or not compare_digest((authorization or "").encode(), expected):
        raise HTTPException(status_code=401, detail="Authentication required.")
    if not x_advisor_owner or not re.fullmatch(r"(?:google|github):[A-Za-z0-9._-]{1,100}", x_advisor_owner):
        raise HTTPException(status_code=401, detail="A valid signed-in account is required.")
    return x_advisor_owner


DecisionOwner = Annotated[str, Depends(require_owner)]


def get_workflow_service(request: Request) -> WorkflowService:
    service = getattr(request.app.state, "workflow_service", None)
    if service is None:
        raise HTTPException(status_code=503, detail="Workflow service is not ready")
    return service


@router.post("/decisions/start", response_model=DecisionResponse)
async def start_decision(
    payload: StartDecisionRequest,
    owner_id: DecisionOwner,
    service: WorkflowService = Depends(get_workflow_service),
) -> DecisionResponse:
    selected_zone = (payload.zone or settings.grid_zone).strip() or settings.grid_zone
    if selected_zone not in {settings.grid_zone, *settings.routing_candidate_zones}:
        raise HTTPException(status_code=422, detail="Select a supported grid zone.")
    if not payload.demo_scenario and not settings.enable_live_grid_data:
        raise HTTPException(status_code=503, detail="Live grid data is disabled. Choose a demo scenario.")
    if not payload.demo_scenario and settings.live_grid_owner_id and owner_id != settings.live_grid_owner_id:
        raise HTTPException(status_code=403, detail="Live grid data is available to the configured account.")

    decision_id = service.create_decision_id()
    await service.start_decision(
        decision_id,
        payload.estimated_kwh,
        payload.threshold,
        selected_zone,
        payload.demo_scenario,
        owner_id=owner_id,
    )
    try:
        return await service.get_decision(decision_id, owner_id=owner_id)
    except DecisionNotFoundError as exc:
        raise HTTPException(status_code=503, detail="The decision could not be saved. Please try again.") from exc


@router.get("/decisions/{decision_id}", response_model=DecisionResponse)
async def get_decision(
    decision_id: str, owner_id: DecisionOwner, service: WorkflowService = Depends(get_workflow_service)
) -> DecisionResponse:
    try:
        return await service.get_decision(decision_id, owner_id=owner_id)
    except DecisionNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/decisions/{decision_id}/run-local", response_model=DecisionResponse)
async def run_local_decision(
    decision_id: str,
    payload: ManagerActionRequest,
    owner_id: DecisionOwner,
    service: WorkflowService = Depends(get_workflow_service),
) -> DecisionResponse:
    try:
        return await service.run_local_decision(
            decision_id,
            manager_id=payload.manager_id,
            override_reason=payload.override_reason,
            owner_id=owner_id,
        )
    except DecisionNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except InvalidDecisionTransitionError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.post("/decisions/{decision_id}/route", response_model=DecisionResponse)
async def route_decision(
    decision_id: str,
    payload: ManagerActionRequest,
    owner_id: DecisionOwner,
    service: WorkflowService = Depends(get_workflow_service),
) -> DecisionResponse:
    try:
        return await service.route_decision(
            decision_id,
            manager_id=payload.manager_id,
            override_reason=payload.override_reason,
            owner_id=owner_id,
        )
    except DecisionNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except InvalidDecisionTransitionError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.post("/decisions/{decision_id}/postpone", response_model=DecisionResponse)
async def postpone_decision(
    decision_id: str,
    payload: ManagerActionRequest,
    owner_id: DecisionOwner,
    service: WorkflowService = Depends(get_workflow_service),
) -> DecisionResponse:
    try:
        return await service.postpone_decision(
            decision_id,
            manager_id=payload.manager_id,
            override_reason=payload.override_reason,
            owner_id=owner_id,
        )
    except DecisionNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except InvalidDecisionTransitionError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.get("/decisions/{decision_id}/audit.csv")
async def decision_audit_csv(
    decision_id: str, owner_id: DecisionOwner, service: WorkflowService = Depends(get_workflow_service)
) -> Response:
    try:
        csv_data = await service.get_audit_csv(decision_id, owner_id=owner_id)
    except DecisionNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    return Response(
        content=csv_data,
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="{decision_id}_audit.csv"',
            "Cache-Control": "private, no-store",
        },
    )


@router.get("/health", response_model=HealthResponse)
async def health(request: Request) -> HealthResponse:
    storage_mode = getattr(request.app.state, "storage_mode", "postgres" if settings.database_url else "sqlite")
    langgraph_db_path = getattr(request.app.state, "langgraph_db_path", settings.langgraph_db_path)
    if storage_mode == "postgres":
        langgraph_db_path = None
    sensor_health = get_sensor_health_snapshot()
    return HealthResponse(
        status="ok",
        storage_mode=storage_mode,
        langgraph_db_path=langgraph_db_path,
        sensor_reachable=sensor_health["sensor_reachable"],
        last_sensor_success_at=sensor_health["last_sensor_success_at"],
    )
