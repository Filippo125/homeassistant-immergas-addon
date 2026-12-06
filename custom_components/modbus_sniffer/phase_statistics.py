"""Contabilizza durata ed energia elettrica per stato operativo dell'Audax."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
from math import isfinite

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import (
    ATTR_UNIT_OF_MEASUREMENT,
    EVENT_HOMEASSISTANT_STOP,
    UnitOfEnergy,
    UnitOfPower,
    UnitOfTime,
)
from homeassistant.core import (
    CALLBACK_TYPE,
    Event,
    EventStateChangedData,
    HomeAssistant,
    State,
    callback,
)
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.dispatcher import async_dispatcher_connect, async_dispatcher_send
from homeassistant.helpers.event import async_track_state_change_event, async_track_utc_time_change
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util
from homeassistant.util.unit_conversion import PowerConverter

from .const import AUDAX_DEFROST_PHASE, AUDAX_PHASES, AUDAX_STATUS_REGISTER, DOMAIN
from .hub import ModbusSnifferHub

# In esercizio il registro viene letto ogni pochi secondi. Dopo un'interruzione
# del bus il contatore smette di attribuire tempo ed energia all'ultimo stato.
PHASE_TIMEOUT = timedelta(minutes=1)
POWER_UNITS = {UnitOfPower.WATT, UnitOfPower.KILO_WATT, UnitOfPower.MILLIWATT}

DEFROST_SENSORS = (
    SensorEntityDescription(
        key="cycles_today",
        name="Cicli sbrinamento oggi",
        icon="mdi:snowflake-melt",
        suggested_display_precision=0,
    ),
    SensorEntityDescription(
        key="average_minutes_today",
        name="Durata media sbrinamento oggi",
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.MINUTES,
        suggested_display_precision=1,
    ),
    SensorEntityDescription(
        key="last_energy_kwh",
        name="Consumo ultimo sbrinamento",
        device_class=SensorDeviceClass.ENERGY,
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        suggested_display_precision=3,
    ),
)


def phase_statistics_store(hass: HomeAssistant, entry_id: str) -> Store:
    return Store(hass, 1, f"{DOMAIN}.phase_statistics.{entry_id}")


def _power_kw(state: State | None) -> float | None:
    if state is None:
        return None
    unit = state.attributes.get(ATTR_UNIT_OF_MEASUREMENT)
    if unit not in POWER_UNITS:
        return None
    try:
        power = float(state.state)
    except ValueError:
        return None
    if not isfinite(power):
        return None
    return PowerConverter.convert(max(0.0, power), unit, UnitOfPower.KILO_WATT)


@dataclass
class PhaseUsage:
    """Contatori di una fase per un singolo periodo."""

    hours: float = 0.0
    kwh: float = 0.0

    def add(self, seconds: float, power_kw: float | None) -> None:
        hours = seconds / 3600
        self.hours += hours
        if power_kw is not None:
            self.kwh += hours * power_kw


@dataclass
class DefrostCycle:
    """Misure accumulate durante un singolo sbrinamento osservato."""

    seconds: float = 0.0
    kwh: float | None = 0.0

    def add(self, seconds: float, power_kw: float | None) -> None:
        self.seconds += seconds
        if power_kw is None:
            self.kwh = None
        elif self.kwh is not None:
            self.kwh += seconds / 3600 * power_kw


@dataclass
class DefrostSummary:
    """Riepilogo dei cicli completati e consumo dell'ultimo ciclo."""

    cycles_today: int = 0
    seconds_today: float = 0.0
    last_energy_kwh: float | None = None

    @property
    def average_minutes_today(self) -> float | None:
        if self.cycles_today:
            return self.seconds_today / (60 * self.cycles_today)
        return None

    def reset_day(self) -> None:
        self.cycles_today = 0
        self.seconds_today = 0.0

    def complete(self, cycle: DefrostCycle) -> None:
        self.cycles_today += 1
        self.seconds_today += cycle.seconds
        self.last_energy_kwh = cycle.kwh


