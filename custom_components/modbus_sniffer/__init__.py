"""Inizializzazione dell'integrazione Modbus Sniffer."""
from __future__ import annotations

from collections.abc import Iterable
from copy import deepcopy
from dataclasses import dataclass

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_NAME
from homeassistant.core import HomeAssistant
from homeassistant.helpers.typing import ConfigType

from .const import (
    AUDAX_RAW_REGISTER_NAMES,
    CONFIG_ENTRY_MINOR_VERSION,
    CONFIG_ENTRY_VERSION,
    CONF_CONNECTION_MODE,
    CONF_DEVICE_TYPE,
    CONF_INCLUDE_DEFAULTS,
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
from .hub import async_release_hub
from .phase_statistics import PhaseStatistics, phase_statistics_store

PLATFORMS: list[str] = ["sensor"]


@dataclass
class ModbusSnifferRuntimeData:
    """Risorse condivise dalle entità di una config entry."""

    hub_key: tuple[str, str, int]
    statistics: PhaseStatistics | None


def _ensure_domain_data(hass: HomeAssistant) -> dict:
    data = hass.data.setdefault(DOMAIN, {})
    data.setdefault(DATA_HUB, {})
    data.setdefault(DATA_LISTENERS, {})
    return data


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Configurazione dell'integrazione via YAML."""
    _ensure_domain_data(hass)
    return True


def add_missing_sensor_templates(sensors: list[dict], templates: Iterable[dict]) -> None:
    """Aggiunge i modelli per i registri ancora assenti dall'elenco."""
    existing = {sensor[CONF_REGISTER] for sensor in sensors}
    sensors.extend(
        deepcopy(template) for template in templates if template[CONF_REGISTER] not in existing
    )


async def async_migrate_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Gestisce l'aggiornamento delle config entry alle nuove versioni."""

    if entry.version > CONFIG_ENTRY_VERSION:
        return False
    if (
        entry.version == CONFIG_ENTRY_VERSION
        and entry.minor_version >= CONFIG_ENTRY_MINOR_VERSION
    ):
        return True

    data = dict(entry.data)
    options = dict(entry.options)
    if entry.version < 2:
        data.setdefault(CONF_CONNECTION_MODE, DEFAULT_CONNECTION_MODE)
        data.setdefault(CONF_DEVICE_TYPE, DEFAULT_DEVICE_TYPE)
        if not data.get(CONF_NAME):
            data[CONF_NAME] = entry.title or f"{data.get(CONF_SOURCE_HOST, DEFAULT_SOURCE_HOST)}:{data.get(CONF_UDP_PORT, DEFAULT_UDP_PORT)}"

    device_type = data.get(CONF_DEVICE_TYPE, DEFAULT_DEVICE_TYPE)
    templates = DEFAULT_SENSOR_TEMPLATES_BY_DEVICE.get(device_type, [])
    initial_sensors = data.setdefault(CONF_SENSORS, [])
    # Il config flow salvava in data soltanto i modelli iniziali, lasciando le modifiche in options.
    includes_defaults = data.setdefault(CONF_INCLUDE_DEFAULTS, bool(initial_sensors))
    if templates:
        defaults = {sensor[CONF_REGISTER]: sensor for sensor in templates}
        initial_registers = {sensor[CONF_REGISTER] for sensor in initial_sensors}
        # Un registro già offerto in data può essere stato rimosso dalle opzioni.
        additions = [
            template for register, template in defaults.items() if register not in initial_registers
        ]
        for settings in (data, options):
            if CONF_SENSORS not in settings:
                continue
            sensors = [dict(sensor) for sensor in settings[CONF_SENSORS]]
            for sensor in sensors:
                register = sensor[CONF_REGISTER]
                if (
                    register in AUDAX_RAW_REGISTER_NAMES
                    and sensor.get(CONF_NAME) == f"Registro {register} (grezzo)"
                ):
                    sensor[CONF_NAME] = defaults[register][CONF_NAME]
                if register == 5 and sensor.get(CONF_NAME) == "Setpoint mandata":
                    sensor[CONF_NAME] = defaults[5][CONF_NAME]
            if includes_defaults and (settings is data or sensors):
                add_missing_sensor_templates(sensors, additions)
            settings[CONF_SENSORS] = sensors

    hass.config_entries.async_update_entry(
        entry,
        data=data,
        options=options,
        version=CONFIG_ENTRY_VERSION,
        minor_version=CONFIG_ENTRY_MINOR_VERSION,
    )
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
    if not await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        return False
    if (runtime_data := getattr(entry, "runtime_data", None)) is not None:
        try:
            if runtime_data.statistics is not None:
                await runtime_data.statistics.async_stop()
        finally:
            await async_release_hub(hass.data[DOMAIN], runtime_data.hub_key)
    return True


async def async_remove_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Elimina i contatori salvati quando si elimina l'istanza."""
    await phase_statistics_store(hass, entry.entry_id).async_remove()
