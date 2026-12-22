"""Elevação onda 8 (16/12/2026): axe + visual-regression + performance budget.

Serve a demo estática, abre no Chromium headless via Playwright e falha
(exit != 0) com violação axe critical/serious, estouro de budget (bytes
transferidos ou tempo de load) ou diff visual acima do teto.
Ferramentas reais e fixadas: axe-playwright-python (motor axe-core),
playwright e decodificador PNG só com a biblioteca
padrão (o Pillow saiu em 2026-12-21: CVE-2026-137940
na 13.0.0, sem versão corrigida; sem ignore-vuln e
com a mesma semântica de diff de antes).
Pausa de design: nenhum arquivo de interface foi alterado nesta onda.

Uso:
    python scripts/elevacao_ui.py [--update-baseline]
"""

from __future__ import annotations

import argparse
import base64
import binascii
import functools
import http.server
import os
import struct
import sys
import threading
import time
import zlib
from pathlib import Path

BUDGET_BYTES = 30233  # medido 24186 em 16/12/2026 + 25% de margem registrada
BUDGET_MS = 20000  # teto de load (CI frio; medido local bem abaixo)
# Teto cross-env medido: CI (runner) diff 7.342% vs baseline local 0%
# com a mesma fonte determinística (run 49902574930, 16/12/2026) —
# rasterização difere entre ambientes sem mudança de interface.
# Teto 9% registra o medido + margem (precedentes lgpd-mcp 6%,
# logs-mcp 8.5%, mei-virada-2027 9.5%, material-certo 17%,
# mcp-porteiro 21.5%);
# redução exige baseline gerada no runner ou raster determinístico.
MAX_DIFF_RATIO = 0.09
# Ratchet axe (frente de design, 16/12/2026): violação critical/serious já
# medida cuja correção exige mudança de interface fica registrada com teto
# de nós; violação nova ou acima do teto reprova.
KNOWN = {"color-contrast": 2}


def serve(directory: Path) -> tuple[http.server.ThreadingHTTPServer, int]:
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(directory))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, int(server.server_address[1])


_ASSINATURA_PNG = b"\x89PNG\r\n\x1a\n"
_CANAIS_POR_TIPO = {2: 3, 6: 4}  # RGB e RGBA, os tipos que o Playwright emite


