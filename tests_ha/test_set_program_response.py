"""set_program answers with its outcome when asked, and diagnostics carry the raw leaves."""

from __future__ import annotations

import copy
import json

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.miele_mobile_control import diagnostics
from custom_components.miele_mobile_control.const import DOMAIN
from custom_components.miele_mobile_control.dop2 import decode
from custom_components.miele_mobile_control.washer import parse_context

from conftest import FAB, LEAVES, FakeCloud

CALL = {"entity_id": "select.wsi863_program", "program": "Cottons"}


@pytest.fixture
async def entry(hass: HomeAssistant) -> MockConfigEntry:
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id="owner@example.invalid",
        data={"email": "owner@example.invalid", "password": "x", "country": "NL"},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


@pytest.fixture
def empty_twindos(monkeypatch, entry):
    """The washer's Cottons context as an empty TwinDos shows it."""
    fields = copy.deepcopy(decode(LEAVES["cottons_selected_2_1574_0_1"])[1])
    block = fields[3][1][15][1]
    for container in block[1][1]:
        container[1][1], container[3][1] = 0, 0
    block[5][1] = [3]

    async def context(self, fab):  # noqa: ANN001
        return parse_context(fields)

    monkeypatch.setattr(type(entry.runtime_data), "_async_read_parsed_context", context)


async def _call(hass: HomeAssistant, respond: bool = True, **data):
    return await hass.services.async_call(
        DOMAIN, "set_program", {**CALL, **data}, blocking=True, return_response=respond
    )


async def test_empty_twindos_is_an_answer(hass, empty_twindos) -> None:
    answer = await _call(hass, twindos="colours")
    assert (answer["accepted"], answer["reason"]) == (False, "twindos_empty")
    assert "Refill" in answer["message"]


async def test_without_a_response_a_refusal_still_raises(hass, empty_twindos) -> None:
    with pytest.raises(HomeAssistantError, match="Refill"):
        await _call(hass, respond=False, twindos="colours")


async def test_accepted(hass, entry) -> None:
    assert await _call(hass) == {"accepted": True, "reason": None, "message": None}


async def test_an_option_the_program_lacks_is_an_answer(hass, entry) -> None:
    answer = await _call(hass, temperature=33)
    assert (answer["accepted"], answer["reason"]) == (False, "not_offered")


async def test_not_armed_is_an_answer(hass, entry) -> None:
    FakeCloud.state = {"Status": 2, "RemoteEnable": [15, 0, 0], "ProgramID": 0}
    await entry.runtime_data.async_refresh()
    answer = await _call(hass)
    assert (answer["accepted"], answer["reason"]) == (False, "not_armed")


async def test_diagnostics_hold_the_leaves_and_nothing_personal(hass, entry) -> None:
    FakeCloud.state = {**FakeCloud.state, "ident": {"fabNumber": FAB}, "Status": 3}
    data = await diagnostics.async_get_config_entry_diagnostics(hass, entry)
    machine = data["washers"][0]
    assert machine["leaves"]["2_1574_0_1"] == LEAVES["cottons_selected_2_1574_0_1"].hex()
    assert machine["leaves"]["2_1577_0_0"] is None
    assert machine["state"]["Status"] == 3
    dump = json.dumps(data)
    assert FAB not in dump and "example.invalid" not in dump
