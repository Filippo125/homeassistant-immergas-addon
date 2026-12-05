"""Inizializzazione dell'integrazione Modbus Sniffer."""
from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_NAME
from homeassistant.core import HomeAssistant
from homeassistant.helpers.typing import ConfigType

from .const import (
    AUDAX_BUS_SENSORS,
    AUDAX_PANEL_SENSORS,
    AUDAX_RAW_REGISTER_NAMES,
    CONF_CONNECTION_MODE,
    CONF_DEVICE_TYPE,
    CONF_REGISTER,
    CONF_SENSORS,
    CONF_SOURCE_HOST,
    CONF_UDP_PORT,
    DATA_HUB,
    DATA_LISTENERS,
    DEFAULT_CONNECTION_MODE,
    DEFAULT_DEVICE_TYPE,
    DEFAULT_SENSOR_TEMPLATES_BY_DEVICE,
    DEFAULT_SOURCE_HOST,
    DEFAULT_UDP_PORT,
    DOMAIN,
)

PLATFORMS: list[str] = ["sensor"]


def _ensure_domain_data(hass: HomeAssistant) -> dict:
    data = hass.data.setdefault(DOMAIN, {})
    data.setdefault(DATA_HUB, {})
    data.setdefault(DATA_LISTENERS, {})
    return data


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Configurazione dell'integrazione via YAML."""
    _ensure_domain_data(hass)
    return True


async def async_migrate_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Gestisce l'aggiornamento delle config entry alle nuove versioni."""

    if entry.version > 8:
        return False
    if entry.version == 8:
        return True

    data = dict(entry.data)
    options = dict(entry.options)
    if entry.version < 2:
        data.setdefault(CONF_CONNECTION_MODE, DEFAULT_CONNECTION_MODE)
        data.setdefault(CONF_DEVICE_TYPE, DEFAULT_DEVICE_TYPE)
        if not data.get(CONF_NAME):
            data[CONF_NAME] = entry.title or f"{data.get(CONF_SOURCE_HOST, DEFAULT_SOURCE_HOST)}:{data.get(CONF_UDP_PORT, DEFAULT_UDP_PORT)}"

    templates = DEFAULT_SENSOR_TEMPLATES_BY_DEVICE.get(data.get(CONF_DEVICE_TYPE, DEFAULT_DEVICE_TYPE), [])
    if templates:
        defaults = {sensor[CONF_REGISTER]: sensor for sensor in templates}
        # La v2 salvava i modelli iniziali in data e le modifiche successive in options.
        initial = {sensor.get(CONF_REGISTER) for sensor in data.get(CONF_SENSORS, [])}
        used_defaults = {1, 3, 4, 5, 48, 63} <= initial
        additions = []
        if entry.version < 3:
            additions.append(0x0191)
        if entry.version < 4:
            additions.extend((0x0017, 0x0055))
        if entry.version < 5:
            additions.extend((0x000C, 0x000B))
        if entry.version < 6:
            additions.extend(sensor[CONF_REGISTER] for sensor in AUDAX_PANEL_SENSORS)
        if entry.version < 7:
            additions.extend(sensor[CONF_REGISTER] for sensor in AUDAX_BUS_SENSORS)
        for settings in (data, options):
            if CONF_SENSORS not in settings:
                continue
            sensors = [dict(sensor) for sensor in settings[CONF_SENSORS]]
            for sensor in sensors:
                register = sensor.get(CONF_REGISTER)
                if register in AUDAX_RAW_REGISTER_NAMES and sensor.get(CONF_NAME) == f"Registro {register} (grezzo)":
                    sensor[CONF_NAME] = defaults[register][CONF_NAME]
                if register == 5 and sensor.get(CONF_NAME) == "Setpoint mandata":
                    sensor[CONF_NAME] = defaults[5][CONF_NAME]
            if used_defaults and sensors:
                existing = {sensor.get(CONF_REGISTER) for sensor in sensors}
                sensors.extend(dict(defaults[reg]) for reg in additions if reg not in existing)
            settings[CONF_SENSORS] = sensors

    hass.config_entries.async_update_entry(entry, data=data, options=options, version=8)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Configura un'istanza tramite interfaccia UI."""
    _ensure_domain_data(hass)
    entry.async_on_unload(entry.add_update_listener(_async_reload_entry))
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def _async_reload_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Rimuove una config entry."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    return unload_ok
