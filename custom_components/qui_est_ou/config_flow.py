"""Configuration depuis l'interface : la maison, puis ses pièces et ses habitants."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    ConfigSubentryData,
    ConfigSubentryFlow,
    OptionsFlow,
    SubentryFlowResult,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import area_registry as ar, selector
import voluptuous as vol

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
    CONF_PERSONS,
    CONF_PHONE,
    CONF_ROOMS,
    CONF_WORN,
    DEFAULT_DELAY,
    DEFAULT_HOLD,
    DEFAULT_LINGER,
    DEFAULT_LUX,
    DOMAIN,
    SUBENTRY_PERSON,
    SUBENTRY_ROOM,
)
from .sources import discover, looks_like_bedroom


def _entities(domain: str, **config: Any) -> selector.EntitySelector:
    return selector.EntitySelector(selector.EntitySelectorConfig(domain=domain, **config))


def _number(low: float, high: float, unit: str) -> selector.NumberSelector:
    return selector.NumberSelector(
        selector.NumberSelectorConfig(
            min=low, max=high, unit_of_measurement=unit, mode=selector.NumberSelectorMode.BOX
        )
    )


ROOM_FIELDS: dict[vol.Marker, Any] = {
    vol.Optional(CONF_CAMERAS, default=[]): _entities("binary_sensor", multiple=True),
    vol.Optional(CONF_MOTION, default=[]): _entities("binary_sensor", multiple=True),
    vol.Optional(CONF_LIGHT): _entities("sensor", device_class="illuminance"),
    vol.Required(CONF_LUX, default=DEFAULT_LUX): _number(1, 1000, "lx"),
    vol.Optional(CONF_EXTRA_AREAS, default=[]): selector.AreaSelector(
        selector.AreaSelectorConfig(multiple=True)
    ),
    vol.Optional(CONF_BEDROOM): selector.BooleanSelector(),
}
PERSON_FIELDS: dict[vol.Marker, Any] = {
    vol.Optional(CONF_WORN, default=[]): _entities("sensor", multiple=True),
    vol.Optional(CONF_PHONE, default=[]): _entities("sensor", multiple=True),
}


def _area_name(hass: HomeAssistant, area_id: str) -> str:
    area = ar.async_get(hass).async_get_area(area_id)
    return area.name if area else area_id


def _person_name(hass: HomeAssistant, entity_id: str) -> str:
    state = hass.states.get(entity_id)
    return state.name if state else entity_id


def _found(hass: HomeAssistant, area_id: str) -> dict[str, Any]:
    cameras, motion = discover(hass, area_id)
    return {
        CONF_CAMERAS: cameras,
        CONF_MOTION: motion,
        CONF_BEDROOM: looks_like_bedroom(hass, area_id),
    }


class QuiEstOuConfigFlow(ConfigFlow, domain=DOMAIN):
    """Une seule maison, avec ses pièces et ses habitants."""

    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Choix des pièces et des personnes ; les capteurs sont trouvés tout seuls."""
        if user_input is not None:
            subentries: list[ConfigSubentryData] = [
                {
                    "data": {
                        CONF_AREA: area,
                        **_found(self.hass, area),
                        CONF_LUX: DEFAULT_LUX,
                        CONF_EXTRA_AREAS: [],
                    },
                    "subentry_type": SUBENTRY_ROOM,
                    "title": _area_name(self.hass, area),
                    "unique_id": area,
                }
                for area in user_input[CONF_ROOMS]
            ] + [
                {
                    "data": {CONF_PERSON: person, CONF_WORN: [], CONF_PHONE: []},
                    "subentry_type": SUBENTRY_PERSON,
                    "title": _person_name(self.hass, person),
                    "unique_id": person,
                }
                for person in user_input[CONF_PERSONS]
            ]
            return self.async_create_entry(title="Qui est où", data={}, subentries=subentries)
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_ROOMS): selector.AreaSelector(
                        selector.AreaSelectorConfig(multiple=True)
                    ),
                    vol.Required(
                        CONF_PERSONS, default=self.hass.states.async_entity_ids("person")
                    ): _entities("person", multiple=True),
                }
            ),
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> QuiEstOuOptionsFlow:
        """Délais modifiables."""
        return QuiEstOuOptionsFlow()

    @classmethod
    @callback
    def async_get_supported_subentry_types(
        cls, config_entry: ConfigEntry
    ) -> dict[str, type[ConfigSubentryFlow]]:
        """Pièces et personnes s'ajoutent après coup."""
        return {SUBENTRY_ROOM: RoomFlow, SUBENTRY_PERSON: PersonFlow}


