"""Verifica i contatori Audax con il config flow e gli stati di Home Assistant."""

from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import IsolatedAsyncioTestCase
from unittest.mock import patch

import yaml
from homeassistant import bootstrap, config_entries, core, loader
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.template import Template
from homeassistant.util import dt as dt_util

from custom_components.modbus_sniffer import phase_statistics
from custom_components.modbus_sniffer.const import DATA_HUB, DOMAIN
from custom_components.modbus_sniffer.hub import ModbusSnifferHub
from custom_components.modbus_sniffer.parser import compute_crc


def frame(payload: str) -> bytes:
    data = bytes.fromhex(payload)
    return data + compute_crc(data).to_bytes(2, "little")


class PhaseStatisticsTest(IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        directory = self.enterContext(TemporaryDirectory())
        Path(directory, "custom_components").symlink_to(
            Path(__file__).resolve().parents[1] / "custom_components"
        )
        self.addCleanup(dt_util.set_default_time_zone, dt_util.DEFAULT_TIME_ZONE)
        self.hass = core.HomeAssistant(directory)
        self.addAsyncCleanup(self.hass.async_stop)
        await self.hass.config.async_set_time_zone("Europe/Rome")
        loader.async_setup(self.hass)
        self.hass.config_entries = config_entries.ConfigEntries(self.hass, {})
        await loader.async_get_custom_components(self.hass)
        await bootstrap.async_load_base_functionality(self.hass)
        self.enterContext(patch.object(ModbusSnifferHub, "async_start"))
        self.now = datetime(2026, 12, 4, 22, 59, tzinfo=UTC)
        clock = self.enterContext(patch.object(phase_statistics, "dt_util", wraps=dt_util))
        clock.utcnow.side_effect = lambda: self.now
        self.power("2000", "W")

    def power(self, value, unit):
        self.hass.states.async_set("sensor.audax_power", value, {"unit_of_measurement": unit})

    def advance(self, seconds):
        self.now += timedelta(seconds=seconds)

    def read_phase(self, phase):
        hub = next(iter(self.hass.data[DOMAIN][DATA_HUB].values()))
        exchange = frame("0B 03 00 3F 00 01") + frame(f"0B 03 02 00 {phase:02x}")
        hub.handle_datagram(exchange, ("gateway", 7777))

    def state(self, entry, phase, metric, period):
        return float(self.entity_state(entry, f"phase_{phase}_{metric}_{period}"))

    def entity_state(self, entry, suffix):
        entity_id = er.async_get(self.hass).async_get_entity_id(
            "sensor", DOMAIN, f"{entry.entry_id}_{suffix}"
        )
        return self.hass.states.get(entity_id).state

    def card_template(self):
        card_path = Path(__file__).resolve().parents[1] / "example/card_audax_consumi.yaml"
        card = yaml.safe_load(card_path.read_text())
        return Template(card["content"], self.hass)

    async def create_entry(self):
        flow = self.hass.config_entries.flow
        form = await flow.async_init(DOMAIN, context={"source": "user"})
        result = await flow.async_configure(
            form["flow_id"],
            {"name": "Audax", "include_defaults": False, "power_sensor": "sensor.audax_power"},
        )
        self.assertEqual(result["type"], "create_entry")
        await self.hass.async_block_till_done()
        entry = result["result"]
        self.assertEqual(entry.state, config_entries.ConfigEntryState.LOADED)
        return entry

    async def test_phase_transition_at_midnight_and_reload(self):
        entry = await self.create_entry()
        entities = er.async_entries_for_config_entry(er.async_get(self.hass), entry.entry_id)
        self.assertEqual(len(entities), 23)

        self.read_phase(2)
        self.advance(30)
        self.read_phase(7)
        self.advance(15)
        self.power("1", "kW")
        await self.hass.async_block_till_done()
        self.advance(30)
        entry.runtime_data.statistics._async_refresh(self.now)

        self.assertAlmostEqual(self.state(entry, 2, "energy", "total"), 60 / 3600)
        self.assertEqual(self.state(entry, 2, "duration", "daily"), 0)
        self.assertAlmostEqual(self.state(entry, 7, "energy", "total"), 60 / 3600)
        self.assertAlmostEqual(self.state(entry, 7, "energy", "daily"), 15 / 3600)
        self.assertAlmostEqual(self.state(entry, 7, "duration", "total"), 45 / 3600)
        self.assertAlmostEqual(self.state(entry, 7, "duration", "daily"), 15 / 3600)
        self.assertEqual(self.entity_state(entry, "defrost_cycles_today"), "0")

        self.read_phase(2)
        self.assertEqual(self.entity_state(entry, "defrost_cycles_today"), "1")
        self.assertAlmostEqual(float(self.entity_state(entry, "defrost_average_minutes_today")), 0.75)
        self.assertAlmostEqual(float(self.entity_state(entry, "defrost_last_energy_kwh")), 60 / 3600)

        rendered = self.card_template().async_render()
        self.assertIn("\n\n### Sbrinamenti\n", rendered)
        self.assertIn("**Cicli completati oggi** 1", rendered)
        self.assertIn("**Consumo ultimo ciclo** 0.017 kWh", rendered)
        self.assertIn("**Quota dei consumi di oggi** 100,0%", rendered)

        self.assertTrue(await self.hass.config_entries.async_unload(entry.entry_id))
        self.assertEqual(self.hass.data[DOMAIN][DATA_HUB], {})
        self.advance(120)
        self.assertTrue(await self.hass.config_entries.async_setup(entry.entry_id))
        await self.hass.async_block_till_done()
        entry.runtime_data.statistics._async_refresh(self.now)
        self.assertAlmostEqual(self.state(entry, 7, "duration", "daily"), 15 / 3600)
        self.assertAlmostEqual(self.state(entry, 7, "energy", "total"), 60 / 3600)
        self.assertEqual(self.entity_state(entry, "defrost_cycles_today"), "1")
        self.assertAlmostEqual(float(self.entity_state(entry, "defrost_last_energy_kwh")), 60 / 3600)

        self.advance(24 * 3600)
        entry.runtime_data.statistics._async_refresh(self.now)
        self.assertEqual(self.entity_state(entry, "defrost_cycles_today"), "0")
        self.assertEqual(self.entity_state(entry, "defrost_average_minutes_today"), "unknown")
        self.assertAlmostEqual(float(self.entity_state(entry, "defrost_last_energy_kwh")), 60 / 3600)

    async def test_card_defrost_share_includes_off_and_requires_all_daily_counters(self):
        self.advance(120)
        entry = await self.create_entry()
        card = self.card_template()
        label = "**Quota dei consumi di oggi**"
        self.assertIn(f"{label} —", card.async_render())

        self.read_phase(2)
        self.advance(40)
        self.read_phase(7)
        self.assertIn(f"{label} 0,0%", card.async_render())
        self.advance(5)
        self.read_phase(21)
        self.advance(5)
        self.read_phase(2)
        self.assertIn(f"{label} 10,0%", card.async_render())

        off_sensor = er.async_get(self.hass).async_get_entity_id(
            "sensor", DOMAIN, f"{entry.entry_id}_phase_21_energy_daily"
        )
        watt_hours = self.state(entry, 21, "energy", "daily") * 1000
        self.hass.states.async_set(off_sensor, str(watt_hours), {"unit_of_measurement": "Wh"})
        self.assertIn(f"{label} 10,0%", card.async_render())
        self.hass.states.async_set(off_sensor, "unavailable", {"unit_of_measurement": "Wh"})
        self.assertIn(f"{label} —", card.async_render())

    async def test_only_complete_defrost_cycles_count_and_missing_power_is_unknown(self):
        self.advance(120)
        entry = await self.create_entry()

        self.read_phase(7)
        self.advance(10)
        self.read_phase(2)
        self.assertEqual(self.entity_state(entry, "defrost_cycles_today"), "0")

        self.read_phase(7)
        self.advance(30)
        self.read_phase(2)
        self.assertAlmostEqual(float(self.entity_state(entry, "defrost_last_energy_kwh")), 60 / 3600)

        self.read_phase(7)
        self.advance(20)
        self.power("unavailable", "W")
        await self.hass.async_block_till_done()
        self.advance(40)
        self.read_phase(2)
        self.assertEqual(self.entity_state(entry, "defrost_cycles_today"), "2")
        self.assertAlmostEqual(float(self.entity_state(entry, "defrost_average_minutes_today")), 0.75)
        self.assertEqual(self.entity_state(entry, "defrost_last_energy_kwh"), "unknown")

        self.read_phase(7)
        self.advance(61)
        self.read_phase(7)
        self.advance(10)
        self.read_phase(2)
        self.assertEqual(self.entity_state(entry, "defrost_cycles_today"), "2")

    async def test_meter_unavailable_and_bus_timeout_then_disable_in_options(self):
        entry = await self.create_entry()
        self.read_phase(7)
        self.advance(20)
        self.power("unavailable", "W")
        await self.hass.async_block_till_done()
        self.advance(100)
        entry.runtime_data.statistics._async_refresh(self.now)

        self.assertAlmostEqual(self.state(entry, 7, "duration", "total"), 60 / 3600)
        self.assertAlmostEqual(self.state(entry, 7, "energy", "total"), 40 / 3600)

        flow = self.hass.config_entries.options
        form = await flow.async_init(entry.entry_id)
        field = next(field for field in form["data_schema"].schema if field.schema == "power_sensor")
        self.assertEqual(field.description["suggested_value"], "sensor.audax_power")
        result = await flow.async_configure(form["flow_id"], {"action": "finish"})
        self.assertEqual(result["type"], "create_entry")
        await self.hass.async_block_till_done()
        self.assertIsNone(entry.options["power_sensor"])
        self.assertFalse(hasattr(entry, "runtime_data"))
        self.assertEqual(self.hass.data[DOMAIN][DATA_HUB], {})
