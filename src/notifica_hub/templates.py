"""Modelos de mensagem — renderização segura com Jinja2 sandboxed (B10).

O modelo é dado do operador; as variáveis vêm do chamador da API (entrada não
confiável). Por isso:
- SandboxedEnvironment (sem acesso a atributos/métodos perigosos);
- StrictUndefined: variável ausente é erro 422, nunca silêncio (fail-closed);
- sem filtros customizados que executem código;
- limite de tamanho do modelo e das variáveis (A9/A20).
"""

from __future__ import annotations

from jinja2 import StrictUndefined
from jinja2.exceptions import UndefinedError
from jinja2.sandbox import SandboxedEnvironment

MAX_TEMPLATE_CHARS = 10_000
MAX_VARIABLES = 50
MAX_VARIABLE_VALUE_CHARS = 2_000
MAX_RENDERED_CHARS = 10_000

_ENV = SandboxedEnvironment(undefined=StrictUndefined, autoescape=False)


class TemplateError(ValueError):
    """Modelo inválido ou variável ausente — vira 422 na API."""


def render(template_text: str, variables: dict[str, str]) -> str:
    """Renderiza um modelo com as variáveis. Falha em vez de adivinhar."""
    if len(template_text) > MAX_TEMPLATE_CHARS:
        raise TemplateError(f"modelo maior que {MAX_TEMPLATE_CHARS} caracteres")
    if len(variables) > MAX_VARIABLES:
        raise TemplateError(f"mais de {MAX_VARIABLES} variáveis")
    for key, value in variables.items():
        if len(value) > MAX_VARIABLE_VALUE_CHARS:
            raise TemplateError(f"variável '{key}' maior que {MAX_VARIABLE_VALUE_CHARS} caracteres")
    try:
        template = _ENV.from_string(template_text)
        rendered = template.render(variables)
    except UndefinedError as exc:
        raise TemplateError(f"variável ausente no modelo: {exc}") from exc
    except Exception as exc:  # sintaxe inválida do modelo, etc.
        raise TemplateError(f"modelo inválido: {exc}") from exc
    # Saída com teto (A20): loop/multiplicação no modelo não gera corpo
    # arbitrariamente grande para gravar e enviar.
    if len(rendered) > MAX_RENDERED_CHARS:
        raise TemplateError(
            f"mensagem renderizada maior que {MAX_RENDERED_CHARS} caracteres"
        )
    return rendered


def validate_template_syntax(template_text: str) -> None:
    """Só verifica a sintaxe, sem renderizar (usado no cadastro do modelo)."""
    if len(template_text) > MAX_TEMPLATE_CHARS:
        raise TemplateError(f"modelo maior que {MAX_TEMPLATE_CHARS} caracteres")
    try:
        _ENV.parse(template_text)
    except Exception as exc:
        raise TemplateError(f"modelo inválido: {exc}") from exc
