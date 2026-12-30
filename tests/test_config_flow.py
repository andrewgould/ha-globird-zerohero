"""Config flow / options flow tests using the real HA test harness."""

from homeassistant import config_entries
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.globird_zerohero.const import (
    CONF_ENABLE_ZH,
    CONF_ENABLE_ZL,
    CONF_ENABLE_ZWS,
    CONF_EXPORT_WINDOWS,
    CONF_IMPORT_WINDOWS,
    CONF_SUPPLY_CHARGE_C,
    CONF_ZL_ENTITY,
    CONF_ZL_MODE,
    DEFAULT_IMPORT_WINDOWS,
    DOMAIN,
)

from .frontend import submit

USER_INPUT = {
    "plan_label": "Jemena ZEROHERO Flexible Rate",
    "daily_supply_charge_cents": 113.3,
    "enable_zerohero": False,
    "enable_zws": False,
    "enable_zerolimits": False,
}

ALL_EXTRAS = {"enable_zerohero": True, "enable_zws": True, "enable_zerolimits": True}

ZH_INPUT = {
    "zerohero_threshold_kwh_per_hour": 0.03,
    "zerohero_window_start": "15:00",
    "zerohero_window_end": "21:00",
    "zerohero_credit_amount_cents": 100.0,
    "zerohero_import_entity": "sensor.grid_import_power",
}

ZWS_INPUT = {
    "zws_rate_cents": 15.0,
    "zws_cap_kwh": 10.0,
    "zws_window_start": "15:00",
    "zws_window_end": "21:00",
    "zws_export_entity": "sensor.solar_export_energy",
}

ZL_INPUT = {
    "zerolimits_export_rate_cents": 100.0,
    "zerolimits_import_surcharge_cents": 5.0,
    "zerolimits_mode": "internal",
}


async def test_happy_path_without_globird_extras(hass):
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert result["type"] == FlowResultType.FORM
    assert result["step_id"] == "user"

    result = await hass.config_entries.flow.async_configure(result["flow_id"], USER_INPUT)
    assert result["step_id"] == "import_schedule"

    result = await hass.config_entries.flow.async_configure(result["flow_id"], submit(result))
    assert result["step_id"] == "export_schedule"

    result = await hass.config_entries.flow.async_configure(result["flow_id"], submit(result))
    assert result["type"] == FlowResultType.CREATE_ENTRY
    assert result["data"][CONF_SUPPLY_CHARGE_C] == 113.3
    assert result["data"][CONF_IMPORT_WINDOWS]
    assert result["data"][CONF_EXPORT_WINDOWS]
    assert result["data"][CONF_ENABLE_ZH] is False
    assert result["data"][CONF_ENABLE_ZWS] is False
    assert result["data"][CONF_ENABLE_ZL] is False


async def test_happy_path_with_all_globird_extras(hass):
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {**USER_INPUT, **ALL_EXTRAS}
    )
    assert result["step_id"] == "import_schedule"

    result = await hass.config_entries.flow.async_configure(result["flow_id"], submit(result))
    assert result["step_id"] == "export_schedule"

    result = await hass.config_entries.flow.async_configure(result["flow_id"], submit(result))
    assert result["step_id"] == "zerohero"

    result = await hass.config_entries.flow.async_configure(result["flow_id"], ZH_INPUT)
    assert result["step_id"] == "zerowastedsolar"

    result = await hass.config_entries.flow.async_configure(result["flow_id"], ZWS_INPUT)
    assert result["step_id"] == "zerolimits"

    result = await hass.config_entries.flow.async_configure(result["flow_id"], ZL_INPUT)
    assert result["type"] == FlowResultType.CREATE_ENTRY
    assert result["data"]["zerohero_import_entity"] == "sensor.grid_import_power"
    assert result["data"]["zws_export_entity"] == "sensor.solar_export_energy"


async def test_import_schedule_gap_reshows_form_with_error(hass):
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(result["flow_id"], USER_INPUT)
    assert result["step_id"] == "import_schedule"

    # Shift window 2's start later than window 1's default end (11:00),
    # leaving 11:00-12:00 uncovered. Everything else stays at its default.
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], submit(result, {"imp_1_start": "12:00"})
    )
    assert result["type"] == FlowResultType.FORM
    assert result["step_id"] == "import_schedule"
    assert result["errors"]["base"] == "schedule_gap"


