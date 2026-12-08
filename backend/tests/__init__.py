"""Suite de testes do backend Sentinel QA (Fase 0d).

Este arquivo torna `tests` um pacote Python. Sem ele, o mypy resolve
`backend/conftest.py` e `backend/tests/conftest.py` para o mesmo nome de
modulo (`conftest`) e aborta com "Duplicate module named conftest".

Com o pacote, os dois arquivos viram modulos distintos (`conftest` e
`tests.conftest`), o que tambem torna inequivoco o import
`from tests.conftest import ...` usado pelos arquivos de teste.
"""
