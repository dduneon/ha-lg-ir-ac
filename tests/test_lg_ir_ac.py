import json
import sys
from pathlib import Path

import pytest
from homeassistant.components.climate import HVACMode
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.lg_ir_ac import lg_code as lg

sys.path.insert(0, str(Path(__file__).parent.parent / "tools"))
import lg as reference  # noqa: E402
import tuya  # noqa: E402

# Codes the real remote sent on 2026-12-14, as learned by the blaster.
LEARNED = {
    "CaEiQBAEAhsGBALgAwHgCw/gBxPgFwHAL8AHCwQCBAIEAgQCGwYEAg==": "off",
    "CZciThADAhoGAwLgAwHgBw/gHwFAN0AD4A8BBxoGAwIaBgMC": (True, 0, 18, 0),
    "CYgiIxAEAhsGBALgAwHgBw/gBwHgCx/gCxPAAUAbCxsGBAIEAgQCBAIEAg==": (False, 0, 19, 0),
    "Cc8iIRAFAhIGBQLgAwHgBw/gBwHAH0AHQAPAAeALC+AIEwICBQI=": (False, 3, 17, 5),
    "CZIiGRAFAhMGBQLgAwHgBw/gBwHgAx9AC0ADwAHgAwvgBwEHEwYFAgUCBQI=": (False, 1, 24, 0),
    "CdAiKhAEAhgGBALgAwHgBw/gBwHAH8AHwAFAD0ADQAHAB+AHAQMYBgQC": (False, 2, 18, 4),
    "Ca0iQBABAiQGAQLgAwHgBw/gBwHAH8AHwAFAD0ADQAHgBwcLNgIBAiQGAQIBAgEC": (False, 2, 18, 5),
    "CZwiLBAEAhYGBALgAwHgBw/gBwHAH8AHwAFAD0AD4AcBQBMLFgYEAgQCBAIWBgQC": (False, 2, 18, 0),
    "CZQiJhAFAhYGBQLgAwHgBw/gBwHAH8AHwAFAD0ADwAHAC0AHCxYGBQIWBgUCFgYFAg==": (False, 2, 18, 2),
    "CbwiFhAEAhkGBALgAwHgBw/gAwHgAxtAC0AD4AMBwA/AB0AB4AQLAgYEAg==": "swing",
    "CZciThAEAhAGBALgAwHgBw/gAwHgExsCNwIEYAHgByPgAw8DEAYEAg==": "jet",
    "CaAiFBAEAhkGBALgAwHgBw/gAwHgAxtAC0AD4AMBwA9AB0ADQAHgAwcDGQYEAg==": "h_on",
    "CIYiIhACAiIGAuAEAOAHD+ADAOADG0ALQAPgAwDAD0AH4AcDBwICAgICAgIC": "h_off",
}


def code_of(tuya_code: str) -> int:
    variant, code = reference.parse(tuya.decode(tuya_code))
    assert variant == "lg"
    return code


def test_generated_codes_match_the_remote():
    for learned, fields in LEARNED.items():
        expected = code_of(learned)
        if fields == "off":
            assert lg.OFF == expected
        elif fields == "h_on":
            assert lg.SWING_H_ON == expected
        elif fields == "h_off":
            assert lg.SWING_H_OFF == expected
        elif fields == "jet":
            assert lg.JET == expected
        elif fields == "swing":
            assert lg.SWING_ON == expected
        else:
            assert lg.state_code(*fields) == expected, fields
        # What we transmit decodes back to the same 28 bits.
        assert code_of(lg.tuya(expected)) == expected


def test_pulses_close_to_learned_timing():
    learned = tuya.decode(next(iter(LEARNED)))
    ours = lg.pulses(lg.OFF)
    assert len(ours) == len(learned)
    for a, b in zip(ours, learned):
        assert abs(a - b) < max(250, b * 0.12)


async def setup(hass, mqtt_mock):
    hass.states.async_set("sensor.room", "26.5", {"device_class": "temperature"})
    entry = MockConfigEntry(domain="lg_ir_ac", data={"topic": "zigbee2mqtt/ir_1/set", "temperature_sensor": "sensor.room"})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return next(s.entity_id for s in hass.states.async_all("climate"))


def sent(mqtt_mock):
    codes = [code_of(json.loads(c.args[1])["ir_code_to_send"]) for c in mqtt_mock.async_publish.call_args_list]
    mqtt_mock.async_publish.reset_mock()
    return codes


