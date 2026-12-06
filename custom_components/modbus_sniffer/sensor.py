"""Piattaforma sensore per l'integrazione Modbus Sniffer."""
from __future__ import annotations

import logging
from typing import Any, Dict, Iterable, List, Optional, Tuple

import voluptuous as vol

from homeassistant.components.sensor import PLATFORM_SCHEMA, SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_NAME
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import PlatformNotReady
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.typing import ConfigType

from . import ModbusSnifferRuntimeData
from .const import (
    ATTR_RAW_VALUE,
    ATTR_REGISTER,
    ATTR_UNIT_ID,
    AUDAX_PHASES,
    AUDAX_STATUS_REGISTER,
    CONF_CONFIRM_WRITES,
    CONF_CONNECTION_MODE,
    CONF_DEVICE,
    CONF_DEVICE_CLASS,
    CONF_DEVICE_TYPE,
    CONF_FORCE_UPDATE,
    CONF_ICON,
    CONF_OFFSET,
    CONF_POWER_SENSOR,
    CONF_PRECISION,
    CONF_REGISTER,
    CONF_SCALE,
    CONF_SENSORS,
    CONF_SOURCE_HOST,
    CONF_STATE_CLASS,
    CONF_STATE_MAP,
    CONF_TCP_HOST,
    CONF_TCP_PORT,
    CONF_UNIT,
    CONF_UNIT_ID,
    CONF_UDP_PORT,
    DATA_HUB,
    DATA_LISTENERS,
    DEFAULT_CONNECTION_MODE,
    DEFAULT_DEVICE_TYPE,
    DEFAULT_OFFSET,
    DEFAULT_PRECISION,
    DEFAULT_SCALE,
    DEFAULT_SENSOR_TEMPLATES_BY_DEVICE,
    DEFAULT_SOURCE_HOST,
    DEFAULT_TCP_PORT,
    DEFAULT_UDP_PORT,
    DEVICE_TYPE_IMMERGAS_AUDAX_12,
    DEVICE_TYPE_LABELS,
    DOMAIN,
    MODE_TCP,
    MODE_UDP,
)
from .hub import ModbusSnifferHub, async_release_hub
from .phase_statistics import (
    DEFROST_SENSORS,
    DefrostSummarySensor,
    PhaseStatistics,
    PhaseStatisticsSensor,
)

_LOGGER = logging.getLogger(__name__)


def _coerce_register(value: Any) -> int:
    if isinstance(value, str):
        raw = value.strip()
        base = 16 if raw.lower().startswith("0x") else 10
        try:
            value = int(raw, base)
        except ValueError as err:
            raise vol.Invalid(f"Valore registro non valido: {value}") from err
    if not isinstance(value, int):
        raise vol.Invalid(f"Tipo registro non supportato: {type(value)}")
    if not 0 <= value <= 0xFFFF:
        raise vol.Invalid("Il registro deve essere compreso fra 0 e 0xFFFF")
    return value


def _coerce_unit_id(value: Any) -> int:
    if isinstance(value, str):
        raw = value.strip()
        base = 16 if raw.lower().startswith("0x") else 10
        try:
            value = int(raw, base)
        except ValueError as err:
            raise vol.Invalid(f"Unit ID non valido: {value}") from err
    if not isinstance(value, int):
        raise vol.Invalid("Unit ID deve essere un intero")
    if not 0 <= value <= 0xFF:
        raise vol.Invalid("Unit ID deve essere nell'intervallo 0-255")
    return value


def _coerce_state_map(value: Any) -> Dict[int, str]:
    if value is None:
        return {}
    if not isinstance(value, dict):
        raise vol.Invalid("state_map deve essere un mapping")
    result: Dict[int, str] = {}
    for key, label in value.items():
        try:
            key_int = _coerce_register(key)
        except vol.Invalid:
            key_int = _coerce_unit_id(key)
        result[key_int] = cv.string(label)
    return result


