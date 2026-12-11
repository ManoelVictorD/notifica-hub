"""Testes dos modelos — renderização segura, limites e sandbox (B10)."""

from __future__ import annotations

import pytest

from notifica_hub.templates import TemplateError, render, validate_template_syntax


def test_render_basico():
    assert render("Olá, {{ nome }}!", {"nome": "Ana"}) == "Olá, Ana!"


def test_render_variavel_ausente_e_erro():
    with pytest.raises(TemplateError, match="variável ausente"):
        render("Olá, {{ nome }}!", {})


def test_render_sintaxe_invalida_e_erro():
    with pytest.raises(TemplateError, match="modelo inválido"):
        render("Olá {{ nome ", {"nome": "Ana"})


def test_sandbox_bloqueia_acesso_a_atributo_perigoso():
    # Tentativa clássica de fuga do sandbox Jinja2 — não pode executar nada.
    with pytest.raises(TemplateError):
        render("{{ ''.__class__.__mro__ }}", {})
    with pytest.raises(TemplateError):
        render("{{ config }}", {})


def test_validate_sintaxe_ok_e_invalida():
    validate_template_syntax("Olá {{ nome }}")
    with pytest.raises(TemplateError):
        validate_template_syntax("Olá {{ nome ")


def test_limite_de_variaveis():
    variables = {f"v{i}": "x" for i in range(51)}
    with pytest.raises(TemplateError, match="50 variáveis"):
        render("oi", variables)


def test_limite_de_valor_de_variavel():
    with pytest.raises(TemplateError, match="2000 caracteres"):
        render("{{ v }}", {"v": "x" * 2001})


def test_limite_de_tamanho_do_modelo():
    with pytest.raises(TemplateError, match="10000 caracteres"):
        render("x" * 10001, {})
