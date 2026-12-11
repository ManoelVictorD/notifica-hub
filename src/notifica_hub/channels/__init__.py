"""Canais — exporta o registro de canais por nome."""

from __future__ import annotations

from ..config import Settings
from .base import Channel
from .email import EmailChannel
from .telegram import TelegramChannel
from .whatsapp import WhatsAppChannel

CHANNELS = ("email", "whatsapp", "telegram")


def build_channels(settings: Settings) -> dict[str, Channel]:
    """Instancia os três canais com as configurações do operador."""
    return {
        "email": EmailChannel(settings),
        "whatsapp": WhatsAppChannel(settings),
        "telegram": TelegramChannel(settings),
    }


__all__ = [
    "CHANNELS",
    "Channel",
    "EmailChannel",
    "TelegramChannel",
    "WhatsAppChannel",
    "build_channels",
]