def _coerce_identifiers(value: Any) -> Tuple[Tuple[str, str], ...]:
    identifiers = cv.ensure_list(value)
    result = []
    for item in identifiers:
        if not isinstance(item, str):
            raise vol.Invalid("Gli identificatori devono essere stringhe")
        result.append((DOMAIN, item))
    return tuple(result)


DEVICE_SCHEMA = vol.Schema(
    {
        vol.Optional("identifiers"): _coerce_identifiers,
        vol.Optional("manufacturer"): cv.string,
        vol.Optional("model"): cv.string,
        vol.Optional("name"): cv.string,
        vol.Optional("sw_version"): cv.string,
        vol.Optional("via_device"): cv.string,
    }
)


SENSOR_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_NAME): cv.string,
        vol.Required(CONF_REGISTER): _coerce_register,
        vol.Optional(CONF_UNIT_ID): _coerce_unit_id,
        vol.Optional(CONF_SCALE, default=DEFAULT_SCALE): vol.Coerce(float),
        vol.Optional(CONF_OFFSET, default=DEFAULT_OFFSET): vol.Coerce(float),
        vol.Optional(CONF_PRECISION, default=DEFAULT_PRECISION): vol.Any(None, vol.Coerce(int)),
        vol.Optional(CONF_STATE_MAP): _coerce_state_map,
        vol.Optional(CONF_UNIT): cv.string,
        vol.Optional(CONF_DEVICE_CLASS): cv.string,
        vol.Optional(CONF_STATE_CLASS): cv.string,
        vol.Optional(CONF_ICON): cv.string,
        vol.Optional(CONF_FORCE_UPDATE, default=False): cv.boolean,
        vol.Optional(CONF_DEVICE): DEVICE_SCHEMA,
    }
)


PLATFORM_SCHEMA = PLATFORM_SCHEMA.extend(
    {
        vol.Optional(CONF_CONFIRM_WRITES, default=False): cv.boolean,
        vol.Optional(CONF_CONNECTION_MODE, default=DEFAULT_CONNECTION_MODE): vol.In(
            [MODE_UDP, MODE_TCP]
        ),
        vol.Optional(CONF_SOURCE_HOST, default=DEFAULT_SOURCE_HOST): cv.string,
        vol.Optional(CONF_UDP_PORT, default=DEFAULT_UDP_PORT): cv.port,
        vol.Optional(CONF_TCP_HOST, default=""): cv.string,
        vol.Optional(CONF_TCP_PORT, default=DEFAULT_TCP_PORT): cv.port,
        vol.Optional(CONF_DEVICE_TYPE, default=DEFAULT_DEVICE_TYPE): vol.In(list(DEVICE_TYPE_LABELS)),
        vol.Optional(CONF_NAME, default=""): cv.string,
        vol.Required(CONF_SENSORS): vol.All(cv.ensure_list, [SENSOR_SCHEMA]),
    }
)


def _ensure_component_data(hass: HomeAssistant) -> Dict[str, Any]:
    data = hass.data.setdefault(DOMAIN, {})
    data.setdefault(DATA_HUB, {})
    data.setdefault(DATA_LISTENERS, {})
    return data


