"""Base commune des entités."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity import Entity

from .const import DOMAIN
from .house import House


class QuiEstOuEntity(Entity):
    """Entité d'une personne ou d'une pièce."""

    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, house: House, subentry_id: str, key: str, area: str | None = None) -> None:
        self.house = house
        self.subentry_id = subentry_id
        self._attr_translation_key = key
        self._attr_unique_id = f"{subentry_id}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, subentry_id)},
            name=house.entry.subentries[subentry_id].title,
            manufacturer="Qui est où",
            model="Pièce" if area else "Personne",
            entry_type=DeviceEntryType.SERVICE,
        )

    async def async_added_to_hass(self) -> None:
        """S'abonne au suivi."""
        self.async_on_remove(self.house.async_listen(self.async_write_ha_state))
