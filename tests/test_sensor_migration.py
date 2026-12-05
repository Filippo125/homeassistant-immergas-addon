"""Aggiornamento delle entità nelle configurazioni Audax esistenti."""

from types import SimpleNamespace
from unittest import IsolatedAsyncioTestCase
from unittest.mock import Mock, patch

from custom_components.modbus_sniffer import async_migrate_entry
from custom_components.modbus_sniffer.config_flow import ModbusSnifferOptionsFlowHandler
from custom_components.modbus_sniffer.const import (
    DEFAULT_DEVICE_TYPE,
    DEFAULT_SENSOR_TEMPLATES_BY_DEVICE,
)
from custom_components.modbus_sniffer.hub import ModbusSnifferHub
from custom_components.modbus_sniffer.sensor import async_setup_entry


class SensorMigrationTest(IsolatedAsyncioTestCase):
    def setUp(self):
        self.defaults = DEFAULT_SENSOR_TEMPLATES_BY_DEVICE[DEFAULT_DEVICE_TYPE]
        self.original = [
            sensor for sensor in self.defaults if sensor["register"] in {1, 3, 4, 5, 48, 63}
        ]
        self.hass = SimpleNamespace(data={}, config_entries=Mock())

    async def migrate(self, initial, options=None, version=8):
        entry = SimpleNamespace(
            data={"sensors": initial},
            options=options or {},
            version=version,
            minor_version=1,
            title="Audax",
            entry_id="audax",
        )
        self.assertTrue(await async_migrate_entry(self.hass, entry))
        update = self.hass.config_entries.async_update_entry
        for key, value in update.call_args.kwargs.items():
            setattr(entry, key, value)
        update.reset_mock()
        self.assertTrue(await async_migrate_entry(self.hass, entry))
        update.assert_not_called()
        return entry

    async def test_incomplete_profile_already_at_version_8_creates_all_entities(self):
        incomplete = self.original[:-1]
        entry = await self.migrate(incomplete, {"sensors": incomplete, "confirm_writes": True})
        add_entities = Mock()
        with patch.object(ModbusSnifferHub, "async_start"):
            await async_setup_entry(self.hass, entry, add_entities)

        entities = add_entities.call_args.args[0]
        self.assertEqual(len(entities), 70)
        self.assertEqual(
            {entity.extra_state_attributes["register"] for entity in entities},
            {f"0x{sensor['register']:04X}" for sensor in self.defaults},
        )

    async def test_options_keep_custom_sensors_and_previously_removed_registers(self):
        custom = {"register": 23, "name": "Compressore unità 11", "unit_id": 11}
        options = [sensor for sensor in self.original if sensor["register"] != 5] + [custom]
        entry = await self.migrate(self.original, {"sensors": options, "confirm_writes": True}, version=2)

        sensors = entry.options["sensors"]
        self.assertEqual(len(sensors), 69)
        self.assertEqual([sensor for sensor in sensors if sensor["register"] == 23], [custom])
        self.assertNotIn(5, {sensor["register"] for sensor in sensors})
        self.assertTrue(entry.options["confirm_writes"])

    async def test_empty_options_and_entries_without_defaults_keep_their_selection(self):
        cleared = await self.migrate(self.original, {"sensors": []})
        self.assertEqual(cleared.options["sensors"], [])
        custom = {"register": 23, "name": "Compressore"}
        manual = await self.migrate([], {"sensors": [custom]})
        self.assertEqual(manual.options["sensors"], [custom])

    async def test_options_can_add_missing_defaults_to_a_manual_installation(self):
        custom = {"register": 23, "name": "Compressore"}
        entry = await self.migrate([], {"sensors": [custom]})
        flow = ModbusSnifferOptionsFlowHandler(entry)
        flow.flow_id = "test"
        flow.handler = entry.entry_id
        flow.context = {}
        form = await flow.async_step_init()
        action = form["data_schema"]({"action": "add_defaults", "confirm_writes": True})
        result = await flow.async_step_init(action)

        self.assertEqual(len(result["data"]["sensors"]), 70)
        self.assertEqual(result["data"]["sensors"][0], custom)
        self.assertTrue(result["data"]["confirm_writes"])
