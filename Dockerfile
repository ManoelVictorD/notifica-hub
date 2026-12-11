# notifica-hub — imagem Docker (A24).
# Base mínima, usuário não-root, nenhum segredo na imagem, Trivy no CI (A2).
FROM python:3.13-slim-bookworm

# Atualiza os pacotes do SO na build: a imagem base carrega CVEs
# HIGH/CRITICAL que o Trivy reprova no CI (A2) — zlib (DLA-4951-1,
# CVE-2026-85091 e CVE-2026-27171) e util-linux (DLA-4976-1,
# CVE-2026-53613 e outras), ambas corrigidas no repositório de
# segurança do Debian bookworm. Sem o upgrade, a imagem nunca passa
# no scan. O pip da base (25.0.1) também tem CVEs — atualizado junto.
RUN apt-get update \
    && apt-get upgrade -y --no-install-recommends \
    && rm -rf /var/lib/apt/lists/* \
    && pip install --no-cache-dir --upgrade pip

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PYTHONPATH=/app/src

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY src/ ./src/
COPY pyproject.toml README.md ./

RUN useradd --create-home --uid 10001 app \
    && mkdir -p /app/data \
    && chown -R app:app /app
USER app

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=4)"

# O servidor escuta em 0.0.0.0 dentro do container (o CLI local usa 127.0.0.1).
# Chave e canais via variáveis de ambiente — nunca na imagem (B5).
CMD ["python", "-m", "uvicorn", "notifica_hub.app:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000"]
