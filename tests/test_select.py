# tests/test_select.py
from asyncio import Lock
from dataclasses import replace
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from homeassistant.exceptions import HomeAssistantError
from custom_components.pecron_local.transport.base import TransportError
from custom_components.pecron_local.select import PecronSelect, SELECT_DESCRIPTIONS


def test_select_descriptions_include_ac_charging_power():
    keys = [s.key for s in SELECT_DESCRIPTIONS]
    assert "ac_charging_power_ios" in keys


def test_select_descriptions_include_brightness():
    keys = [s.key for s in SELECT_DESCRIPTIONS]
    assert "machine_screen_light_as" in keys


@pytest.mark.parametrize("write_error", [None, TransportError("reply lost")])
async def test_charging_select_confirms_delayed_readback(write_error):
    transport = SimpleNamespace(write=AsyncMock(side_effect=write_error))
    coordinator = SimpleNamespace(
        active_transport=transport,
        write_lock=Lock(),
        last_update_success=True,
        data={"ac_charging_power_ios": 0},
    )

    async def refresh():
        if coordinator.async_refresh.await_count == 2:
            coordinator.data["ac_charging_power_ios"] = 1

    coordinator.async_refresh = AsyncMock(side_effect=refresh)
    charging = next(desc for desc in SELECT_DESCRIPTIONS if desc.key == "ac_charging_power_ios")
    desc = replace(charging, data_point_id=89, values=(0, 1), options=["0%", "20%"])
    entity = PecronSelect(coordinator, "entry", desc)

    await entity.async_select_option("20%")

    transport.write.assert_awaited_once_with(89, 1, "INT")
    assert coordinator.async_refresh.await_count == 2
    assert entity.current_option == "20%"


async def test_charging_select_rejects_unconfirmed_readback():
    transport = SimpleNamespace(write=AsyncMock())
    coordinator = SimpleNamespace(
        active_transport=transport,
        write_lock=Lock(),
        last_update_success=False,
        data={"ac_charging_power_ios": 1},
        async_refresh=AsyncMock(),
    )
    charging = next(desc for desc in SELECT_DESCRIPTIONS if desc.key == "ac_charging_power_ios")
    desc = replace(charging, data_point_id=89, values=(0, 1), options=["0%", "20%"])
    entity = PecronSelect(coordinator, "entry", desc)

    with pytest.raises(HomeAssistantError, match="did not confirm"):
        await entity.async_select_option("20%")