class PhaseStatistics:
    """Condivide il conteggio e il salvataggio tra tutti i sensori per fase."""

    def __init__(self, hass: HomeAssistant, entry_id: str, power_sensor: str) -> None:
        self.hass = hass
        self.entry_id = entry_id
        self.signal = f"{DOMAIN}_phase_statistics_{entry_id}"
        self.today = {phase: PhaseUsage() for phase in AUDAX_PHASES}
        self.total = {phase: PhaseUsage() for phase in AUDAX_PHASES}
        self.defrost = DefrostSummary()
        self._defrost_cycle: DefrostCycle | None = None
        self._power_sensor = power_sensor
        self._store = phase_statistics_store(hass, entry_id)
        self._last_update = dt_util.utcnow()
        self._day = dt_util.as_local(self._last_update).date()
        self._phase: int | None = None
        self._phase_until = self._last_update
        self._power: float | None = None
        self._unsubscribers: list[CALLBACK_TYPE] = []
        self._dirty = False

    async def async_restore(self) -> None:
        """Recupera i totali salvati e il progressivo del giorno corrente."""
        if not (data := await self._store.async_load()):
            return
        same_day = self._day.isoformat() == data["day"]
        for phase in AUDAX_PHASES:
            self.total[phase] = PhaseUsage(**data["total"].get(str(phase), {}))
            if same_day:
                self.today[phase] = PhaseUsage(**data["today"].get(str(phase), {}))
        self.defrost = DefrostSummary(**data.get("defrost", {}))
        if not same_day:
            self.defrost.reset_day()

    @callback
    def async_start(
        self, hub: ModbusSnifferHub, unit_id: int | None, confirm_writes: bool
    ) -> None:
        """Ascolta il registro operativo e la potenza istantanea."""
        self._unit_id = unit_id
        self._power = _power_kw(self.hass.states.get(self._power_sensor))
        self._unsubscribers = [
            async_dispatcher_connect(
                self.hass, hub.update_signal(confirm_writes), self._async_phase_changed
            ),
            async_track_state_change_event(
                self.hass, self._power_sensor, self._async_power_changed
            ),
            async_track_utc_time_change(self.hass, self._async_refresh, second=0),
            self.hass.bus.async_listen(EVENT_HOMEASSISTANT_STOP, self._async_shutdown),
        ]

    def _advance(self, now: datetime) -> None:
        """Integra l'ultimo campione fino alla prossima lettura o alla scadenza."""
        if now <= self._last_update:
            return

        day = dt_util.as_local(now).date()
        if day != self._day:
            self._day = day
            self.today = {phase: PhaseUsage() for phase in AUDAX_PHASES}
            self.defrost.reset_day()
            self._dirty = True

        end = min(now, self._phase_until)
        if self._phase is not None and end > self._last_update:
            seconds = (end - self._last_update).total_seconds()
            self.total[self._phase].add(seconds, self._power)
            if self._defrost_cycle is not None:
                self._defrost_cycle.add(seconds, self._power)
            midnight = dt_util.as_utc(dt_util.start_of_local_day(day))
            start_today = max(self._last_update, midnight)
            if end > start_today:
                self.today[self._phase].add((end - start_today).total_seconds(), self._power)
            self._dirty = True
        self._last_update = now

    @callback
    def _async_phase_changed(self, unit_id: int, register: int, value: int) -> None:
        if register != AUDAX_STATUS_REGISTER or (
            self._unit_id is not None and unit_id != self._unit_id
        ):
            return
        now = dt_util.utcnow()
        self._advance(now)
        phase = value if value in AUDAX_PHASES else None
        # Un ciclo richiede letture consecutive e transizioni osservate a entrambi gli estremi.
        if now > self._phase_until or phase is None:
            self._defrost_cycle = None
        elif phase != self._phase:
            if phase == AUDAX_DEFROST_PHASE and self._phase is not None:
                self._defrost_cycle = DefrostCycle()
            elif self._defrost_cycle is not None:
                self.defrost.complete(self._defrost_cycle)
                self._defrost_cycle = None
                self._store.async_delay_save(self._snapshot, 5)
        self._phase_until = now + PHASE_TIMEOUT
        if phase != self._phase:
            self._phase = phase
            async_dispatcher_send(self.hass, self.signal)

    @callback
    def _async_power_changed(self, event: Event[EventStateChangedData]) -> None:
        power = _power_kw(event.data["new_state"])
        if power != self._power:
            self._advance(dt_util.utcnow())
            self._power = power

    @callback
    def _async_refresh(self, _now: datetime) -> None:
        self._advance(dt_util.utcnow())
        if self._dirty:
            self._store.async_delay_save(self._snapshot, 5)
            self._dirty = False
            async_dispatcher_send(self.hass, self.signal)

    def _snapshot(self) -> dict:
        return {
            "day": self._day.isoformat(),
            "today": {str(phase): asdict(usage) for phase, usage in self.today.items()},
            "total": {str(phase): asdict(usage) for phase, usage in self.total.items()},
            "defrost": asdict(self.defrost),
        }

    @callback
    def _async_stop_tracking(self) -> None:
        if self._unsubscribers:
            self._advance(dt_util.utcnow())
            for unsubscribe in self._unsubscribers:
                unsubscribe()
            self._unsubscribers.clear()

    @callback
    def _async_shutdown(self, _event: Event) -> None:
        self._async_stop_tracking()
        self._store.async_delay_save(self._snapshot)

    async def async_stop(self) -> None:
        """Salva i contatori prima che l'istanza venga ricaricata o rimossa."""
        self._async_stop_tracking()
        await self._store.async_save(self._snapshot())


