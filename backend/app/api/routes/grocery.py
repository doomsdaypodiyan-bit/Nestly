"""Grocery request, vendor quote, and group order approval routes."""

from typing import Annotated
from uuid import UUID
from fastapi import APIRouter, Depends, Query, status

from app.api.deps import get_current_user, get_identity, get_repository
from app.core.security import AuthenticatedIdentity
from app.database.repository import DataRepository
from app.schemas.auth import CurrentUserResponse
from app.schemas.common import ErrorResponse
from app.schemas.grocery import (
    DemandAggregationResponse,
    GroceryListResponse,
    GroceryRequestCreate,
    GroceryRequestResponse,
    GroupOrderApprovalRequest,
    GroupOrderPriceUpdate,
    GroupOrderProposeRequest,
    GroupOrderResponse,
    GroupOrderStatusUpdate,
    VendorComparisonOption,
    VendorQuoteResponse,
    VendorResponse,
)
from app.services import grocery_service

router = APIRouter(prefix="/api", tags=["Grocery & Procurement"])


@router.post(
    "/grocery-requests",
    response_model=GroceryRequestResponse,
    status_code=status.HTTP_201_CREATED,
    responses={401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}},
    summary="Submit a resident grocery request",
)
def create_grocery_request(
    payload: GroceryRequestCreate,
    current_user: Annotated[CurrentUserResponse, Depends(get_current_user)],
    identity: Annotated[AuthenticatedIdentity, Depends(get_identity)],
    repo: Annotated[DataRepository, Depends(get_repository)],
) -> GroceryRequestResponse:
    """Persist a resident's grocery item need."""
    return grocery_service.submit_grocery_request(
        actor=current_user,
        payload=payload,
        repo=repo,
        access_token=identity.access_token,
    )


@router.get(
    "/grocery-requests",
    response_model=GroceryListResponse,
    responses={401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}},
    summary="List grocery requests",
)
def list_grocery_requests(
    current_user: Annotated[CurrentUserResponse, Depends(get_current_user)],
    identity: Annotated[AuthenticatedIdentity, Depends(get_identity)],
    repo: Annotated[DataRepository, Depends(get_repository)],
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> GroceryListResponse:
    """Residents view their own requests; admins view all."""
    return grocery_service.list_grocery_requests(
        actor=current_user,
        repo=repo,
        limit=limit,
        offset=offset,
        access_token=identity.access_token,
    )


@router.get(
    "/grocery-requests/aggregate",
    response_model=DemandAggregationResponse,
    responses={401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}},
    summary="Aggregate open grocery demand with unit normalization",
)
def aggregate_grocery_requests(
    current_user: Annotated[CurrentUserResponse, Depends(get_current_user)],
    identity: Annotated[AuthenticatedIdentity, Depends(get_identity)],
    repo: Annotated[DataRepository, Depends(get_repository)],
) -> DemandAggregationResponse:
    """Normalize compatible units and flag unit mismatches across open requests."""
    return grocery_service.aggregate_grocery_demand(
        actor=current_user, repo=repo, access_token=identity.access_token
    )


@router.get(
    "/vendors",
    response_model=list[VendorResponse],
    responses={401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}},
    summary="List active grocery vendors",
)
def list_vendors(
    current_user: Annotated[CurrentUserResponse, Depends(get_current_user)],
    identity: Annotated[AuthenticatedIdentity, Depends(get_identity)],
    repo: Annotated[DataRepository, Depends(get_repository)],
) -> list[VendorResponse]:
    """List active vendors."""
    return grocery_service.list_vendors(
        actor=current_user, repo=repo, access_token=identity.access_token
    )


@router.get(
    "/vendors/{vendor_id}/quotes",
    response_model=list[VendorQuoteResponse],
    responses={401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}},
    summary="List quotes for a vendor (labeled real or demo)",
)
def list_vendor_quotes(
    vendor_id: UUID,
    current_user: Annotated[CurrentUserResponse, Depends(get_current_user)],
    identity: Annotated[AuthenticatedIdentity, Depends(get_identity)],
    repo: Annotated[DataRepository, Depends(get_repository)],
) -> list[VendorQuoteResponse]:
    """List timestamped quotes for a specific vendor."""
    return grocery_service.list_vendor_quotes(
        actor=current_user,
        vendor_id=str(vendor_id),
        repo=repo,
        access_token=identity.access_token,
    )


