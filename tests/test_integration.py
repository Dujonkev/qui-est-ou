"""L'intégration dans Home Assistant."""

from datetime import timedelta

from homeassistant.config_entries import SOURCE_USER
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import area_registry as ar, entity_registry as er
from homeassistant.util import dt as dt_util
import pytest
from pytest_homeassistant_custom_component.common import async_fire_time_changed

from custom_components.qui_est_ou.const import DOMAIN
from custom_components.qui_est_ou.diagnostics import async_get_config_entry_diagnostics

WATCH = "sensor.montre_area"


@pytest.fixture
async def entry(hass: HomeAssistant):
    """Salon et cuisine, Kim et Lou, capteurs trouvés par pièce."""
    areas, entities = ar.async_get(hass), er.async_get(hass)
    salon, cuisine = areas.async_create("Salon"), areas.async_create("Cuisine")
    for area, name, platform, kind in (
        (salon, "canape_person_occupancy", "frigate", "occupancy"),
        (salon, "canape_dog_occupancy", "frigate", "occupancy"),
        (cuisine, "cuisine_motion", "hue", "motion"),
    ):
        item = entities.async_get_or_create(
            "binary_sensor", platform, name, suggested_object_id=name, original_device_class=kind
        )
        entities.async_update_entity(item.entity_id, area_id=area.id)
        hass.states.async_set(item.entity_id, "off")
    hass.states.async_set("person.kim", "home", {"friendly_name": "Kim"})
    hass.states.async_set("person.lou", "not_home", {"friendly_name": "Lou"})
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {"rooms": [salon.id, cuisine.id], "persons": ["person.kim", "person.lou"]},
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    return hass.config_entries.async_entries(DOMAIN)[0]


def _sub(entry, title):
    return next(item for item in entry.subentries.values() if item.title == title)


async def test_discovery(hass: HomeAssistant, entry) -> None:
    """La caméra « chien » n'est pas prise."""
    assert _sub(entry, "Salon").data["cameras"] == ["binary_sensor.canape_person_occupancy"]
    assert _sub(entry, "Cuisine").data["motion"] == ["binary_sensor.cuisine_motion"]


async def test_follow(hass: HomeAssistant, entry, freezer) -> None:
    """De la cuisine au salon, puis dehors."""
    hass.states.async_set("binary_sensor.cuisine_motion", "on")
    await hass.async_block_till_done()
    assert hass.states.get("sensor.kim_room").state == "Cuisine"
    assert hass.states.get("sensor.lou_room").state == "not_home"
    assert hass.states.get("binary_sensor.cuisine_occupied").state == "on"
    assert hass.states.get("sensor.cuisine_people").attributes["names"] == ["Kim"]

    hass.states.async_set("binary_sensor.cuisine_motion", "off")
    hass.states.async_set("binary_sensor.canape_person_occupancy", "on")
    await hass.async_block_till_done()
    for _ in range(2):
        freezer.tick(timedelta(seconds=6))
        async_fire_time_changed(hass, dt_util.utcnow())
        await hass.async_block_till_done()
    state = hass.states.get("sensor.kim_room")
    assert state.state == "Salon"
    assert state.attributes["previous_room"] == "Cuisine"
    assert state.attributes["clues"] == ["camera"]

    hass.states.async_set("person.kim", "not_home", {"friendly_name": "Kim"})
    await hass.async_block_till_done()
    assert hass.states.get("sensor.kim_room").state == "not_home"
    assert hass.states.get("binary_sensor.salon_occupied").state == "off"


async def test_add_watch(hass: HomeAssistant, entry) -> None:
    """La montre s'ajoute en modifiant la personne ; sa distance est lue."""
    kim = _sub(entry, "Kim")
    result = await hass.config_entries.subentries.async_init(
        (entry.entry_id, "person"),
        context={"source": "reconfigure", "subentry_id": kim.subentry_id},
    )
    assert result["step_id"] == "reconfigure"
    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"], {"worn": [WATCH], "phone": []}
    )
    assert result["reason"] == "reconfigure_successful"
    await hass.async_block_till_done()
    hass.states.async_set("sensor.montre_distance", "0.8")
    hass.states.async_set(WATCH, "salon")
    await hass.async_block_till_done()
    assert hass.states.get("sensor.kim_room").state == "Salon"
    diagnostics = await async_get_config_entry_diagnostics(hass, entry)
    assert diagnostics["people"][0]["clues"][0]["distance"] == 0.8


async def test_add_room(hass: HomeAssistant, entry) -> None:
    """Une pièce s'ajoute après coup, une seule fois."""
    area = ar.async_get(hass).async_create("Bureau")
    for expected in (FlowResultType.CREATE_ENTRY, FlowResultType.ABORT):
        result = await hass.config_entries.subentries.async_init(
            (entry.entry_id, "room"), context={"source": SOURCE_USER}
        )
        result = await hass.config_entries.subentries.async_configure(
            result["flow_id"], {"area": area.id}
        )
        if result["type"] is FlowResultType.FORM:
            result = await hass.config_entries.subentries.async_configure(
                result["flow_id"], {"lux": 10}
            )
        assert result["type"] is expected
        await hass.async_block_till_done()
    assert hass.states.get("binary_sensor.bureau_occupied").state == "off"


async def test_options_and_unload(hass: HomeAssistant, entry) -> None:
    """Les délais se règlent, et tout s'arrête proprement."""
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"delay_seconds": 0, "linger_seconds": 0, "hold_minutes": 5}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_bedroom_and_count(hass: HomeAssistant, entry) -> None:
    """La chambre est reconnue par son nom, et Frigate compte les personnes."""
    area = ar.async_get(hass).async_create("Chambre")
    result = await hass.config_entries.subentries.async_init(
        (entry.entry_id, "room"), context={"source": SOURCE_USER}
    )
    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"], {"area": area.id}
    )
    await hass.config_entries.subentries.async_configure(result["flow_id"], {"lux": 10})
    await hass.async_block_till_done()
    hass.states.async_set("sensor.canape_person_count", "2")
    infos = entry.runtime_data._room_infos()
    assert infos[_sub(entry, "Chambre").subentry_id].bedroom
    assert not infos[_sub(entry, "Salon").subentry_id].bedroom
    assert infos[_sub(entry, "Salon").subentry_id].people == 2
