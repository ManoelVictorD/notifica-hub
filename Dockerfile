# notifica-hub — imagem Docker (A24).
#
# Base Alpine (mesma escolha do comunica-anpd): mínima, sem os pacotes do
# Debian bookworm que o Trivy reprova sem correção disponível — krb5,
# systemd, ncurses, perl, pam, sqlite do SO e zlib 1.2.13 (CVE-2023-45853
# só existe correção no zlib 1.3; o bookworm nunca vai receber). O
# `apt-get upgrade` foi tentado antes: corrigiu zlib (DLA-4951-1) e
# util-linux (DLA-4976-1), mas deixou dezenas de HIGH/CRITICAL sem
# versão corrigida no bookworm. No Alpine o conjunto é mínimo e o
# `apk upgrade` resolve o resto.
#
# Imagem fixada por digest (Scorecard Pinned-Dependencies, A25):
# python:3.12-alpine =
# sha256:f78d4aeebc7903c6a445e7480e2d765dc0f67e6d235564e66f1f556172e60612
# (manifest list, verificado em 11/12/2026 no registry Docker Hub).
# O Dependabot (ecossistema docker) mantém o digest atualizado.
FROM python:3.12-alpine@sha256:f78d4aeebc7903c6a445e7480e2d765dc0f67e6d235564e66f1f556172e60612

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PYTHONPATH=/app/src

# Atualiza os pacotes do SO e o pip/setuptools da base: o setuptools da
# imagem tem CVE-2025-47273 (HIGH) e o pip 25.0.1 tem CVEs próprias —
# ambos atualizados aqui, antes do requirements. E remove os wheels
# O upgrade de pip/setuptools usa pin por hash (--require-hashes,
# Scorecard Pinned-Dependencies, A18): as hashes são dos wheels/sdists
# no PyPI (pip 26.3.1, setuptools 84.2.1). Dependabot propõe os upgrades.
# empacotados do ensurepip (setuptools 70.3.0 e pip 25.0.1): o Trivy
# lê o METADATA deles e os sinaliza mesmo depois do upgrade do
# site-packages — e eles nunca são usados em runtime (não há criação
# de venv nem instalação de pacotes dentro do container). Por fim,
# remove os SBOMs de build que os wheels carregam
# (pip/_vendor/bom.cdx.json lista setuptools 70.3.0 — a versão do
# ambiente onde o pip foi construído, não a instalada): o Trivy lê
# SBOMs encontrados na imagem e sinaliza o pacote como instalado
# (falso positivo; o instalado é 84.2.1). Nenhum desses arquivos é
# usado em runtime.
RUN apk update \
    && apk upgrade --no-cache \
    && pip install --no-cache-dir --require-hashes pip==26.3.1 setuptools==84.2.1 \
        --hash=sha256:5a08f47025d7d2502ca1434017098ba9ad26ab253cbfde8065aa4accc0d22afb \
        --hash=sha256:ee241985dd691cdaad474d27452e5014a546fb24b174c8b6419f8b77792c6a79 \
        --hash=sha256:ca140b45d5325a9478f880e351484f62fef15f336462e449ca0c03c873d589c2 \
        --hash=sha256:3ff8b3b5492a0aa66960f4419365a86b84e013070d4313e4d4a6894f5d64d6bc \
    && rm -rf /usr/local/lib/python3.12/ensurepip/_bundled \
    && find /usr/local/lib/python3.12/site-packages -name "bom.cdx.json" -delete

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir --require-hashes -r requirements.txt

COPY src/ ./src/
COPY pyproject.toml README.md ./

RUN adduser -D -u 10001 app \
    && mkdir -p /app/data \
    && chown -R app:app /app
USER app

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=4)"

# O servidor escuta em 0.0.0.0 dentro do container (o CLI local usa 127.0.0.1).
# Chave e canais via variáveis de ambiente — nunca na imagem (B5).
CMD ["python", "-m", "uvicorn", "notifica_hub.app:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000"]
