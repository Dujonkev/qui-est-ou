"""Relie les capteurs de Home Assistant au raisonnement."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import STATE_HOME, STATE_OFF, STATE_ON
from homeassistant.core import Event, EventStateChangedData, HomeAssistant, callback
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers.event import async_track_state_change_event, async_track_time_interval
from homeassistant.util import dt as dt_util

from .const import (
    CONF_AREA,
    CONF_BEDROOM,
    CONF_CAMERAS,
    CONF_DELAY,
    CONF_EXTRA_AREAS,
    CONF_HOLD,
    CONF_LIGHT,
    CONF_LINGER,
    CONF_LUX,
    CONF_MOTION,
    CONF_PERSON,
    CONF_PHONE,
    CONF_WORN,
    DEFAULT_DELAY,
    DEFAULT_HOLD,
    DEFAULT_LINGER,
    DEFAULT_LUX,
    SUBENTRY_PERSON,
    SUBENTRY_ROOM,
)
from .model import (
    CAMERA,
    LIGHT,
    MOTION,
    PHONE,
    WORN,
    Person,
    PersonClue,
    RoomClue,
    RoomInfo,
    Settings,
    update,
)
from .sources import area_names, heard_in, looks_like_bedroom, number, person_count

TICK = timedelta(seconds=5)


class House:
    """La maison : ses pièces, ses habitants et leurs indices."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.hass = hass
        self.entry = entry
        options = entry.options
        self.settings = Settings(
            delay=timedelta(seconds=options.get(CONF_DELAY, DEFAULT_DELAY)),
            hold=timedelta(minutes=options.get(CONF_HOLD, DEFAULT_HOLD)),
        )
        self.linger = timedelta(seconds=options.get(CONF_LINGER, DEFAULT_LINGER))
        self.rooms: dict[str, dict[str, Any]] = {}
        self.persons: dict[str, dict[str, Any]] = {}
        self.people: dict[str, Person] = {}
        self._names: dict[str, str] = {}
        for subentry_id, subentry in entry.subentries.items():
            if subentry.subentry_type == SUBENTRY_ROOM:
                room = dict(subentry.data)
                self.rooms[subentry_id] = room
                for area in (room[CONF_AREA], *room.get(CONF_EXTRA_AREAS, [])):
                    for name in area_names(hass, area):
                        self._names.setdefault(name, subentry_id)
            elif subentry.subentry_type == SUBENTRY_PERSON:
                self.persons[subentry_id] = dict(subentry.data)
                self.people[subentry_id] = Person(subentry_id)
        self._listeners: list[Callable[[], None]] = []
        self._last: Any = None
        # Heure du dernier passage de allumé à éteint. Un capteur qui démarre éteint ne compte pas.
        self._cleared: dict[str, datetime] = {}

    @callback
    def async_start(self) -> None:
        """Écoute les capteurs et fait un premier calcul."""
        watched: set[str] = set()
        for room in self.rooms.values():
            watched.update(room.get(CONF_CAMERAS, []), room.get(CONF_MOTION, []))
            watched.update(person_count(camera) for camera in room.get(CONF_CAMERAS, []))
            if room.get(CONF_LIGHT):
                watched.add(room[CONF_LIGHT])
        for person in self.persons.values():
            watched.update(person.get(CONF_WORN, []), person.get(CONF_PHONE, []))
            watched.add(person[CONF_PERSON])
        self.entry.async_on_unload(
            async_track_state_change_event(self.hass, watched, self._on_change)
        )
        self.entry.async_on_unload(async_track_time_interval(self.hass, self._on_tick, TICK))
        self.refresh()

    @callback
    def async_listen(self, listener: Callable[[], None]) -> Callable[[], None]:
        """Abonne une entité ; renvoie la fonction de désabonnement."""
        self._listeners.append(listener)
        return lambda: self._listeners.remove(listener)

    @callback
    def _on_change(self, event: Event[EventStateChangedData]) -> None:
        old, new = event.data["old_state"], event.data["new_state"]
        if old and new and (old.state, new.state) == (STATE_ON, STATE_OFF):
            self._cleared[new.entity_id] = new.last_changed
        self.refresh()

    @callback
    def _on_tick(self, now: datetime) -> None:
        self.refresh()

    def _room_clues(self, now: datetime) -> list[RoomClue]:
        clues = []
        for room_id, room in self.rooms.items():
            for kind, key in ((CAMERA, CONF_CAMERAS), (MOTION, CONF_MOTION)):
                for entity_id in room.get(key, []):
                    state = self.hass.states.get(entity_id)
                    if state is None:
                        continue
                    if state.state == STATE_ON:
                        clues.append(RoomClue(room_id, kind, entity_id))
                    elif (
                        state.state == STATE_OFF
                        and (cleared := self._cleared.get(entity_id))
                        and now - cleared < self.linger
                    ):
                        clues.append(RoomClue(room_id, kind, entity_id, fading=True))
            if entity_id := room.get(CONF_LIGHT):
                lux = number(self.hass.states.get(entity_id))
                if lux is not None and lux >= room.get(CONF_LUX, DEFAULT_LUX):
                    clues.append(RoomClue(room_id, LIGHT, entity_id))
        return clues

    def _room_infos(self) -> dict[str, RoomInfo]:
        infos = {}
        for room_id, room in self.rooms.items():
            counts = [
                number(self.hass.states.get(person_count(camera)))
                for camera in room.get(CONF_CAMERAS, [])
            ]
            # Deux caméras peuvent voir la même personne : on prend le plus grand nombre.
            people = max((int(count) for count in counts if count is not None), default=None)
            bedroom = room.get(CONF_BEDROOM)
            if bedroom is None:
                bedroom = looks_like_bedroom(self.hass, room[CONF_AREA])
            infos[room_id] = RoomInfo(people, bedroom)
        return infos

    def _person_clues(self, data: dict[str, Any]) -> list[PersonClue]:
        clues = []
        for kind, key in ((WORN, CONF_WORN), (PHONE, CONF_PHONE)):
            for entity_id in data.get(key, []):
                heard = heard_in(self.hass, entity_id)
                if heard and (room := self._names.get(heard[0])):
                    clues.append(PersonClue(room, kind, entity_id, heard[1]))
        return clues

    @callback
    def refresh(self) -> None:
        """Relit les capteurs et prévient les entités seulement si la réponse change."""
        now = dt_util.utcnow()
        for key, person in self.people.items():
            data = self.persons[key]
            state = self.hass.states.get(data[CONF_PERSON])
            person.home = state is not None and state.state == STATE_HOME
            person.clues = self._person_clues(data)
        update(
            list(self.people.values()),
            self._room_clues(now),
            now,
            self.settings,
            self._room_infos(),
        )
        answer = [
            (person.home, person.room, person.since, person.confidence, self.reasons(person))
            for person in self.people.values()
        ]
        if answer != self._last:
            self._last = answer
            for listener in list(self._listeners):
                listener()

    def room_name(self, room_id: str | None) -> str | None:
        """Nom actuel de la pièce."""
        if room_id is None or room_id not in self.rooms:
            return None
        area = ar.async_get(self.hass).async_get_area(self.rooms[room_id][CONF_AREA])
        return area.name if area else self.entry.subentries[room_id].title

    def person_name(self, person_id: str) -> str:
        """Prénom affiché."""
        state = self.hass.states.get(self.persons[person_id][CONF_PERSON])
        return state.name if state else self.entry.subentries[person_id].title

    def reasons(self, person: Person) -> list[str]:
        """Types d'indices retenus, sans doublon."""
        return list(dict.fromkeys(clue.kind for clue in person.reasons))

    def occupants(self, room_id: str) -> list[str]:
        """Prénoms des personnes dans une pièce."""
        return [
            self.person_name(key) for key, person in self.people.items() if person.room == room_id
        ]
