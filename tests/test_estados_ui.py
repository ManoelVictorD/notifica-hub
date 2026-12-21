"""Estados da UI (A95): carregando/vazio/erro reais e testados.

Contrato sobre os arquivos reais da interface: o skeleton de
carregando nasce no HTML (role=status, aria-busy, altura reservada),
o script o remove ao montar, o estado vazio orienta a próxima ação e
o erro é anunciado com recuperação — nunca tela em branco.
"""

import pathlib

RAIZ = pathlib.Path(__file__).resolve().parent.parent
HTML = (RAIZ / "demo/index.html").read_text(encoding="utf-8")
JS = (RAIZ / "demo/app.js").read_text(encoding="utf-8")
CSS = (RAIZ / "demo/styles.css").read_text(encoding="utf-8")


def test_estado_carregando_skeleton_acessivel_e_removido_ao_montar():
    assert 'id="estado-carregando"' in HTML
    assert 'role="status"' in HTML and 'aria-busy="true"' in HTML
    assert "Carregando" in HTML
    assert ".estado-carregando" in CSS and "prefers-reduced-motion" in CSS
    assert "estado-carregando" in JS and "remove()" in JS


def test_estado_vazio_orienta_proxima_acao():
    # Fila/auditoria vazias têm legenda e próxima ação (enfileirar).
    assert "Enfileirar envio" in HTML
    assert "fila" in HTML.lower() and "DLQ" in HTML


def test_estado_erro_anunciado_com_recuperacao():
    assert "Destinatário inválido para o canal" in JS
    assert "Erro ao carregar os dados de exemplo" in JS
    assert "Recarregue a página para tentar de novo" in JS


def test_estado_carregando_fora_do_fluxo_sem_cls():
    # Regressão AUD-04 (21/12/2026): o bloco de carregamento no fluxo
    # era removido quando demo-data.json chegava e todo o conteúdo
    # subia ~127px (CLS 0,131 no mobile). Ele tem que ser flutuante
    # (position: fixed), nascendo e sumindo sem empurrar a página.
    assert ".estado-carregando { position: fixed;" in CSS
    assert "bottom: 16px" in CSS
