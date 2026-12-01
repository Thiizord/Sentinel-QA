"""Catálogo de permissões globais e mapeamento role → permissões.

Permissões por projeto (project:*, suite:*, case:*, execution:*) ficam para
IAM-08; aqui existem apenas as permissões globais da plataforma.

O catálogo é um conjunto de strings estáveis, referenciadas pelas
dependencies de RBAC. O mapeamento é global: não há relação com projetos ou
suítes.

Nenhuma permissão, role ou usuário é registrado em log.
"""

from typing import Final

# Catálogo de permissões globais (strings estáveis, usadas nas dependencies)
PERMISSIONS: Final[frozenset[str]] = frozenset(
    {
        "user:read",
        "user:create",
        "user:update",
        "user:delete",
        "user:change_role",
        "user:deactivate",
        "user:reset_password",
        "audit:read",
        "project:read_all",
    }
)

# Mapeamento role → permissões globais
ROLE_PERMISSIONS: Final[dict[str, frozenset[str]]] = {
    "admin": PERMISSIONS,
    "manager": frozenset(),  # manager só tem permissões por projeto (IAM-08)
    "viewer": frozenset(),  # viewer só tem permissões por projeto (IAM-08)
}


def has_permission(role: str, permission: str) -> bool:
    """Retorna True se o role tem a permissão global.

    Args:
        role: papel global do usuário (admin, manager ou viewer).
        permission: identificador da permissão, conforme o catálogo.

    Returns:
        True apenas se a permissão pertence ao conjunto do role. Roles
        desconhecidos não têm nenhuma permissão.
    """
    return permission in ROLE_PERMISSIONS.get(role, frozenset())


def validate_catalog() -> None:
    """Sanidade: todas as permissões em ROLE_PERMISSIONS existem em PERMISSIONS.

    Levanta:
    - ValueError: se algum role referenciar uma permissão fora do catálogo.
    """
    for role, perms in ROLE_PERMISSIONS.items():
        unknown = perms - PERMISSIONS
        if unknown:
            raise ValueError(f"Role '{role}' references unknown permissions: {unknown}")


# Executar no import para falhar cedo
validate_catalog()
