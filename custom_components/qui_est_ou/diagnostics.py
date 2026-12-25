"""Diagnostics : réglages et raisonnement, sans prénom."""

from __future__ import annotations

from dataclasses import asdict
from typing import Any

from homeassistant.core import HomeAssistant

from . import QuiEstOuConfigEntry


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: QuiEstOuConfigEntry
) -> dict[str, Any]:
    """De quoi comprendre une mauvaise réponse."""
    house = entry.runtime_data
    return {
        "options": dict(entry.options),
        "rooms": list(house.rooms.values()),
        "people": [
            {
                "home": person.home,
                "room": house.room_name(person.room),
                "confidence": person.confidence,
                "clues": [asdict(clue) for clue in person.clues],
                "reasons": house.reasons(person),
            }
            for person in house.people.values()
        ],
    }
