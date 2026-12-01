"""Service layer de autenticação.

Cobre o registro público de usuários (IAM-04) e o ciclo de sessão
(IAM-05): autenticação, emissão de tokens, rotação de refresh token com
detecção de reuso e revogação de família.

O refresh token é opaco e rotação a cada uso; o banco armazena apenas seu
hash SHA-256. Os tokens de uma sessão compartilham um `family_id`: quando um
token já rotacionado é reapresentado, toda a família é revogada.
"""

import uuid
from datetime import datetime, timedelta, timezone

import bcrypt
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.security.jwt import create_access_token
from app.core.security.password import hash_password, verify_password
from app.core.security.tokens import generate_refresh_token, hash_refresh_token
from app.models.session import RefreshToken
from app.models.user import User
from app.schemas.auth import RegisterRequest
from app.services.audit import log_event

# Hash bcrypt de uma senha desconhecida, usado exclusivamente para igualar o
# tempo de resposta quando o email informado não existe. O custo é o mesmo do
# configurado em produção, de modo que a verificação dummy tenha o mesmo custo
# computacional da verificação real e o tempo de resposta não revele se a
# conta existe.
#
# Observação: um literal "$2b$12$" + "a" * 53 NÃO serve aqui — o bcrypt
# rejeita esse salt ("Invalid salt") e a verificação passaria a ser
# instantânea, anulando a mitigação de timing. Por isso o hash é gerado no
# import, com o custo real de produção.
_DUMMY_HASH = bcrypt.hashpw(
    b"timing-equalization-placeholder",
    bcrypt.gensalt(rounds=settings.bcrypt_rounds),
).decode("utf-8")


async def register_user(db: AsyncSession, data: RegisterRequest) -> User:
    """Cria um novo usuário com role=viewer.

    O email é normalizado (lowercase + strip) para evitar duplicatas por
    variação de caixa; a unicidade é garantida pela constraint UNIQUE do banco.

    Levanta:
    - ValueError: se a senha exceder 72 bytes em UTF-8 (levantado por
      hash_password). O router converte em HTTP 422.
    - IntegrityError: se o email já existir. O router converte em HTTP 409.
    """
    hashed = hash_password(data.password)

    user = User(
        email=data.email.lower().strip(),
        password_hash=hashed,
        name=data.name.strip(),
        role="viewer",
        is_active=True,
    )

    db.add(user)
    await db.commit()
    await db.refresh(user)
    return user


async def authenticate_user(db: AsyncSession, email: str, password: str) -> User | None:
    """Autentica o usuário por email e senha.

    Retorna o User quando as credenciais são válidas e None caso contrário.
    O email inexistente e a senha incorreta produzem o mesmo resultado e o
    mesmo tempo de resposta (a verificação é feita contra um hash dummy),
    para não revelar a existência da conta.
    """
    normalized = email.lower().strip()

    result = await db.execute(select(User).where(User.email == normalized))
    user = result.scalar_one_or_none()

    if user is None:
        verify_password(password, _DUMMY_HASH)
        return None

    if not verify_password(password, user.password_hash):
        return None

    return user


async def issue_tokens(
    db: AsyncSession,
    user: User,
    user_agent: str | None,
    ip_address: str | None,
) -> tuple[str, str]:
    """Emite um par de tokens: access JWT e refresh opaco.

    O hash do refresh é inserido em refresh_tokens, initiating uma nova
    família de sessão.

    Returns:
        Tupla (access_token, raw_refresh_token).
    """
    access_token = create_access_token(user.id, user.role, user.token_version)

    raw_refresh = generate_refresh_token()
    token_hash = hash_refresh_token(raw_refresh)
    family_id = uuid.uuid4()
    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(days=settings.refresh_token_expire_days)

    db.add(
        RefreshToken(
            user_id=user.id,
            token_hash=token_hash,
            family_id=family_id,
            expires_at=expires_at,
            user_agent=user_agent,
            ip_address=ip_address,
        )
    )
    await db.commit()

    return access_token, raw_refresh


async def rotate_refresh_token(
    db: AsyncSession,
    raw_refresh: str,
    user_agent: str | None,
    ip_address: str | None,
) -> tuple[str, str] | None:
    """Rotaciona o refresh token, emitindo um novo par de tokens.

    A rotação é atômica: a linha do token é travada com SELECT ... FOR UPDATE
    antes de qualquer escrita.

    Se o token já estiver revogado, isso indica reuso: toda a família é
    revogada e None é retornado.

    Returns:
        Tupla (access_token, novo_raw_refresh_token) em sucesso; None se o
        token for desconhecido, expirado, reusado ou pertencer a um usuário
        inativo ou inexistente.
    """
    token_hash = hash_refresh_token(raw_refresh)

    result = await db.execute(
        select(RefreshToken)
        .where(RefreshToken.token_hash == token_hash)
        .with_for_update()
    )
    row = result.scalar_one_or_none()
    now = datetime.now(timezone.utc)

    if row is None:
        return None

    if row.revoked_at is not None:
        # Reuso de um token já rotacionado: revoga a família inteira.
        await db.execute(
            update(RefreshToken)
            .where(
                RefreshToken.family_id == row.family_id,
                RefreshToken.revoked_at.is_(None),
            )
            .values(revoked_at=now)
        )
        await db.commit()
        await log_event(
            "auth.token.reuse_detected",
            "denied",
            actor_user_id=row.user_id,
            detail={"family_id": str(row.family_id)},
        )
        return None

    if row.expires_at < now:
        return None

    user_result = await db.execute(select(User).where(User.id == row.user_id))
    user = user_result.scalar_one_or_none()
    if user is None or not user.is_active:
        return None

    # Cria o novo refresh antes de marcar o antigo, para poder apontar
    # replaced_by_id para o token que o substitui.
    new_raw = generate_refresh_token()
    new_hash = hash_refresh_token(new_raw)
    new_row = RefreshToken(
        user_id=user.id,
        token_hash=new_hash,
        family_id=row.family_id,
        expires_at=now + timedelta(days=settings.refresh_token_expire_days),
        user_agent=user_agent,
        ip_address=ip_address,
    )
    db.add(new_row)
    await db.flush()

    row.revoked_at = now
    row.replaced_by_id = new_row.id
    row.last_used_at = now
    await db.commit()

    new_access = create_access_token(user.id, user.role, user.token_version)
    return new_access, new_raw


async def revoke_family(db: AsyncSession, raw_refresh: str) -> bool:
    """Revoga toda a família de refresh tokens do token informado.

    A operação é idempotente: um token já revogado não gera erro.

    Returns:
        True se o token existia no banco (mesmo que já estivesse revogado);
        False se não foi encontrado.
    """
    token_hash = hash_refresh_token(raw_refresh)

    result = await db.execute(
        select(RefreshToken).where(RefreshToken.token_hash == token_hash)
    )
    row = result.scalar_one_or_none()
    if row is None:
        return False

    now = datetime.now(timezone.utc)
    await db.execute(
        update(RefreshToken)
        .where(
            RefreshToken.family_id == row.family_id,
            RefreshToken.revoked_at.is_(None),
        )
        .values(revoked_at=now)
    )
    await db.commit()

    return True
