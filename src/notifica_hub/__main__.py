"""Ponto de entrada: `python -m notifica_hub <comando>`.

Os comandos são os da CLI (`servidor`, `enviar`, `estatisticas`,
`verificar-auditoria`) — antes este módulo subia o servidor direto e
ignorava os argumentos, então `python -m notifica_hub estatisticas`
travava o CI subindo o servidor em vez de imprimir as estatísticas.
O servidor continua disponível como `python -m notifica_hub servidor`.
"""

from .cli import main

if __name__ == "__main__":
    raise SystemExit(main())
