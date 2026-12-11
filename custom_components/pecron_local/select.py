# custom_components/pecron_local/select.py
from __future__ import annotations
from dataclasses import dataclass, replace

from homeassistant.components.select import SelectEntity, SelectEntityDescription
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import (
    AC_CHARGING_POWER_OPTIONS,
    AC_FREQUENCY_OPTIONS,
    AC_VOLTAGE_OPTIONS,
    AUTO_OFF_OPTIONS,
    DOMAIN,
    MODEL_P11Y11,
    P11Y11_AC_CHARGING_PERCENTAGES,
    P11Y11_AC_CHARGING_POINT,
    SCREEN_BRIGHTNESS_OPTIONS,
    STANDBY_TIMEOUT_OPTIONS,
)
from .coordinator import PecronCoordinator
from .entity import PecronEntity
from .sensor import _get_field
from .transport.base import TransportError


@dataclass(frozen=True, kw_only=True)
class PecronSelectDescription(SelectEntityDescription):
    key: str
    data_point_id: int
    options: list[str]
    values: tuple[int, ...] | None = None


SELECT_DESCRIPTIONS: list[PecronSelectDescription] = [
    PecronSelectDescription(key="ac_charging_power_ios", name="AC Charging Power", data_point_id=50, options=AC_CHARGING_POWER_OPTIONS),
    PecronSelectDescription(key="machine_screen_light_as", name="Screen Brightness", data_point_id=45, options=SCREEN_BRIGHTNESS_OPTIONS),
    PecronSelectDescription(key="device_standy_times_as", name="Standby Timeout", data_point_id=51, options=STANDBY_TIMEOUT_OPTIONS),
    PecronSelectDescription(key="ac_output_voltage_io", name="AC Output Voltage", data_point_id=32, options=AC_VOLTAGE_OPTIONS),
    PecronSelectDescription(key="ac_output_frequency_io", name="AC Output Frequency", data_point_id=33, options=AC_FREQUENCY_OPTIONS),
    PecronSelectDescription(key="noastime_io", name="Auto-Off Time", data_point_id=34, options=AUTO_OFF_OPTIONS),
]


class PecronSelect(PecronEntity, SelectEntity):
    entity_description: PecronSelectDescription

    def __init__(self, coordinator: PecronCoordinator, entry_id: str, description: PecronSelectDescription) -> None:
        super().__init__(coordinator, entry_id, description.key)
        self.entity_description = description
        self._attr_options = description.options

    @property
    def current_option(self) -> str | None:
        if not self.coordinator.data:
            return None
        val = _get_field(self.coordinator.data, [(self.entity_description.key,)])
        if val is None:
            return None
        if self.entity_description.values is not None:
            if val in self.entity_description.values:
                return self.options[self.entity_description.values.index(val)]
            return None
        try:
            idx = int(val)
            return self.entity_description.options[idx]
        except (IndexError, TypeError, ValueError):
            return None

    async def async_select_option(self, option: str) -> None:
        try:
            idx = self.entity_description.options.index(option)
        except ValueError:
            return
        transport = self.coordinator.active_transport
        values = self.entity_description.values
        if transport is None:
            if values is not None:
                raise HomeAssistantError("Pecron transport is unavailable")
            return
        try:
            await transport.write(
                self.entity_description.data_point_id,
                idx if values is None else values[idx],
                "ENUM" if values is None else "INT",
            )
        except TransportError as exc:
            if values is not None:
                raise HomeAssistantError(f"Pecron write failed: {exc}") from exc
        await self.coordinator.async_request_refresh()
        if values is not None and self.current_option != option:
            raise HomeAssistantError(f"Pecron did not confirm AC charging power {option}")


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    coordinator: PecronCoordinator = hass.data[DOMAIN][entry.entry_id]
    descriptions = SELECT_DESCRIPTIONS
    if entry.data.get("product_key") == MODEL_P11Y11:
        descriptions = [
            replace(
                desc,
                data_point_id=P11Y11_AC_CHARGING_POINT,
                options=[f"{power}%" for power in P11Y11_AC_CHARGING_PERCENTAGES.values()],
                values=tuple(P11Y11_AC_CHARGING_PERCENTAGES),
            )
            if desc.key == "ac_charging_power_ios"
            else desc
            for desc in descriptions
        ]
    async_add_entities([
        PecronSelect(coordinator, entry.entry_id, desc)
        for desc in descriptions
    ])