async def async_setup_platform(
    hass: HomeAssistant,
    config: ConfigType,
    async_add_entities,
    discovery_info=None,
):
    """Configura la piattaforma dei sensori Modbus Sniffer via YAML."""
    component_data = _ensure_component_data(hass)
    mode = config.get(CONF_CONNECTION_MODE, DEFAULT_CONNECTION_MODE)
    if mode == MODE_TCP:
        host = config.get(CONF_TCP_HOST, "").strip()
        port = config.get(CONF_TCP_PORT, DEFAULT_TCP_PORT)
        if not host:
            _LOGGER.error(
                "Configurazione Modbus Sniffer YAML: host TCP mancante per la modalità TCP"
            )
            return
    else:
        host = config.get(CONF_SOURCE_HOST, DEFAULT_SOURCE_HOST).strip()
        port = config.get(CONF_UDP_PORT, DEFAULT_UDP_PORT)
    instance_name = (config.get(CONF_NAME) or "").strip() or None
    device_type = config.get(CONF_DEVICE_TYPE, DEFAULT_DEVICE_TYPE)
    sensors_conf = config[CONF_SENSORS]
    await _async_setup_sensors(
        hass,
        mode,
        host,
        port,
        sensors_conf,
        component_data,
        async_add_entities,
        confirm_writes=config.get(CONF_CONFIRM_WRITES, False),
        instance_name=instance_name,
        device_type=device_type,
    )


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities,
):
    """Configura i sensori partendo da una config entry."""
    component_data = _ensure_component_data(hass)
    mode = entry.data.get(CONF_CONNECTION_MODE, DEFAULT_CONNECTION_MODE)
    if mode == MODE_TCP:
        host = entry.data.get(CONF_TCP_HOST, "").strip()
        port = entry.data.get(CONF_TCP_PORT, DEFAULT_TCP_PORT)
        if not host:
            _LOGGER.error(
                "Config entry Modbus Sniffer %s: host TCP mancante in modalità TCP",
                entry.title,
            )
            return
    else:
        host = entry.data.get(CONF_SOURCE_HOST, DEFAULT_SOURCE_HOST).strip()
        port = entry.data.get(CONF_UDP_PORT, DEFAULT_UDP_PORT)
    instance_name = (entry.data.get(CONF_NAME) or "").strip() or None
    device_type = entry.data.get(CONF_DEVICE_TYPE, DEFAULT_DEVICE_TYPE)
    sensors_conf: Iterable[dict] = entry.options.get(CONF_SENSORS, entry.data.get(CONF_SENSORS, []))
    power_sensor = entry.options.get(CONF_POWER_SENSOR, entry.data.get(CONF_POWER_SENSOR))
    statistics = None
    if power_sensor and device_type == DEVICE_TYPE_IMMERGAS_AUDAX_12:
        statistics = PhaseStatistics(hass, entry.entry_id, power_sensor)
        await statistics.async_restore()
    if not sensors_conf and statistics is None:
        _LOGGER.warning(
            "Nessun sensore definito per l'entry Modbus Sniffer %s (%s:%s)",
            entry.title,
            host,
            port,
        )
        return
    hub_key = await _async_setup_sensors(
        hass,
        mode,
        host,
        port,
        sensors_conf,
        component_data,
        async_add_entities,
        instance_name=instance_name,
        device_type=device_type,
        entry_id=entry.entry_id,
        confirm_writes=entry.options.get(CONF_CONFIRM_WRITES, entry.data.get(CONF_CONFIRM_WRITES, False)),
        statistics=statistics,
    )
    if hub_key is not None:
        entry.runtime_data = ModbusSnifferRuntimeData(hub_key, statistics)


