"""examples/play_planner runs as published, against a stub washer.

The stub stands in for the integration: it takes a set_program call, or
refuses it, and shows the result on the same entities a real washer has.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
import yaml
from homeassistant.core import (
    HomeAssistant,
    ServiceCall,
    ServiceResponse,
    SupportsResponse,
)
from homeassistant.helpers.template import Template
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util

EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "play_planner"
PLAY = "input_boolean.washer_plan_play"
PROGRAM = "input_select.washer_plan_program"
ARMED = "binary_sensor.wsi863_mobile_start"
STATUS = "sensor.wsi863_status"


class StubWasher:
    """Takes a plan and waits on its timer; with *refuse* its TwinDos is empty."""

    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass
        self.refuse = False
        self.calls: list[dict[str, Any]] = []
        hass.states.async_set(STATUS, "on")
        hass.states.async_set(ARMED, "off")
        hass.services.async_register(
            "miele_mobile_control", "set_program", self._set_program,
            supports_response=SupportsResponse.OPTIONAL,
        )

    async def _set_program(self, call: ServiceCall) -> ServiceResponse:
        self.calls.append(dict(call.data))
        assert call.return_response
        if self.refuse:
            return {"accepted": False, "reason": "twindos_empty", "message": "Refill TwinDos"}
        self.hass.states.async_set(STATUS, "waiting_to_start")
        return {"accepted": True, "reason": None, "message": None}


@pytest.fixture
async def washer(hass: HomeAssistant, freezer) -> StubWasher:
    await hass.config.async_set_time_zone("Europe/Amsterdam")
    freezer.move_to("2027-01-04 18:00:00+00:00")  # 19:00 local
    stub = StubWasher(hass)
    package = yaml.safe_load((EXAMPLE / "package.yaml").read_text())
    for domain in ("persistent_notification", *package):
        assert await async_setup_component(hass, domain, {domain: package.get(domain, {})})
    await _set_start(hass, "04:00:00")
    return stub


async def _set_start(hass: HomeAssistant, time: str) -> None:
    await hass.services.async_call(
        "input_datetime", "set_datetime",
        {"entity_id": "input_datetime.washer_plan_start", "time": time}, blocking=True,
    )
    await hass.async_block_till_done()


async def _pick(hass: HomeAssistant, option: str) -> None:
    await hass.services.async_call(
        "input_select", "select_option", {"entity_id": PROGRAM, "option": option},
        blocking=True,
    )
    await hass.async_block_till_done()


async def _play(hass: HomeAssistant) -> None:
    await hass.services.async_call("script", "washer_plan_play", blocking=True)
    await hass.async_block_till_done()


async def _arm(hass: HomeAssistant) -> None:
    hass.states.async_set(ARMED, "on")
    await hass.async_block_till_done()


def _card(hass: HomeAssistant) -> str:
    cards = yaml.safe_load((EXAMPLE / "dashboard.yaml").read_text())["cards"]
    content = next(c["content"] for c in cards if c["type"] == "markdown")
    return Template(content, hass).async_render(parse_result=False).strip()


async def test_play_sends_the_whole_plan_in_one_call(hass, washer) -> None:
    await _arm(hass)
    await _pick(hass, "Cottons 20")
    await _pick(hass, "Cottons 40 + Soak")
    assert washer.calls == []
    assert "Not on the washer yet" in _card(hass)

    await _play(hass)
    assert len(washer.calls) == 1
    call = washer.calls[0]
    assert (call["program"], call["temperature"]) == ("Cottons", 40)
    assert call["extras"] == ["soak"]
    assert call["optional_extras"] == ["extra_quiet", "gentle"]
    start = dt_util.parse_datetime(str(call["start_at"]))
    assert start == dt_util.parse_datetime("2027-01-05 04:00:00+01:00")
    assert "Scheduled" in _card(hass)
    assert hass.states.get(PLAY).state == "off"


async def test_arming_after_play_sends_it(hass, washer) -> None:
    await _play(hass)
    assert washer.calls == []
    assert "Arm Mobile Start" in _card(hass)
    await _arm(hass)
    assert len(washer.calls) == 1


async def test_a_changed_plan_needs_a_new_play(hass, washer) -> None:
    await _play(hass)
    await _pick(hass, "Cottons 20")
    await _arm(hass)
    assert washer.calls == []


async def test_a_daytime_start_asks_for_no_quiet_extras(hass, washer) -> None:
    await _arm(hass)
    await _set_start(hass, "13:00:00")
    await _play(hass)
    assert washer.calls[0]["optional_extras"] == []


async def test_a_refusal_is_reported_and_play_retries(hass, washer) -> None:
    from homeassistant.components.persistent_notification import (
        _async_get_or_create_notifications as notifications,
    )

    await _arm(hass)
    washer.refuse = True
    await _play(hass)
    assert "Refill TwinDos" in notifications(hass)["washer_plan"]["message"]
    assert "Not on the washer yet" in _card(hass)

    washer.refuse = False
    await _play(hass)
    assert len(washer.calls) == 2
    assert "washer_plan" not in notifications(hass)
    assert "Scheduled" in _card(hass)
