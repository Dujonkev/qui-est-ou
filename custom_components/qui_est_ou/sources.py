"""Trouve tout seul les capteurs utiles d'une pièce, et lit les capteurs Bluetooth."""

from __future__ import annotations

import math

from homeassistant.const import STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import HomeAssistant, State
from homeassistant.helpers import area_registry as ar, device_registry as dr, entity_registry as er

PRESENCE_CLASSES = {"motion", "occupancy", "presence"}
# Une caméra ne compte que pour les personnes : un chien sur le canapé n'est pas quelqu'un.
CAMERA_PLATFORMS = {"frigate"}
BEDROOM_WORDS = ("chambre", "bedroom")


def number(state: State | None) -> float | None:
    """Valeur d'un capteur, ou None s'il ne donne rien."""
    if state is None or state.state in (STATE_UNKNOWN, STATE_UNAVAILABLE):
        return None
    try:
        value = float(state.state)
    except ValueError:
        return None
    return value if math.isfinite(value) else None


def discover(hass: HomeAssistant, area_id: str) -> tuple[list[str], list[str]]:
    """Caméras qui reconnaissent une personne, puis détecteurs de mouvement ou de présence."""
    entities, devices = er.async_get(hass), dr.async_get(hass)
    cameras, motion = [], []
    for entity in entities.entities.values():
        if entity.domain != "binary_sensor" or entity.disabled_by or entity.hidden_by:
            continue
        device = devices.async_get(entity.device_id) if entity.device_id else None
        if (entity.area_id or (device.area_id if device else None)) != area_id:
            continue
        kind = entity.device_class or entity.original_device_class
        if entity.platform in CAMERA_PLATFORMS:
            if kind == "occupancy" and "person" in entity.entity_id:
                cameras.append(entity.entity_id)
        elif kind in PRESENCE_CLASSES:
            motion.append(entity.entity_id)
    return sorted(cameras), sorted(motion)


def person_count(camera: str) -> str:
    """Capteur de Frigate qui compte les personnes vues par cette caméra."""
    return f"sensor.{camera.split('.', 1)[1].removesuffix('_occupancy')}_count"


def _normal(text: str) -> str:
    return " ".join(text.casefold().replace("_", " ").replace("-", " ").split())


def area_names(hass: HomeAssistant, area_id: str) -> set[str]:
    """Tous les noms sous lesquels un récepteur Bluetooth peut citer une pièce."""
    area = ar.async_get(hass).async_get_area(area_id)
    if area is None:
        return {_normal(area_id)}
    aliases = [alias for alias in area.aliases if isinstance(alias, str)]
    return {_normal(name) for name in (area.id, area.name, *aliases)}


def heard_in(hass: HomeAssistant, entity_id: str) -> tuple[str, float | None] | None:
    """Pièce et distance données par un capteur Bluetooth (Bermuda, ESPresense, mqtt_room…)."""
    state = hass.states.get(entity_id)
    if state is None or state.state in (STATE_UNKNOWN, STATE_UNAVAILABLE, "", "not_home"):
        return None
    distance = state.attributes.get("distance")
    if distance is None and entity_id.endswith("_area"):
        distance = number(hass.states.get(f"{entity_id.removesuffix('_area')}_distance"))
    try:
        distance = None if distance is None else float(distance)
    except (TypeError, ValueError):
        distance = None
    return _normal(state.state), distance


def looks_like_bedroom(hass: HomeAssistant, area_id: str) -> bool:
    """Une chambre, d'après son nom ou ses alias."""
    return any(word in name for name in area_names(hass, area_id) for word in BEDROOM_WORDS)
