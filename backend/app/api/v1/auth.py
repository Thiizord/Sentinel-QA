"""Rotas de autenticação (v1).

Cobre o registro público (IAM-04) e o ciclo de sessão (IAM-05): login com
emissão de tokens, refresh com rotação e logout com revogação de família.

A dependência `get_current_user` e as regras de RBAC pertencem às IAM-06 e
IAM-07 e não são implementadas aqui.
"""

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.config import settings
from app.core.database import get_db
from app.core.rate_limit import limiter
from app.models.user import User
from app.schemas.auth import (
    LoginRequest,
    RefreshRequest,
    RegisterRequest,
    TokenResponse,
)
from app.schemas.user import UserResponse
from app.services.audit import log_event
from app.services.auth import (
    authenticate_user,
    issue_tokens,
    register_user,
    revoke_family,
    rotate_refresh_token,
)

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post(
    "/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED
)
async def register(
    data: RegisterRequest,
    db: AsyncSession = Depends(get_db),
) -> UserResponse:
    """Registra um novo usuário com role=viewer.

    O registro público é opt-in: com AUTH_ALLOW_REGISTRATION=false (padrão)
    o endpoint retorna 403 sem consultar o banco, sem revelar se o email
    existe.
    """
    if not settings.auth_allow_registration:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Registration is disabled",
        )

    try:
        user = await register_user(db, data)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc
    except IntegrityError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email already registered",
        ) from exc

    return UserResponse.model_validate(user)


@router.post("/login", response_model=TokenResponse)
@limiter.limit(settings.rate_limit_login)
async def login(
    request: Request,
    data: LoginRequest,
    db: AsyncSession = Depends(get_db),
) -> TokenResponse:
    """Autentica o usuário e emite um par access + refresh.

    Email inexistente e senha incorreta devolvem a mesma mensagem, para não
    revelar a existência da conta. O par de tokens é rotacionado a cada uso
    do refresh.
    """
    user = await authenticate_user(db, data.email, data.password)
    if user is None:
        await log_event(
            "auth.login.failed",
            "denied",
            ip_address=request.client.host if request.client else None,
            user_agent=request.headers.get("user-agent"),
            detail={"email": data.email},
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials",
        )

    if not user.is_active:
        await log_event(
            "auth.login.failed",
            "denied",
            actor_user=user,
            ip_address=request.client.host if request.client else None,
            user_agent=request.headers.get("user-agent"),
            detail={"reason": "inactive"},
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account disabled",
        )

    access_token, refresh_token = await issue_tokens(
        db,
        user,
        request.headers.get("user-agent"),
        request.client.host if request.client else None,
    )
    await log_event(
        "auth.login.success",
        "allowed",
        actor_user=user,
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )
    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        expires_in=settings.access_token_expire_minutes * 60,
    )


@router.post("/refresh", response_model=TokenResponse)
async def refresh(
    request: Request,
    data: RefreshRequest,
    db: AsyncSession = Depends(get_db),
) -> TokenResponse:
    """Rotaciona o refresh token e emite um novo par de tokens.

    O refresh token anterior deixa de valer. Reapresentar um token já
    rotacionado é tratado como reuso e revoga toda a família da sessão.
    """
    result = await rotate_refresh_token(
        db,
        data.refresh_token,
        request.headers.get("user-agent"),
        request.client.host if request.client else None,
    )
    if result is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired refresh token",
        )

    access_token, new_refresh_token = result
    return TokenResponse(
        access_token=access_token,
        refresh_token=new_refresh_token,
        expires_in=settings.access_token_expire_minutes * 60,
    )


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    request: Request,
    data: RefreshRequest,
    db: AsyncSession = Depends(get_db),
):
    """Revoga a família de refresh tokens do token informado.

    A operação é idempotente: a resposta é sempre 204, mesmo que o token
    não exista ou já esteja revogado.
    """
    await revoke_family(db, data.refresh_token)
    await log_event(
        "auth.logout",
        "allowed",
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )


@router.get("/me", response_model=UserResponse)
async def read_me(current_user: User = Depends(get_current_user)):
    """Devolve o usuário autenticado.

    É a primeira rota protegida da API: exige um access token Bearer válido
    e não expõe password_hash nem token_version.
    """
    return current_user