class _StatisticsSensor(SensorEntity):
    """Pubblica i contatori quando il gestore condivide una nuova lettura."""

    _attr_should_poll = False

    def __init__(self, statistics: PhaseStatistics, device_info: DeviceInfo) -> None:
        self._statistics = statistics
        self._attr_device_info = device_info

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(
            async_dispatcher_connect(self.hass, self._statistics.signal, self.async_write_ha_state)
        )


class PhaseStatisticsSensor(_StatisticsSensor):
    """Espone un contatore giornaliero o cumulativo per una fase."""

    _attr_suggested_display_precision = 3

    def __init__(
        self,
        statistics: PhaseStatistics,
        device_info: DeviceInfo,
        phase: int,
        *,
        energy: bool,
        daily: bool,
    ) -> None:
        super().__init__(statistics, device_info)
        self._phase = phase
        self._energy = energy
        self._daily = daily
        metric = "energy" if energy else "duration"
        period = "daily" if daily else "total"
        self._attr_unique_id = f"{statistics.entry_id}_phase_{phase}_{metric}_{period}"
        label = "Consumo" if energy else "Tempo"
        suffix = "oggi" if daily else "totale"
        self._attr_name = f"{device_info['name']} {label} {AUDAX_PHASES[phase]} {suffix}"
        if energy:
            self._attr_device_class = SensorDeviceClass.ENERGY
            self._attr_native_unit_of_measurement = UnitOfEnergy.KILO_WATT_HOUR
        else:
            self._attr_device_class = SensorDeviceClass.DURATION
            self._attr_native_unit_of_measurement = UnitOfTime.HOURS
        if not daily:
            self._attr_state_class = SensorStateClass.TOTAL

    @property
    def native_value(self) -> float:
        counters = self._statistics.today if self._daily else self._statistics.total
        usage = counters[self._phase]
        return usage.kwh if self._energy else usage.hours


class DefrostSummarySensor(_StatisticsSensor):
    """Espone un indicatore per i cicli di sbrinamento completati."""

    def __init__(
        self,
        statistics: PhaseStatistics,
        device_info: DeviceInfo,
        description: SensorEntityDescription,
    ) -> None:
        super().__init__(statistics, device_info)
        self.entity_description = description
        self._attr_unique_id = f"{statistics.entry_id}_defrost_{description.key}"
        self._attr_name = f"{device_info['name']} {description.name}"

    @property
    def native_value(self) -> int | float | None:
        return getattr(self._statistics.defrost, self.entity_description.key)
