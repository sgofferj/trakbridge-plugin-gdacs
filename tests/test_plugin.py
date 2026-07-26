# pylint: disable=wrong-import-position, protected-access
import sys
from unittest.mock import MagicMock
from typing import Dict, Any

# Mock trakbridge imports
mock_base_plugin = MagicMock()
mock_logging_service = MagicMock()

sys.modules["plugins.base_plugin"] = mock_base_plugin
sys.modules["services.logging_service"] = mock_logging_service


# Define mock classes/functions needed for import
# pylint: disable=too-few-public-methods
class MockBaseGPSPlugin:
    """Mock BaseGPSPlugin"""

    def __init__(self, config: Dict[str, Any]):
        self.config = config

    def get_decrypted_config(self) -> Dict[str, Any]:
        """Mock get_decrypted_config"""
        return self.config


class MockPluginConfigField:
    """Mock PluginConfigField"""

    def __init__(self, **kwargs: Any):
        for key, value in kwargs.items():
            setattr(self, key, value)


mock_base_plugin.BaseGPSPlugin = MockBaseGPSPlugin
mock_base_plugin.PluginConfigField = MockPluginConfigField

from plugin.gdacs import GDACSPlugin


def test_plugin_metadata() -> None:
    """Test plugin metadata"""
    config: Dict[str, Any] = {"poll_interval": 300}
    plugin = GDACSPlugin(config)

    metadata = plugin.plugin_metadata
    assert metadata["display_name"] == "GDACS Disaster Alert Plugin"
    assert plugin.PLUGIN_NAME == "gdacs"
    assert plugin.plugin_name == "gdacs"

    # Check default value in config fields
    interval_field = next(f for f in metadata["config_fields"] if f.name == "poll_interval")
    assert interval_field.default_value == 300


def test_argb_color() -> None:
    """Test ARGB color mapping"""
    plugin = GDACSPlugin({})

    assert plugin._get_argb_color("Green") == "-16711936"
    assert plugin._get_argb_color("Orange") == "-35072"
    assert plugin._get_argb_color("Red") == "-65535"
    assert plugin._get_argb_color("Unknown") == "-1"
    assert plugin._get_argb_color("") == "-1"


def test_event_icon() -> None:
    """Test event type icon mapping"""
    plugin = GDACSPlugin({})

    assert "firedept" in plugin._get_event_icon("WF")
    assert "sunny" in plugin._get_event_icon("DR")
    assert "earthquake" in plugin._get_event_icon("EQ")
    assert "thunderstorm" in plugin._get_event_icon("TC")
    assert "water" in plugin._get_event_icon("FL")
    assert "volcano" in plugin._get_event_icon("VO")
    assert "caution" in plugin._get_event_icon("UNKNOWN")
    assert "caution" in plugin._get_event_icon("")


def test_event_name() -> None:
    """Test event type human-readable names"""
    plugin = GDACSPlugin({})

    assert plugin._get_event_name("WF") == "Wildfire"
    assert plugin._get_event_name("DR") == "Drought"
    assert plugin._get_event_name("EQ") == "Earthquake"
    assert plugin._get_event_name("TC") == "Tropical Cyclone"
    assert plugin._get_event_name("FL") == "Flood"
    assert plugin._get_event_name("VO") == "Volcano"
    assert plugin._get_event_name("UNKNOWN") == "UNKNOWN"
