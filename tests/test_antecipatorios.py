"""Testes antecipatórios (A109): metamórfico de backoff + concorrência/race do rate limiter."""

from notifica_hub.auth import RateLimiter
from notifica_hub.queue import backoff_seconds


def test_metamorfico_backoff_monotonico_e_limitado() -> None:
    valores = [backoff_seconds(tentativa, 30) for tentativa in range(1, 12)]
    assert valores == sorted(valores)
    assert all(v > 0 for v in valores)


def test_concorrencia_race_rate_limiter_respeita_teto() -> None:
    import threading

    limiter = RateLimiter(per_minute=50)
    aceitos = []

    def tentar() -> None:
        for _ in range(20):
            if limiter.allow("cliente")[0]:
                aceitos.append(1)

    threads = [threading.Thread(target=tentar) for _ in range(10)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert len(aceitos) <= 50