def _decodificar_png(dados: bytes) -> tuple[int, int, int, bytes]:
    """Decodifica PNG RGB/RGBA de 8 bits sem entrelaçamento.

    Retorna (largura, altura, canais, pixels) com os pixels crus
    linha a linha, já sem os filtros PNG 0-4. Qualquer outro formato
    (paleta, cinza, 16 bits, entrelaçado) é rejeitado com erro claro:
    screenshot do Playwright e baseline versionada são sempre RGB
    ou RGBA de 8 bits, e formato inesperado não pode passar em
    silêncio por uma comparação errada.
    """
    if dados[:8] != _ASSINATURA_PNG:
        raise ValueError("não é um PNG (assinatura inválida)")
    largura = altura = canais = None
    comprimido = bytearray()
    posicao = 8
    while posicao + 8 <= len(dados):
        tamanho, tipo = struct.unpack(">I4s", dados[posicao : posicao + 8])
        corpo = dados[posicao + 8 : posicao + 8 + tamanho]
        if len(corpo) != tamanho:
            raise ValueError(f"PNG truncado no bloco {tipo!r}")
        crc = dados[posicao + 8 + tamanho : posicao + 12 + tamanho]
        if len(crc) != 4 or struct.unpack(">I", crc)[0] != binascii.crc32(tipo + corpo):
            raise ValueError(f"PNG com CRC inválido no bloco {tipo!r}")
        if tipo == b"IHDR":
            largura, altura, bits, tipo_cor, compressao, filtro, entrelace = (
                struct.unpack(">IIBBBBB", corpo)
            )
            if bits != 8 or tipo_cor not in _CANAIS_POR_TIPO:
                raise ValueError(
                    f"PNG fora do suportado: {bits} bits, tipo de cor {tipo_cor} "
                    "(esperado RGB/RGBA de 8 bits)"
                )
            if compressao != 0 or filtro != 0 or entrelace != 0:
                raise ValueError(
                    "PNG fora do suportado: compressão, filtro ou "
                    "entrelaçamento não padrão"
                )
            canais = _CANAIS_POR_TIPO[tipo_cor]
        elif tipo == b"IDAT":
            comprimido += corpo
        elif tipo == b"IEND":
            break
        posicao += 12 + tamanho
    if largura is None or altura is None or canais is None or not comprimido:
        raise ValueError("PNG sem IHDR ou sem IDAT")
    passo = largura * canais
    esperado = altura * (passo + 1)
    # Teto no tamanho descomprimido: o esperado é conhecido pelo IHDR,
    # então nada além dele é aceito (sem bomba de descompressão).
    descompressor = zlib.decompressobj()
    bruto = descompressor.decompress(bytes(comprimido), esperado + 1)
    if len(bruto) != esperado or not descompressor.eof or descompressor.unused_data:
        raise ValueError(
            f"PNG com {len(bruto)} bytes de pixels, esperado {esperado}"
        )
    pixels = bytearray(altura * passo)
    anterior = bytearray(passo)
    for linha_indice in range(altura):
        inicio = linha_indice * (passo + 1)
        filtro = bruto[inicio]
        linha = bytearray(bruto[inicio + 1 : inicio + 1 + passo])
        if filtro == 0:
            pass
        elif filtro == 1:  # Sub: soma o pixel reconstruído à esquerda
            for i in range(canais, passo):
                linha[i] = (linha[i] + linha[i - canais]) & 0xFF
        elif filtro == 2:  # Up: soma o pixel da linha anterior
            for i in range(passo):
                linha[i] = (linha[i] + anterior[i]) & 0xFF
        elif filtro == 3:  # Average: média de esquerda e acima
            for i in range(passo):
                esquerda = linha[i - canais] if i >= canais else 0
                linha[i] = (linha[i] + ((esquerda + anterior[i]) >> 1)) & 0xFF
        elif filtro == 4:  # Paeth
            for i in range(passo):
                esquerda = linha[i - canais] if i >= canais else 0
                acima = anterior[i]
                diagonal = anterior[i - canais] if i >= canais else 0
                estimativa = esquerda + acima - diagonal
                dist_esquerda = abs(estimativa - esquerda)
                dist_acima = abs(estimativa - acima)
                dist_diagonal = abs(estimativa - diagonal)
                if dist_esquerda <= dist_acima and dist_esquerda <= dist_diagonal:
                    preditor = esquerda
                elif dist_acima <= dist_diagonal:
                    preditor = acima
                else:
                    preditor = diagonal
                linha[i] = (linha[i] + preditor) & 0xFF
        else:
            raise ValueError(f"filtro PNG desconhecido: {filtro}")
        pixels[linha_indice * passo : (linha_indice + 1) * passo] = linha
        anterior = linha
    return largura, altura, canais, bytes(pixels)


