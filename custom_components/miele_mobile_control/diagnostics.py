"""Downloadable diagnostics: what the washer answers, without who owns it.

The raw objects are what a bug report needs, and what the tests use as
fixtures. The account, the fabrication number and every /State field not
listed here are left out.
"""

from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant

from .api import MieleApiError, MieleConnectionError
from .coordinator import MieleConfigEntry

STATE_FIELDS = (
    "Status",
    "RemoteEnable",
    "ProgramType",
    "ProgramID",
    "ProgramPhase",
    "RemainingTime",
    "StartTime",
    "ElapsedTime",
    "TargetTemperature",
    "SpinningSpeed",
    "SignalInfo",
    "SignalFailure",
    "SignalDoor",
)
# (unit, attribute, idx1, idx2): program context, program list, selection
LEAVES = ((2, 1574, 0, 1), (2, 1584, 1, 1), (2, 1577, 0, 0))


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: MieleConfigEntry
) -> dict[str, Any]:
    """The state and raw objects of every washer, read fresh."""
    coordinator = entry.runtime_data
    washers = []
    for washer in coordinator.data or []:
        leaves: dict[str, str | None] = {}
        for unit, attr, idx1, idx2 in LEAVES:
            try:
                raw = await coordinator.api.async_read_leaf(
                    washer.fab, unit, attr, idx1=idx1, idx2=idx2
                )
            except (MieleApiError, MieleConnectionError):
                raw = None
            leaves[f"{unit}_{attr}_{idx1}_{idx2}"] = raw.hex() if raw else None
        washers.append(
            {
                "model": washer.tech_type if washer.tech_type != washer.fab else None,
                "reachable": washer.reachable,
                "state": {k: washer.state[k] for k in STATE_FIELDS if k in washer.state},
                "leaves": leaves,
            }
        )
    return {"washers": washers}