async def _async_setup_sensors(
    hass: HomeAssistant,
    mode: str,
    host: str,
    port: int,
    sensors_conf: Iterable[dict],
    component_data: Dict[str, Any],
    async_add_entities,
    *,
    confirm_writes: bool,
    instance_name: Optional[str] = None,
    device_type: Optional[str] = None,
    entry_id: Optional[str] = None,
    statistics: PhaseStatistics | None = None,
) -> tuple[str, str, int] | None:
    hubs: Dict[Tuple[str, str, int], ModbusSnifferHub] = component_data[DATA_HUB]
    listeners: Dict[Tuple[str, str, int], int] = component_data[DATA_LISTENERS]
    hub_key = (mode, host, int(port))

    validated_sensors = []
    for sensor_conf in sensors_conf:
        try:
            validated_sensors.append(SENSOR_SCHEMA(sensor_conf))
        except vol.Invalid as err:
            _LOGGER.error(
                "Configurazione sensore non valida per %s:%s -> %s", host, port, err
            )
    if not validated_sensors and statistics is None:
        _LOGGER.warning("Nessun sensore valido configurato per %s:%s", host, port)
        return None

    hub = hubs.get(hub_key)
    if hub is None:
        hub = ModbusSnifferHub(hass, mode, host, int(port))
        try:
            await hub.async_start()
        except OSError as exc:
            raise PlatformNotReady(
                f"Impossibile avviare Modbus Sniffer {mode.upper()} su {host}:{port}"
            ) from exc
        hubs[hub_key] = hub
        listeners[hub_key] = 0
        if mode == MODE_UDP:
            _LOGGER.info("Listener UDP Modbus Sniffer attivo su %s:%s", host, port)
        else:
            _LOGGER.info("Listener TCP Modbus Sniffer verso %s:%s avviato", host, port)

    entities: List[SensorEntity] = []
    for validated in validated_sensors:
        entities.append(
            ModbusSnifferSensor(
                hass,
                hub,
                hub_key,
                component_data,
                dict(validated),
                confirm_writes=confirm_writes,
                instance_name=instance_name,
                device_type=device_type,
                entry_id=entry_id,
            )
        )

    listeners[hub_key] += 1 if entry_id is not None else len(entities)
    if statistics is not None:
        status_units = {
            sensor.get(CONF_UNIT_ID)
            for sensor in validated_sensors
            if sensor[CONF_REGISTER] == AUDAX_STATUS_REGISTER
        }
        unit_id = next(iter(status_units)) if len(status_units) == 1 else None
        device_info = DeviceInfo(
            identifiers={(DOMAIN, statistics.entry_id)},
            name=instance_name or DEVICE_TYPE_LABELS[DEVICE_TYPE_IMMERGAS_AUDAX_12],
            model=DEVICE_TYPE_LABELS[DEVICE_TYPE_IMMERGAS_AUDAX_12],
        )
        statistics.async_start(hub, unit_id, confirm_writes)
        entities.extend(
            PhaseStatisticsSensor(statistics, device_info, phase, energy=energy, daily=daily)
            for phase in AUDAX_PHASES
            for energy in (True, False)
            for daily in (True, False)
        )
        entities.extend(
            DefrostSummarySensor(statistics, device_info, description)
            for description in DEFROST_SENSORS
        )
    async_add_entities(entities)
    return hub_key