@router.get(
    "/vendors/compare",
    response_model=list[VendorComparisonOption],
    responses={401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}},
    summary="Compare vendor prices for a product (demo/real labeled)",
)
def compare_vendor_prices(
    current_user: Annotated[CurrentUserResponse, Depends(get_current_user)],
    identity: Annotated[AuthenticatedIdentity, Depends(get_identity)],
    repo: Annotated[DataRepository, Depends(get_repository)],
    product: str | None = Query(default=None),
) -> list[VendorComparisonOption]:
    """Compare available vendor quotes sorted by availability and price."""
    return grocery_service.compare_vendors_for_product(
        actor=current_user,
        product=product,
        repo=repo,
        access_token=identity.access_token,
    )


@router.get(
    "/group-orders",
    response_model=list[GroupOrderResponse],
    responses={401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}},
    summary="List group procurement proposals",
)
def list_group_orders(
    current_user: Annotated[CurrentUserResponse, Depends(get_current_user)],
    identity: Annotated[AuthenticatedIdentity, Depends(get_identity)],
    repo: Annotated[DataRepository, Depends(get_repository)],
) -> list[GroupOrderResponse]:
    """List group order proposals for participating residents or admin."""
    return grocery_service.list_group_orders(
        actor=current_user, repo=repo, access_token=identity.access_token
    )


@router.post(
    "/group-orders/{order_id}/approval",
    response_model=GroupOrderResponse,
    responses={
        401: {"model": ErrorResponse},
        403: {"model": ErrorResponse},
        404: {"model": ErrorResponse},
        409: {"model": ErrorResponse},
    },
    summary="Approve or reject a resident's share in a group order",
)
def decide_group_order_approval(
    order_id: UUID,
    payload: GroupOrderApprovalRequest,
    current_user: Annotated[CurrentUserResponse, Depends(get_current_user)],
    identity: Annotated[AuthenticatedIdentity, Depends(get_identity)],
    repo: Annotated[DataRepository, Depends(get_repository)],
) -> GroupOrderResponse:
    """Capture explicit resident approval before committing their share."""
    return grocery_service.decide_group_order_approval(
        actor=current_user,
        order_id=str(order_id),
        payload=payload,
        repo=repo,
        access_token=identity.access_token,
    )


@router.post(
    "/group-orders/propose",
    response_model=GroupOrderResponse,
    status_code=status.HTTP_201_CREATED,
    responses={
        401: {"model": ErrorResponse},
        403: {"model": ErrorResponse},
        404: {"model": ErrorResponse},
        422: {"model": ErrorResponse},
    },
    summary="Publish a group procurement proposal (admin only)",
)
def propose_group_order(
    payload: GroupOrderProposeRequest,
    current_user: Annotated[CurrentUserResponse, Depends(get_current_user)],
    identity: Annotated[AuthenticatedIdentity, Depends(get_identity)],
    repo: Annotated[DataRepository, Depends(get_repository)],
) -> GroupOrderResponse:
    """Create a group order proposal requiring resident approvals before placement."""
    return grocery_service.propose_group_order(
        actor=current_user,
        payload=payload,
        repo=repo,
        access_token=identity.access_token,
    )


@router.patch(
    "/group-orders/{order_id}/status",
    response_model=GroupOrderResponse,
    responses={
        401: {"model": ErrorResponse},
        403: {"model": ErrorResponse},
        404: {"model": ErrorResponse},
    },
    summary="Advance group order delivery status after full resident approval",
)
def update_group_order_status(
    order_id: UUID,
    payload: GroupOrderStatusUpdate,
    current_user: Annotated[CurrentUserResponse, Depends(get_current_user)],
    identity: Annotated[AuthenticatedIdentity, Depends(get_identity)],
    repo: Annotated[DataRepository, Depends(get_repository)],
) -> GroupOrderResponse:
    """Advance order fulfillment status; blocks placement if unapproved."""
    return grocery_service.advance_group_order_status(
        actor=current_user,
        order_id=str(order_id),
        payload=payload,
        repo=repo,
        access_token=identity.access_token,
    )


@router.patch(
    "/group-orders/{order_id}/price",
    response_model=GroupOrderResponse,
    responses={
        401: {"model": ErrorResponse},
        403: {"model": ErrorResponse},
        404: {"model": ErrorResponse},
    },
    summary="Adjust group order estimate and invalidate stale approvals",
)
def adjust_group_order_price(
    order_id: UUID,
    payload: GroupOrderPriceUpdate,
    current_user: Annotated[CurrentUserResponse, Depends(get_current_user)],
    identity: Annotated[AuthenticatedIdentity, Depends(get_identity)],
    repo: Annotated[DataRepository, Depends(get_repository)],
) -> GroupOrderResponse:
    """Reset participant approvals when price/quote changes."""
    return grocery_service.adjust_group_order_price(
        actor=current_user,
        order_id=str(order_id),
        payload=payload,
        repo=repo,
        access_token=identity.access_token,
    )
