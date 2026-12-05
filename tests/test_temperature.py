"""Decodifica delle letture Audax prima di scala e offset."""

from unittest import TestCase
from unittest.mock import patch

from custom_components.modbus_sniffer.const import DEFAULT_DEVICE_TYPE
from custom_components.modbus_sniffer.sensor import ModbusSnifferSensor, SENSOR_SCHEMA


class TemperatureTest(TestCase):
    def sensor(self, register, **options):
        config = SENSOR_SCHEMA({"name": "Test", "register": register, **options})
        return ModbusSnifferSensor(
            None, None, ("udp", "localhost", 7777), {}, config,
            device_type=DEFAULT_DEVICE_TYPE, confirm_writes=False,
        )

    @patch.object(ModbusSnifferSensor, "async_write_ha_state")
    def test_outdoor_samples(self, _write):
        sensor = self.sensor(1, device_class="temperature", scale=0.1, precision=1)
        for raw, expected in [(0xFFEC, -2.0), (0xFFF6, -1.0), (0xFFFB, -0.5), (0, 0), (35, 3.5)]:
            with self.subTest(raw=raw):
                sensor._handle_register_update(11, 1, raw)
                self.assertEqual(sensor.native_value, expected)
                self.assertEqual(sensor.extra_state_attributes["raw_value"], raw)

    @patch.object(ModbusSnifferSensor, "async_write_ha_state")
    def test_yaml_unit_and_offset(self, _write):
        sensor = self.sensor(1, unit_of_measurement="°C", scale=0.1, offset=0.5)
        sensor._apply_new_value(0xFFF6)
        self.assertEqual(sensor.native_value, -0.5)

    @patch.object(ModbusSnifferSensor, "async_write_ha_state")
    def test_raw_register_and_state_map(self, _write):
        sensor = self.sensor(1)
        sensor._apply_new_value(0xFFF6)
        self.assertEqual(sensor.native_value, 65526)
        mapped = self.sensor(1, device_class="temperature", state_map={65535: "assente"})
        mapped._apply_new_value(65535)
        self.assertEqual(mapped.native_value, "assente")