class ModbusSnifferSensor(SensorEntity):
    """Sensore Home Assistant alimentato dal Modbus Sniffer."""

    _attr_should_poll = False

    def __init__(
        self,
        hass: HomeAssistant,
        hub: ModbusSnifferHub,
        hub_key: Tuple[str, str, int],
        component_data: Dict[str, Any],
        config: dict,
        *,
        confirm_writes: bool,
        instance_name: Optional[str] = None,
        device_type: Optional[str] = None,
        entry_id: Optional[str] = None,
    ) -> None:
        self._hass = hass
        self._confirm_writes = confirm_writes
        self._hub = hub
        self._hub_key = hub_key
        self._component_data = component_data
        self._instance_name = instance_name
        self._device_type = device_type
        self._entry_id = entry_id
        self._mode, self._host, self._port = hub_key
        base_name = config[CONF_NAME]
        if instance_name:
            self._name = f"{instance_name} {base_name}"
        else:
            self._name = base_name
        self._register = config[CONF_REGISTER]
        self._unit_id = config.get(CONF_UNIT_ID)
        self._scale = config[CONF_SCALE]
        self._offset = config[CONF_OFFSET]
        self._precision = config[CONF_PRECISION]
        self._state_map = config.get(CONF_STATE_MAP) or {}
        self._unit = config.get(CONF_UNIT)
        self._device_class = config.get(CONF_DEVICE_CLASS)
        temperature_classes = {"temperature", "temperature_delta"}
        self._signed_temperature = (
            self._device_class in temperature_classes or self._unit == "°C"
        ) and any(
            template[CONF_REGISTER] == self._register
            and template.get(CONF_DEVICE_CLASS) in temperature_classes
            for template in DEFAULT_SENSOR_TEMPLATES_BY_DEVICE.get(device_type, ())
        )
        self._state_class = config.get(CONF_STATE_CLASS)
        self._icon = config.get(CONF_ICON)
        self._force_update = config.get(CONF_FORCE_UPDATE, False)
        self._raw_value: Optional[int] = None
        self._native_value: Any = None
        self._unsubscribe = None
        device_conf = config.get(CONF_DEVICE) or {}
        identifiers = device_conf.get("identifiers")
        if identifiers:
            ident_set = set(identifiers)
        else:
            default_identifier = entry_id or f"{self._mode}:{self._host}:{self._port}"
            ident_set = {(DOMAIN, default_identifier)}
        device_info = {"identifiers": ident_set}
        for key in ("manufacturer", "model", "name", "sw_version", "via_device"):
            if key in device_conf:
                device_info[key] = device_conf[key]
        if "name" not in device_info and instance_name:
            device_info["name"] = instance_name
        if "model" not in device_info and device_type:
            device_info["model"] = DEVICE_TYPE_LABELS.get(device_type, device_type)
        self._device_info = device_info

    @property
    def name(self) -> str:
        return self._name

    @property
    def unique_id(self) -> str:
        uid_part = f"{self._unit_id:02X}" if self._unit_id is not None else "any"
        host = self._host
        port = self._port
        if self._mode == MODE_UDP:
            prefix = f"{DOMAIN}_{host}_{port}"
        else:
            prefix = f"{DOMAIN}_{self._mode}_{host}_{port}"
        return f"{prefix}_{uid_part}_{self._register:04X}"

    @property
    def device_info(self) -> dict:
        return self._device_info

    @property
    def native_unit_of_measurement(self) -> Optional[str]:
        return self._unit

    @property
    def device_class(self) -> Optional[str]:
        return self._device_class

    @property
    def state_class(self) -> Optional[str]:
        return self._state_class

    @property
    def icon(self) -> Optional[str]:
        return self._icon

    @property
    def force_update(self) -> bool:
        return self._force_update

    @property
    def native_value(self):
        return self._native_value

    @property
    def extra_state_attributes(self) -> dict:
        attrs = {
            ATTR_REGISTER: f"0x{self._register:04X}",
        }
        if self._unit_id is not None:
            attrs[ATTR_UNIT_ID] = self._unit_id
        if self._raw_value is not None:
            attrs[ATTR_RAW_VALUE] = self._raw_value
        return attrs

    async def async_added_to_hass(self) -> None:
        self._unsubscribe = async_dispatcher_connect(
            self._hass,
            self._hub.update_signal(self._confirm_writes),
            self._handle_register_update,
        )
        existing = self._hub.get_register(self._unit_id, self._register, self._confirm_writes)
        if existing is not None:
            self._apply_new_value(existing)

    async def async_will_remove_from_hass(self) -> None:
        if self._unsubscribe:
            self._unsubscribe()
            self._unsubscribe = None
        if self._entry_id is None:
            await async_release_hub(self._component_data, self._hub_key)

    @callback
    def _handle_register_update(self, unit_id: int, register: int, value: int) -> None:
        if register != self._register:
            return
        if self._unit_id is not None and unit_id != self._unit_id:
            return
        self._apply_new_value(value)

    @callback
    def _apply_new_value(self, raw_value: int) -> None:
        self._raw_value = raw_value
        if self._state_map:
            self._native_value = self._state_map.get(raw_value, str(raw_value))
        else:
            value = raw_value
            if self._signed_temperature and value >= 0x8000:
                value -= 0x10000
            scaled = value * self._scale + self._offset
            if self._precision == 0:
                scaled = round(scaled)
            elif self._precision is not None:
                scaled = round(scaled, self._precision)
            self._native_value = scaled
        self.async_write_ha_state()
