"""Capteurs : la pièce de chaque personne, et les personnes de chaque pièce."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.const import PERCENTAGE, STATE_NOT_HOME, EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import QuiEstOuConfigEntry
from .const import CONF_AREA, CONF_PERSON
from .entity import QuiEstOuEntity
from .house import House
from .model import Person


async def async_setup_entry(
    hass: HomeAssistant,
    entry: QuiEstOuConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Ajoute les capteurs de chaque personne et de chaque pièce."""
    house = entry.runtime_data
    for key in house.people:
        async_add_entities(
            [RoomSensor(house, key), ConfidenceSensor(house, key), SinceSensor(house, key)],
            config_subentry_id=key,
        )
    for key in house.rooms:
        async_add_entities([OccupantsSensor(house, key)], config_subentry_id=key)


class PersonEntity(QuiEstOuEntity):
    """Entité liée à une personne."""

    @property
    def person(self) -> Person:
        """Suivi de cette personne."""
        return self.house.people[self.subentry_id]


class RoomSensor(PersonEntity, SensorEntity):
    """La pièce où se trouve la personne."""

    def __init__(self, house: House, key: str) -> None:
        super().__init__(house, key, "room")

    @property
    def native_value(self) -> str | None:
        """Nom de la pièce, « not_home » dehors, inconnu sans indice."""
        if not self.person.home:
            return STATE_NOT_HOME
        return self.house.room_name(self.person.room)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """De quoi comprendre la réponse."""
        room = self.house.rooms.get(self.person.room or "")
        return {
            "area_id": room[CONF_AREA] if room else None,
            "previous_room": self.house.room_name(self.person.previous),
            "clues": self.house.reasons(self.person),
            "sources": [clue.source for clue in self.person.reasons],
            "person": self.house.persons[self.subentry_id][CONF_PERSON],
        }


class ConfidenceSensor(PersonEntity, SensorEntity):
    """À quel point la réponse est sûre."""

    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, house: House, key: str) -> None:
        super().__init__(house, key, "confidence")

    @property
    def native_value(self) -> int | None:
        """Pourcentage, seulement à la maison."""
        return self.person.confidence if self.person.home else None


class SinceSensor(PersonEntity, SensorEntity):
    """Heure d'arrivée dans la pièce."""

    _attr_device_class = SensorDeviceClass.TIMESTAMP

    def __init__(self, house: House, key: str) -> None:
        super().__init__(house, key, "since")

    @property
    def native_value(self) -> datetime | None:
        """Dernier changement de pièce."""
        return self.person.since


class OccupantsSensor(QuiEstOuEntity, SensorEntity):
    """Nombre de personnes suivies dans la pièce."""

    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, house: House, key: str) -> None:
        super().__init__(house, key, "occupants", area=house.rooms[key][CONF_AREA])

    @property
    def native_value(self) -> int:
        """Nombre de personnes."""
        return len(self.house.occupants(self.subentry_id))

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Prénoms des personnes présentes."""
        return {
            "names": self.house.occupants(self.subentry_id),
            "area_id": self.house.rooms[self.subentry_id][CONF_AREA],
        }
