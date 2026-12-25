"""Qui est où : la pièce de chaque habitant, à partir des capteurs déjà en place."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.typing import ConfigType

from .const import DOMAIN, PLATFORMS
from .frontend import async_register_card
from .house import House

type QuiEstOuConfigEntry = ConfigEntry[House]

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Déclare la carte une seule fois."""
    await async_register_card(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: QuiEstOuConfigEntry) -> bool:
    """Démarre le suivi."""
    entry.runtime_data = House(hass, entry)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.runtime_data.async_start()
    entry.async_on_unload(entry.add_update_listener(_async_reload))
    return True


async def _async_reload(hass: HomeAssistant, entry: QuiEstOuConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: QuiEstOuConfigEntry) -> bool:
    """Arrête le suivi."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