def diff_ratio(expected_png: bytes, actual_png: bytes) -> float:
    largura_e, altura_e, canais_e, pixels_e = _decodificar_png(expected_png)
    largura_a, altura_a, canais_a, pixels_a = _decodificar_png(actual_png)
    if (largura_e, altura_e) != (largura_a, altura_a):
        raise SystemExit(
            f"visual: dimensões diferem {(largura_e, altura_e)} "
            f"!= {(largura_a, altura_a)}"
        )
    total = largura_e * altura_e
    diff = 0
    for indice in range(total):
        base_e = indice * canais_e
        base_a = indice * canais_a
        # Alfa ignorado, como no convert("RGB") anterior; mesmo
        # limiar de antes: qualquer canal divergindo mais de 16.
        if (
            abs(pixels_e[base_e] - pixels_a[base_a]) > 16
            or abs(pixels_e[base_e + 1] - pixels_a[base_a + 1]) > 16
            or abs(pixels_e[base_e + 2] - pixels_a[base_a + 2]) > 16
        ):
            diff += 1
    return diff / total


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Elevação UI da demo (axe/visual/budget).")
    parser.add_argument("--update-baseline", action="store_true")
    args = parser.parse_args(argv)

    from axe_playwright_python.sync_playwright import Axe
    from playwright.sync_api import sync_playwright

    repo_root = Path(__file__).resolve().parent.parent
    baseline = repo_root / "tests" / "visual" / "baseline.png"
    server, port = serve(repo_root / "demo")
    url = f"http://127.0.0.1:{port}/index.html"
    executable = os.environ.get("CHROMIUM_EXECUTABLE") or os.environ.get("CHROME_PATH")
    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(executable_path=executable)
            page = browser.new_page(
                bypass_csp=True, viewport={"width": 1280, "height": 800}, reduced_motion="reduce"
            )
            total = {"bytes": 0}
            vistas: set[str] = set()

            def on_response(response: object) -> None:
                # Dedupe por URL: contagem de bytes determinística entre
                # execuções (resposta repetida não infla o budget).
                url = response.url  # type: ignore[attr-defined]
                if url in vistas:
                    return
                vistas.add(url)
                try:
                    # Content-Length é determinístico; body() tem corrida
                    # e subcontava respostas entre execuções.
                    cabecalho = response.headers.get("content-length")  # type: ignore[attr-defined]
                    total["bytes"] += (
                        int(cabecalho) if cabecalho is not None else len(response.body())  # type: ignore[attr-defined]
                    )
                except Exception:  # noqa: BLE001 - corpo indisponível não reprova
                    pass

            page.on("response", on_response)
            started = time.monotonic()
            page.goto(url, wait_until="networkidle", timeout=30000)
            page.wait_for_timeout(800)
            load_ms = int((time.monotonic() - started) * 1000)

            results = Axe().run(page)
            violations = results.response.get("violations", [])
            blocking = [
                v
                for v in violations
                if v.get("impact") in ("critical", "serious")
                and len(v.get("nodes", [])) > KNOWN.get(v.get("id"), 0)
            ]
            print(f"axe: {len(violations)} violações ({len(blocking)} critical/serious)")
            for violation in violations:
                print(
                    f"  [{violation.get('impact')}] {violation.get('id')}: "
                    f"{violation.get('help')} ({len(violation.get('nodes', []))} nós)"
                )
            if blocking:
                print(f"axe: {len(blocking)} violações critical/serious", file=sys.stderr)
                return 1

            print(
                f"performance: {total['bytes']} bytes (budget {BUDGET_BYTES}), "
                f"load {load_ms}ms (budget {BUDGET_MS}ms)"
            )
            if total["bytes"] > BUDGET_BYTES:
                print("budget de bytes estourado", file=sys.stderr)
                return 1
            if load_ms > BUDGET_MS:
                print("budget de load estourado", file=sys.stderr)
                return 1

            # Fonte determinística versionada (subset DejaVu Sans): a pilha
            # do sistema difere local×CI e deslocava o layout no screenshot.
            def fonte(nome: str) -> str:
                caminho = repo_root / "tests" / "visual" / nome
                return base64.b64encode(caminho.read_bytes()).decode()

            page.add_style_tag(
                content=(
                    '@font-face { font-family: "FonteElevacao"; font-weight: 400;'
                    f" src: url(data:font/woff2;base64,{fonte('fonte-elevacao.woff2')})"
                    ' format("woff2"); }'
                    '@font-face { font-family: "FonteElevacao"; font-weight: 700;'
                    f" src: url(data:font/woff2;base64,{fonte('fonte-elevacao-Bold.woff2')})"
                    ' format("woff2"); }'
                    ' * { font-family: "FonteElevacao", sans-serif !important; }'
                )
            )
            page.evaluate("async () => { await document.fonts.ready; }")
            page.wait_for_timeout(300)
            shot = page.screenshot(animations="disabled")
            browser.close()
    finally:
        server.shutdown()

    if args.update_baseline:
        baseline.parent.mkdir(parents=True, exist_ok=True)
        baseline.write_bytes(shot)
        print(f"baseline atualizada: {baseline} ({len(shot)} bytes) — revisão visual obrigatória")
        return 0
    ratio = diff_ratio(baseline.read_bytes(), shot)
    print(f"visual-regression: diff {ratio * 100:.3f}% (máx {MAX_DIFF_RATIO * 100}%)")
    if ratio > MAX_DIFF_RATIO:
        print("regressão visual acima do teto", file=sys.stderr)
        return 1
    print("elevacao-ui: OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
