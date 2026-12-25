"""Capteur « occupée » de chaque pièce."""

from __future__ import annotations

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import QuiEstOuConfigEntry
from .const import CONF_AREA
from .entity import QuiEstOuEntity
from .house import House


async def async_setup_entry(
    hass: HomeAssistant,
    entry: QuiEstOuConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Ajoute un capteur par pièce."""
    house = entry.runtime_data
    for key in house.rooms:
        async_add_entities([OccupiedSensor(house, key)], config_subentry_id=key)


class OccupiedSensor(QuiEstOuEntity, BinarySensorEntity):
    """Allumé quand au moins une personne suivie est dans la pièce."""

    _attr_device_class = BinarySensorDeviceClass.OCCUPANCY

    def __init__(self, house: House, key: str) -> None:
        super().__init__(house, key, "occupied", area=house.rooms[key][CONF_AREA])

    @property
    def is_on(self) -> bool:
        """Quelqu'un est là."""
        return bool(self.house.occupants(self.subentry_id))
