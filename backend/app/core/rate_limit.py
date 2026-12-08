"""Rate limiting compartilhado.

O limiter vive aqui (e não em `app.main`) para evitar import circular:
`app.main` inclui o router de auth, e esse router precisa do mesmo limiter
para aplicar o limite de requisições em POST /auth/login.

O armazenamento é em memória e por processo; o limite é aplicado por IP.
"""

from slowapi import Limiter
from slowapi.util import get_remote_address

limiter = Limiter(key_func=get_remote_address, default_limits=[])