class QuiEstOuOptionsFlow(OptionsFlow):
    """Réglage des délais."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Un seul écran."""
        if user_input is not None:
            return self.async_create_entry(data=user_input)
        defaults = {
            CONF_DELAY: DEFAULT_DELAY,
            CONF_LINGER: DEFAULT_LINGER,
            CONF_HOLD: DEFAULT_HOLD,
        }
        return self.async_show_form(
            step_id="init",
            data_schema=self.add_suggested_values_to_schema(
                vol.Schema(
                    {
                        vol.Required(CONF_DELAY): _number(0, 60, "s"),
                        vol.Required(CONF_LINGER): _number(0, 600, "s"),
                        vol.Required(CONF_HOLD): _number(1, 480, "min"),
                    }
                ),
                {**defaults, **self.config_entry.options},
            ),
        )


class _ItemFlow(ConfigSubentryFlow):
    """Ajout puis réglage d'une pièce ou d'une personne."""

    key: str
    picker: Any
    fields: dict[vol.Marker, Any]

    def __init__(self) -> None:
        self._chosen: str = ""

    def _title(self, chosen: str) -> str:
        raise NotImplementedError

    def _defaults(self, chosen: str) -> dict[str, Any]:
        return {}

    def _current(self, data: Mapping[str, Any]) -> dict[str, Any]:
        return dict(data)

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> SubentryFlowResult:
        """Choix de la pièce ou de la personne."""
        if user_input is not None:
            self._chosen = user_input[self.key]
            used = {item.unique_id for item in self._get_entry().subentries.values()}
            if self._chosen in used:
                return self.async_abort(reason="already_configured")
            return await self.async_step_details()
        return self.async_show_form(
            step_id="user", data_schema=vol.Schema({vol.Required(self.key): self.picker})
        )

    async def async_step_details(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Ses capteurs, préremplis quand on les a trouvés."""
        if user_input is not None:
            return self.async_create_entry(
                title=self._title(self._chosen),
                data={self.key: self._chosen, **user_input},
                unique_id=self._chosen,
            )
        return self.async_show_form(
            step_id="details",
            data_schema=self.add_suggested_values_to_schema(
                vol.Schema(self.fields), self._defaults(self._chosen)
            ),
            description_placeholders={"name": self._title(self._chosen)},
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Change les capteurs."""
        subentry = self._get_reconfigure_subentry()
        if user_input is not None:
            return self.async_update_and_abort(
                self._get_entry(),
                subentry,
                data={self.key: subentry.data[self.key], **user_input},
            )
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=self.add_suggested_values_to_schema(
                vol.Schema(self.fields), self._current(subentry.data)
            ),
            description_placeholders={"name": subentry.title},
        )


class RoomFlow(_ItemFlow):
    """Une pièce."""

    key = CONF_AREA
    picker = selector.AreaSelector()
    fields = ROOM_FIELDS

    def _title(self, chosen: str) -> str:
        return _area_name(self.hass, chosen)

    def _defaults(self, chosen: str) -> dict[str, Any]:
        return _found(self.hass, chosen)

    def _current(self, data: Mapping[str, Any]) -> dict[str, Any]:
        # Les pièces ajoutées avant la 1.1.0 n'ont pas encore ce réglage.
        return {CONF_BEDROOM: looks_like_bedroom(self.hass, data[CONF_AREA]), **data}


class PersonFlow(_ItemFlow):
    """Une personne."""

    key = CONF_PERSON
    picker = _entities("person")
    fields = PERSON_FIELDS

    def _title(self, chosen: str) -> str:
        return _person_name(self.hass, chosen)
