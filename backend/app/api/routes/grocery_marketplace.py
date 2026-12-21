"""AI-powered grocery marketplace, cart, individual orders, and group purchase campaign routes."""

from typing import Annotated
from uuid import UUID
from fastapi import APIRouter, Depends, Query, status

from app.api.deps import get_current_user, get_identity, get_repository, get_settings
from app.core.config import Settings
from app.core.security import AuthenticatedIdentity
from app.database.repository import DataRepository
from app.schemas.auth import CurrentUserResponse
from app.schemas.common import ErrorResponse
from app.schemas.grocery_marketplace import (
    AIDemandAnalysisResponse,
    CartItemAddRequest,
    CartItemUpdateRequest,
    GroceryCategoryResponse,
    GroceryOrderCreate,
    GroceryOrderResponse,
    GroceryOrderStatusUpdate,
    GroceryProductCreate,
    GroceryProductResponse,
    GroceryProductUpdate,
    GroupCampaignCreate,
    GroupCampaignJoinRequest,
    GroupCampaignResponse,
    GroupCampaignStatusUpdate,
    ShoppingCartResponse,
)
from app.services import grocery_marketplace_service

router = APIRouter(prefix="/api/marketplace", tags=["Grocery Marketplace & AI Group Purchasing"])


@router.get(
    "/categories",
    response_model=list[GroceryCategoryResponse],
    responses={401: {"model": ErrorResponse}},
    summary="List grocery product categories",
)
def list_categories(
    _current_user: Annotated[CurrentUserResponse, Depends(get_current_user)],
    identity: Annotated[AuthenticatedIdentity, Depends(get_identity)],
    repo: Annotated[DataRepository, Depends(get_repository)],
) -> list[GroceryCategoryResponse]:
    return grocery_marketplace_service.list_categories(repo, identity.access_token)


@router.get(
    "/products",
    response_model=list[GroceryProductResponse],
    responses={401: {"model": ErrorResponse}},
    summary="List grocery products with live stock & bulk pricing",
)
def list_products(
    current_user: Annotated[CurrentUserResponse, Depends(get_current_user)],
    identity: Annotated[AuthenticatedIdentity, Depends(get_identity)],
    repo: Annotated[DataRepository, Depends(get_repository)],
    category_id: UUID | None = Query(default=None),
    search: str | None = Query(default=None),
    include_inactive: bool = Query(default=False),
) -> list[GroceryProductResponse]:
    return grocery_marketplace_service.list_products(
        actor=current_user,
        repo=repo,
        category_id=str(category_id) if category_id else None,
        search=search,
        include_inactive=include_inactive,
        access_token=identity.access_token,
    )


@router.post(
    "/products",
    response_model=GroceryProductResponse,
    status_code=status.HTTP_201_CREATED,
    responses={401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}},
    summary="Create a grocery product and initial inventory (admin only)",
)
def create_product(
    payload: GroceryProductCreate,
    current_user: Annotated[CurrentUserResponse, Depends(get_current_user)],
    identity: Annotated[AuthenticatedIdentity, Depends(get_identity)],
    repo: Annotated[DataRepository, Depends(get_repository)],
) -> GroceryProductResponse:
    return grocery_marketplace_service.create_product(
        current_user, payload, repo, identity.access_token
    )


@router.patch(
    "/products/{product_id}",
    response_model=GroceryProductResponse,
    responses={401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}, 404: {"model": ErrorResponse}},
    summary="Update product prices, active status, or inventory stock (admin only)",
)
def update_product(
    product_id: UUID,
    payload: GroceryProductUpdate,
    current_user: Annotated[CurrentUserResponse, Depends(get_current_user)],
    identity: Annotated[AuthenticatedIdentity, Depends(get_identity)],
    repo: Annotated[DataRepository, Depends(get_repository)],
) -> GroceryProductResponse:
    return grocery_marketplace_service.update_product(
        current_user, str(product_id), payload, repo, identity.access_token
    )


@router.get(
    "/cart",
    response_model=ShoppingCartResponse,
    responses={401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}},
    summary="Get signed-in resident's shopping cart",
)
def get_cart(
    current_user: Annotated[CurrentUserResponse, Depends(get_current_user)],
    identity: Annotated[AuthenticatedIdentity, Depends(get_identity)],
    repo: Annotated[DataRepository, Depends(get_repository)],
) -> ShoppingCartResponse:
    return grocery_marketplace_service.get_cart(current_user, repo, identity.access_token)


