"""The LG air conditioner as a climate entity, driven by IR only.

IR is one-way: the state shown is the last one sent (assumed state), kept
across restarts. Using the physical remote makes it drift until the next
change from Home Assistant.
"""
from __future__ import annotations

import json

from homeassistant.components import mqtt
from homeassistant.components.climate import (
    ClimateEntity,
    ClimateEntityFeature,
    HVACMode,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import ATTR_TEMPERATURE, UnitOfTemperature
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.event import async_track_state_change_event
from homeassistant.helpers.restore_state import RestoreEntity

from . import lg_code as lg

MODES = {HVACMode.COOL: lg.MODE_COOL, HVACMode.DRY: lg.MODE_DRY, HVACMode.FAN_ONLY: lg.MODE_FAN, HVACMode.AUTO: lg.MODE_AUTO}
FANS = {"약": lg.FAN_LOW, "중": lg.FAN_MID, "강": lg.FAN_HIGH, "자동": lg.FAN_AUTO}
SWINGS = ["고정", "스윙"]
PRESET_NONE, PRESET_JET = "없음", "파워냉방"


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, add: AddEntitiesCallback) -> None:
    add([LgIrAc(entry)])


class LgIrAc(ClimateEntity, RestoreEntity):
    _attr_has_entity_name = True
    _attr_name = None
    _attr_assumed_state = True
    _attr_should_poll = False
    _attr_temperature_unit = UnitOfTemperature.CELSIUS
    _attr_target_temperature_step = 1
    _attr_min_temp = 18
    _attr_max_temp = 30
    _attr_hvac_modes = [HVACMode.OFF, *MODES]
    _attr_fan_modes = list(FANS)
    _attr_swing_modes = SWINGS
    _attr_swing_horizontal_modes = SWINGS
    _attr_preset_modes = [PRESET_NONE, PRESET_JET]
    _attr_supported_features = (
        ClimateEntityFeature.TARGET_TEMPERATURE
        | ClimateEntityFeature.FAN_MODE
        | ClimateEntityFeature.SWING_MODE
        | ClimateEntityFeature.SWING_HORIZONTAL_MODE
        | ClimateEntityFeature.PRESET_MODE
        | ClimateEntityFeature.TURN_ON
        | ClimateEntityFeature.TURN_OFF
    )

    def __init__(self, entry: ConfigEntry) -> None:
        self._topic = entry.data["topic"]
        self._sensor = entry.data.get("temperature_sensor")
        self._attr_unique_id = entry.entry_id
        self._attr_device_info = {"identifiers": {("lg_ir_ac", entry.entry_id)}, "name": "에어컨", "manufacturer": "LG"}
        self._attr_hvac_mode = HVACMode.OFF
        self._attr_target_temperature = 24
        self._attr_fan_mode = "중"
        self._attr_swing_mode = "고정"
        self._attr_swing_horizontal_mode = "고정"
        self._attr_preset_mode = PRESET_NONE
        self._last_mode = HVACMode.COOL

    async def async_added_to_hass(self) -> None:
        if (old := await self.async_get_last_state()) is not None:
            if old.state in self._attr_hvac_modes:
                self._attr_hvac_mode = HVACMode(old.state)
            a = old.attributes
            if isinstance(a.get(ATTR_TEMPERATURE), (int, float)):
                self._attr_target_temperature = int(a[ATTR_TEMPERATURE])
            if a.get("fan_mode") in FANS:
                self._attr_fan_mode = a["fan_mode"]
            if a.get("swing_mode") in SWINGS:
                self._attr_swing_mode = a["swing_mode"]
            if a.get("swing_horizontal_mode") in SWINGS:
                self._attr_swing_horizontal_mode = a["swing_horizontal_mode"]
            if a.get("preset_mode") == PRESET_JET and self._attr_hvac_mode == HVACMode.COOL:
                self._attr_preset_mode = PRESET_JET
            if a.get("last_mode") in MODES:
                self._last_mode = HVACMode(a["last_mode"])
        if self._sensor:
            self.async_on_remove(async_track_state_change_event(self.hass, [self._sensor], self._on_sensor))
            self._read_sensor()

    @callback
    def _on_sensor(self, _event: Event) -> None:
        self._read_sensor()
        self.async_write_ha_state()

    def _read_sensor(self) -> None:
        state = self.hass.states.get(self._sensor)
        try:
            self._attr_current_temperature = float(state.state) if state else None
        except ValueError:
            self._attr_current_temperature = None

    @property
    def extra_state_attributes(self) -> dict:
        return {"last_mode": self._last_mode}

    async def _send(self, code: int) -> None:
        await mqtt.async_publish(self.hass, self._topic, json.dumps({"ir_code_to_send": lg.tuya(code)}))

    async def _send_state(self, turning_on: bool) -> None:
        self._attr_preset_mode = PRESET_NONE
        mode = self._attr_hvac_mode
        temp = lg.AUTO_TEMP if mode == HVACMode.AUTO else self._attr_target_temperature
        await self._send(lg.state_code(turning_on, MODES[mode], temp, FANS[self._attr_fan_mode]))

    async def async_set_hvac_mode(self, hvac_mode: HVACMode) -> None:
        was_on = self._attr_hvac_mode != HVACMode.OFF
        if hvac_mode == HVACMode.OFF:
            if was_on:
                await self._send(lg.OFF)
            self._attr_hvac_mode = HVACMode.OFF
            self._attr_preset_mode = PRESET_NONE
        else:
            self._attr_hvac_mode = self._last_mode = hvac_mode
            await self._send_state(turning_on=not was_on)
            if not was_on and self._attr_swing_mode == "스윙":
                await self._send(lg.SWING_ON)
            if not was_on and self._attr_swing_horizontal_mode == "스윙":
                await self._send(lg.SWING_H_ON)
        self.async_write_ha_state()

    async def async_turn_on(self) -> None:
        await self.async_set_hvac_mode(self._last_mode)

    async def async_turn_off(self) -> None:
        await self.async_set_hvac_mode(HVACMode.OFF)

    async def async_set_temperature(self, **kwargs) -> None:
        if (temp := kwargs.get(ATTR_TEMPERATURE)) is not None:
            self._attr_target_temperature = max(self._attr_min_temp, min(self._attr_max_temp, int(round(temp))))
        if (mode := kwargs.get("hvac_mode")) is not None:
            await self.async_set_hvac_mode(mode)
            return
        if self._attr_hvac_mode != HVACMode.OFF:
            await self._send_state(turning_on=False)
        self.async_write_ha_state()

    async def async_set_fan_mode(self, fan_mode: str) -> None:
        self._attr_fan_mode = fan_mode
        if self._attr_hvac_mode != HVACMode.OFF:
            await self._send_state(turning_on=False)
        self.async_write_ha_state()

    async def async_set_swing_mode(self, swing_mode: str) -> None:
        self._attr_swing_mode = swing_mode
        if self._attr_hvac_mode != HVACMode.OFF:
            await self._send(lg.SWING_ON if swing_mode == "스윙" else lg.SWING_OFF)
        self.async_write_ha_state()

    async def async_set_swing_horizontal_mode(self, swing_horizontal_mode: str) -> None:
        self._attr_swing_horizontal_mode = swing_horizontal_mode
        if self._attr_hvac_mode != HVACMode.OFF:
            await self._send(lg.SWING_H_ON if swing_horizontal_mode == "스윙" else lg.SWING_H_OFF)
        self.async_write_ha_state()

    async def async_set_preset_mode(self, preset_mode: str) -> None:
        """파워냉방 is a cooling boost: switches to cool first if needed."""
        if preset_mode == PRESET_JET:
            if self._attr_hvac_mode != HVACMode.COOL:
                await self.async_set_hvac_mode(HVACMode.COOL)
            await self._send(lg.JET)
            self._attr_preset_mode = PRESET_JET
        elif self._attr_preset_mode == PRESET_JET and self._attr_hvac_mode != HVACMode.OFF:
            await self._send_state(turning_on=False)  # back to normal cooling
        self._attr_preset_mode = preset_mode if self._attr_hvac_mode != HVACMode.OFF else PRESET_NONE
        self.async_write_ha_state()