@pytest.mark.parametrize("expected_lingering_timers", [True])
async def test_on_change_off(hass, mqtt_mock):
    ac = await setup(hass, mqtt_mock)
    state = hass.states.get(ac)
    assert state.state == "off" and state.attributes["current_temperature"] == 26.5

    await hass.services.async_call("climate", "set_hvac_mode", {"entity_id": ac, "hvac_mode": "cool"}, blocking=True)
    assert sent(mqtt_mock) == [lg.state_code(True, 0, 24, 2)]  # power-on frame

    await hass.services.async_call("climate", "set_temperature", {"entity_id": ac, "temperature": 20}, blocking=True)
    await hass.services.async_call("climate", "set_fan_mode", {"entity_id": ac, "fan_mode": "강"}, blocking=True)
    assert sent(mqtt_mock) == [lg.state_code(False, 0, 20, 2), lg.state_code(False, 0, 20, 4)]

    await hass.services.async_call("climate", "set_swing_mode", {"entity_id": ac, "swing_mode": "스윙"}, blocking=True)
    await hass.services.async_call("climate", "set_hvac_mode", {"entity_id": ac, "hvac_mode": "auto"}, blocking=True)
    assert sent(mqtt_mock) == [lg.SWING_ON, lg.state_code(False, 3, 17, 4)]

    await hass.services.async_call("climate", "turn_off", {"entity_id": ac}, blocking=True)
    assert sent(mqtt_mock) == [lg.OFF]
    # Changes while off are remembered, not sent.
    await hass.services.async_call("climate", "set_temperature", {"entity_id": ac, "temperature": 26}, blocking=True)
    assert sent(mqtt_mock) == []

    await hass.services.async_call("climate", "turn_on", {"entity_id": ac}, blocking=True)
    assert sent(mqtt_mock) == [lg.state_code(True, 3, 17, 4), lg.SWING_ON]
    state = hass.states.get(ac)
    assert state.state == HVACMode.AUTO and state.attributes["temperature"] == 26


@pytest.mark.parametrize("expected_lingering_timers", [True])
async def test_power_cooling(hass, mqtt_mock):
    ac = await setup(hass, mqtt_mock)
    # From off: switch on in cool, then boost.
    await hass.services.async_call("climate", "set_preset_mode", {"entity_id": ac, "preset_mode": "파워냉방"}, blocking=True)
    assert sent(mqtt_mock) == [lg.state_code(True, 0, 24, 2), lg.JET]
    state = hass.states.get(ac)
    assert state.state == "cool" and state.attributes["preset_mode"] == "파워냉방"
    # A temperature change goes back to normal cooling.
    await hass.services.async_call("climate", "set_temperature", {"entity_id": ac, "temperature": 22}, blocking=True)
    assert sent(mqtt_mock) == [lg.state_code(False, 0, 22, 2)]
    assert hass.states.get(ac).attributes["preset_mode"] == "없음"
    # Boost again from dry: cool first; then cancel explicitly.
    await hass.services.async_call("climate", "set_hvac_mode", {"entity_id": ac, "hvac_mode": "dry"}, blocking=True)
    sent(mqtt_mock)
    await hass.services.async_call("climate", "set_preset_mode", {"entity_id": ac, "preset_mode": "파워냉방"}, blocking=True)
    assert sent(mqtt_mock) == [lg.state_code(False, 0, 22, 2), lg.JET]
    await hass.services.async_call("climate", "set_preset_mode", {"entity_id": ac, "preset_mode": "없음"}, blocking=True)
    assert sent(mqtt_mock) == [lg.state_code(False, 0, 22, 2)]
    await hass.services.async_call("climate", "turn_off", {"entity_id": ac}, blocking=True)
    assert sent(mqtt_mock) == [lg.OFF] and hass.states.get(ac).attributes["preset_mode"] == "없음"


@pytest.mark.parametrize("expected_lingering_timers", [True])
async def test_horizontal_swing(hass, mqtt_mock):
    ac = await setup(hass, mqtt_mock)
    # Remembered while off, sent with power-on.
    await hass.services.async_call("climate", "set_swing_horizontal_mode", {"entity_id": ac, "swing_horizontal_mode": "스윙"}, blocking=True)
    assert sent(mqtt_mock) == []
    await hass.services.async_call("climate", "set_hvac_mode", {"entity_id": ac, "hvac_mode": "cool"}, blocking=True)
    assert sent(mqtt_mock) == [lg.state_code(True, 0, 24, 2), lg.SWING_H_ON]
    await hass.services.async_call("climate", "set_swing_horizontal_mode", {"entity_id": ac, "swing_horizontal_mode": "고정"}, blocking=True)
    assert sent(mqtt_mock) == [lg.SWING_H_OFF]
    assert hass.states.get(ac).attributes["swing_horizontal_mode"] == "고정"