@router.post(
    "/cart/items",
    response_model=ShoppingCartResponse,
    responses={401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}, 409: {"model": ErrorResponse}},
    summary="Add product quantity to shopping cart",
)
def add_cart_item(
    payload: CartItemAddRequest,
    current_user: Annotated[CurrentUserResponse, Depends(get_current_user)],
    identity: Annotated[AuthenticatedIdentity, Depends(get_identity)],
    repo: Annotated[DataRepository, Depends(get_repository)],
) -> ShoppingCartResponse:
    return grocery_marketplace_service.add_to_cart(
        current_user, payload, repo, identity.access_token
    )


@router.patch(
    "/cart/items/{product_id}",
    response_model=ShoppingCartResponse,
    responses={401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}, 409: {"model": ErrorResponse}},
    summary="Set cart item quantity (0 removes item)",
)
def update_cart_item(
    product_id: UUID,
    payload: CartItemUpdateRequest,
    current_user: Annotated[CurrentUserResponse, Depends(get_current_user)],
    identity: Annotated[AuthenticatedIdentity, Depends(get_identity)],
    repo: Annotated[DataRepository, Depends(get_repository)],
) -> ShoppingCartResponse:
    return grocery_marketplace_service.update_cart_item(
        current_user, str(product_id), payload, repo, identity.access_token
    )


@router.delete(
    "/cart/items/{product_id}",
    response_model=ShoppingCartResponse,
    responses={401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}},
    summary="Remove product from shopping cart",
)
def remove_cart_item(
    product_id: UUID,
    current_user: Annotated[CurrentUserResponse, Depends(get_current_user)],
    identity: Annotated[AuthenticatedIdentity, Depends(get_identity)],
    repo: Annotated[DataRepository, Depends(get_repository)],
) -> ShoppingCartResponse:
    return grocery_marketplace_service.remove_cart_item(
        current_user, str(product_id), repo, identity.access_token
    )


@router.post(
    "/orders",
    response_model=GroceryOrderResponse,
    status_code=status.HTTP_201_CREATED,
    responses={400: {"model": ErrorResponse}, 401: {"model": ErrorResponse}, 409: {"model": ErrorResponse}},
    summary="Confirm individual grocery order from current shopping cart",
)
def checkout_order(
    payload: GroceryOrderCreate,
    current_user: Annotated[CurrentUserResponse, Depends(get_current_user)],
    identity: Annotated[AuthenticatedIdentity, Depends(get_identity)],
    repo: Annotated[DataRepository, Depends(get_repository)],
) -> GroceryOrderResponse:
    return grocery_marketplace_service.checkout_cart(
        current_user, payload, repo, identity.access_token
    )


@router.get(
    "/orders",
    response_model=list[GroceryOrderResponse],
    responses={401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}},
    summary="List individual grocery orders (own for residents, all for admin)",
)
def list_orders(
    current_user: Annotated[CurrentUserResponse, Depends(get_current_user)],
    identity: Annotated[AuthenticatedIdentity, Depends(get_identity)],
    repo: Annotated[DataRepository, Depends(get_repository)],
) -> list[GroceryOrderResponse]:
    return grocery_marketplace_service.list_orders(current_user, repo, identity.access_token)


@router.patch(
    "/orders/{order_id}/status",
    response_model=GroceryOrderResponse,
    responses={401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}, 409: {"model": ErrorResponse}},
    summary="Advance grocery order status (admin) or cancel unconfirmed order (resident)",
)
def update_order_status(
    order_id: UUID,
    payload: GroceryOrderStatusUpdate,
    current_user: Annotated[CurrentUserResponse, Depends(get_current_user)],
    identity: Annotated[AuthenticatedIdentity, Depends(get_identity)],
    repo: Annotated[DataRepository, Depends(get_repository)],
) -> GroceryOrderResponse:
    return grocery_marketplace_service.update_order_status(
        current_user, str(order_id), payload.status, repo, identity.access_token
    )


