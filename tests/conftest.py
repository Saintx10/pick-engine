import pytest


@pytest.fixture(autouse=True)
def _calibration_off():
    """Tests see the brain's raw chances unless they switch the strategist's correction on themselves."""
    from machine.agents import strategist as SG
    SG._CACHE["s"] = {"adopted": "none"}
    yield
    SG._CACHE.clear()