async def test_options_flow_round_trip(hass):
    entry = MockConfigEntry(
        version=2,
        domain=DOMAIN,
        data={
            **USER_INPUT,
            CONF_IMPORT_WINDOWS: [
                {"start": "00:00", "end": "24:00", "rate": 25.5},
            ],
            CONF_EXPORT_WINDOWS: [
                {"start": "00:00", "end": "24:00", "rate": 5.0},
            ],
        },
    )
    entry.add_to_hass(hass)

    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["step_id"] == "user"

    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {**USER_INPUT, "daily_supply_charge_cents": 150.0}
    )
    result = await hass.config_entries.options.async_configure(result["flow_id"], submit(result))
    result = await hass.config_entries.options.async_configure(result["flow_id"], submit(result))

    assert result["type"] == FlowResultType.CREATE_ENTRY
    assert result["data"][CONF_SUPPLY_CHARGE_C] == 150.0


async def test_only_the_extras_you_asked_for_are_stepped_through(hass):
    """Each program is independent -- enabling ZeroWastedSolar alone skips the rest."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {**USER_INPUT, "enable_zws": True}
    )
    result = await hass.config_entries.flow.async_configure(result["flow_id"], submit(result))
    assert result["step_id"] == "export_schedule"

    result = await hass.config_entries.flow.async_configure(result["flow_id"], submit(result))
    assert result["step_id"] == "zerowastedsolar"

    result = await hass.config_entries.flow.async_configure(result["flow_id"], ZWS_INPUT)
    assert result["type"] == FlowResultType.CREATE_ENTRY
    assert result["data"][CONF_ENABLE_ZWS] is True
    assert result["data"][CONF_ENABLE_ZH] is False
    assert "zerohero_import_entity" not in result["data"]


def _cleared(prefix: str, *slots: int) -> dict:
    return {f"{prefix}_{i}_{field}": "" for i in slots for field in ("start", "end", "rate_c")}


async def test_blanked_windows_are_removed(hass):
    """Issue #1: clearing the pre-filled export slots down to one flat rate."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(result["flow_id"], USER_INPUT)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], submit(result))
    assert result["step_id"] == "export_schedule"

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], submit(result, {"exp_0_end": "24:00", **_cleared("exp", 1, 2, 3)})
    )
    assert result["type"] == FlowResultType.CREATE_ENTRY
    assert result["data"][CONF_EXPORT_WINDOWS] == [{"start": "00:00", "end": "24:00", "rate": 5.0}]
    assert result["data"][CONF_IMPORT_WINDOWS] == DEFAULT_IMPORT_WINDOWS


async def test_blanking_only_the_rate_removes_the_window(hass):
    """The form says a window with no rate is unused, so that has to be enough."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(result["flow_id"], USER_INPUT)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], submit(result))
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        submit(
            result,
            {"exp_0_end": "24:00", "exp_1_rate_c": "", "exp_2_rate_c": "", "exp_3_rate_c": ""},
        ),
    )
    assert result["type"] == FlowResultType.CREATE_ENTRY
    assert len(result["data"][CONF_EXPORT_WINDOWS]) == 1


async def test_a_rejected_schedule_keeps_what_was_typed(hass):
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(result["flow_id"], USER_INPUT)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], submit(result, {"imp_0_end": "12:00", **_cleared("imp", 4)})
    )
    assert result["errors"]["base"] == "schedule_overlap"

    refilled = submit(result)
    assert refilled["imp_0_end"] == "12:00"
    assert "imp_4_start" not in refilled


async def test_options_flow_removes_saved_windows_and_unlinks_the_helper(hass):
    entry = MockConfigEntry(
        version=2,
        domain=DOMAIN,
        data={
            **USER_INPUT,
            **ZL_INPUT,
            "enable_zerolimits": True,
            CONF_ZL_MODE: "external",
            CONF_ZL_ENTITY: "input_boolean.critical_peak",
            CONF_IMPORT_WINDOWS: [
                {"start": "00:00", "end": "12:00", "rate": 25.5},
                {"start": "12:00", "end": "24:00", "rate": 25.5},
            ],
            CONF_EXPORT_WINDOWS: [{"start": "00:00", "end": "24:00", "rate": 5.0}],
        },
    )
    entry.add_to_hass(hass)
    options = hass.config_entries.options

    result = await options.async_init(entry.entry_id)
    result = await options.async_configure(result["flow_id"], submit(result))
    result = await options.async_configure(
        result["flow_id"], submit(result, {"imp_0_end": "24:00", **_cleared("imp", 1)})
    )
    result = await options.async_configure(result["flow_id"], submit(result))
    assert result["step_id"] == "zerolimits"
    assert submit(result)[CONF_ZL_ENTITY] == "input_boolean.critical_peak"

    result = await options.async_configure(
        result["flow_id"], submit(result, {CONF_ZL_ENTITY: ""})
    )
    assert result["type"] == FlowResultType.CREATE_ENTRY
    assert result["data"][CONF_IMPORT_WINDOWS] == [{"start": "00:00", "end": "24:00", "rate": 25.5}]
    assert result["data"][CONF_ZL_ENTITY] is None
    assert result["data"][CONF_ZL_MODE] == "internal"