@router.get(
    "/group-campaigns",
    response_model=list[GroupCampaignResponse],
    responses={401: {"model": ErrorResponse}},
    summary="List community group purchase campaigns with live progress",
)
def list_campaigns(
    _current_user: Annotated[CurrentUserResponse, Depends(get_current_user)],
    identity: Annotated[AuthenticatedIdentity, Depends(get_identity)],
    repo: Annotated[DataRepository, Depends(get_repository)],
) -> list[GroupCampaignResponse]:
    return grocery_marketplace_service.list_campaigns(repo, identity.access_token)


@router.post(
    "/group-campaigns",
    response_model=GroupCampaignResponse,
    status_code=status.HTTP_201_CREATED,
    responses={401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}},
    summary="Launch a community group purchase campaign (admin only)",
)
def create_campaign(
    payload: GroupCampaignCreate,
    current_user: Annotated[CurrentUserResponse, Depends(get_current_user)],
    identity: Annotated[AuthenticatedIdentity, Depends(get_identity)],
    repo: Annotated[DataRepository, Depends(get_repository)],
) -> GroupCampaignResponse:
    return grocery_marketplace_service.create_campaign(
        current_user, payload, repo, identity.access_token
    )


@router.post(
    "/group-campaigns/{campaign_id}/join",
    response_model=GroupCampaignResponse,
    responses={401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}, 409: {"model": ErrorResponse}},
    summary="Join or update quantity in a group purchase campaign (resident only)",
)
def join_campaign(
    campaign_id: UUID,
    payload: GroupCampaignJoinRequest,
    current_user: Annotated[CurrentUserResponse, Depends(get_current_user)],
    identity: Annotated[AuthenticatedIdentity, Depends(get_identity)],
    repo: Annotated[DataRepository, Depends(get_repository)],
) -> GroupCampaignResponse:
    return grocery_marketplace_service.join_campaign(
        current_user, str(campaign_id), payload, repo, identity.access_token
    )


@router.post(
    "/group-campaigns/{campaign_id}/approve",
    response_model=GroupCampaignResponse,
    responses={401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}, 409: {"model": ErrorResponse}},
    summary="Approve bulk purchasing for a group campaign (admin only)",
)
def approve_campaign(
    campaign_id: UUID,
    current_user: Annotated[CurrentUserResponse, Depends(get_current_user)],
    identity: Annotated[AuthenticatedIdentity, Depends(get_identity)],
    repo: Annotated[DataRepository, Depends(get_repository)],
) -> GroupCampaignResponse:
    return grocery_marketplace_service.approve_campaign(
        current_user, str(campaign_id), repo, identity.access_token
    )


@router.patch(
    "/group-campaigns/{campaign_id}/status",
    response_model=GroupCampaignResponse,
    responses={401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}, 409: {"model": ErrorResponse}},
    summary="Update group purchase status (ordered/delivered/cancelled — admin only)",
)
def update_campaign_status(
    campaign_id: UUID,
    payload: GroupCampaignStatusUpdate,
    current_user: Annotated[CurrentUserResponse, Depends(get_current_user)],
    identity: Annotated[AuthenticatedIdentity, Depends(get_identity)],
    repo: Annotated[DataRepository, Depends(get_repository)],
) -> GroupCampaignResponse:
    return grocery_marketplace_service.update_campaign_status(
        current_user, str(campaign_id), payload.status, repo, identity.access_token
    )


@router.post(
    "/ai-analyze",
    response_model=AIDemandAnalysisResponse,
    responses={401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}},
    summary="Run AI Grocery Agent demand analysis across DB requests & orders",
)
def analyze_grocery_demand(
    current_user: Annotated[CurrentUserResponse, Depends(get_current_user)],
    identity: Annotated[AuthenticatedIdentity, Depends(get_identity)],
    settings: Annotated[Settings, Depends(get_settings)],
    repo: Annotated[DataRepository, Depends(get_repository)],
    create_recommendations: bool = Query(default=False),
) -> AIDemandAnalysisResponse:
    return grocery_marketplace_service.analyze_demand_and_recommend(
        actor=current_user,
        create_recommendations=create_recommendations,
        settings=settings,
        repo=repo,
        access_token=identity.access_token,
    )
