"""Constantes de Qui est où."""

from __future__ import annotations

from homeassistant.const import Platform

DOMAIN = "qui_est_ou"
PLATFORMS = [Platform.BINARY_SENSOR, Platform.SENSOR]

SUBENTRY_PERSON = "person"
SUBENTRY_ROOM = "room"

CONF_ROOMS = "rooms"
CONF_PERSONS = "persons"

# Pièce
CONF_AREA = "area"
CONF_EXTRA_AREAS = "extra_areas"
CONF_CAMERAS = "cameras"
CONF_MOTION = "motion"
CONF_LIGHT = "illuminance"
CONF_LUX = "lux"
CONF_BEDROOM = "bedroom"

# Personne
CONF_PERSON = "person_entity"
CONF_WORN = "worn"
CONF_PHONE = "phone"

# Options générales
CONF_DELAY = "delay_seconds"
CONF_LINGER = "linger_seconds"
CONF_HOLD = "hold_minutes"

DEFAULT_LUX = 10
DEFAULT_DELAY = 5
DEFAULT_LINGER = 60
DEFAULT_HOLD = 30
