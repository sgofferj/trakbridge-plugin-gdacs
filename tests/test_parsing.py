# pylint: disable=protected-access
import sys
import types
from unittest.mock import MagicMock
from typing import Dict, Any

# Mock trakbridge imports
mock_base_plugin = types.ModuleType("plugins.base_plugin")
mock_logging_service = types.ModuleType("services.logging_service")


# Define mock classes/functions needed for import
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


mock_base_plugin.BaseGPSPlugin = MockBaseGPSPlugin  # type: ignore
mock_base_plugin.PluginConfigField = MockPluginConfigField  # type: ignore
mock_logging_service.get_module_logger = MagicMock()  # type: ignore

sys.modules["plugins.base_plugin"] = mock_base_plugin
sys.modules["services.logging_service"] = mock_logging_service

from plugin.gdacs import GDACSPlugin


# Sample GDACS RSS with various event types
SAMPLE_RSS = b"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0"
  xmlns:gdacs="http://gdacs.org/"
  xmlns:geo="http://www.w3.org/2003/01/geo/wgs84_pos#">
  <channel>
    <title>GDACS alerts</title>
    <item>
      <title>Earthquake in Japan</title>
      <description>A strong earthquake has been detected near Japan.</description>
      <link>https://www.gdacs.org/report.aspx?eventid=1001</link>
      <guid>1001</guid>
      <pubDate>Mon, 15 Jan 2024 12:00:00 GMT</pubDate>
      <gdacs:eventtype>EQ</gdacs:eventtype>
      <gdacs:alertlevel>Red</gdacs:alertlevel>
      <gdacs:severity value="50000"/>
      <gdacs:iscurrent>true</gdacs:iscurrent>
      <geo:point>
        <geo:lat>35.0</geo:lat>
        <geo:long>140.0</geo:long>
      </geo:point>
    </item>
    <item>
      <title>Wildfire in California</title>
      <description>Large wildfire spreading in California.</description>
      <link>https://www.gdacs.org/report.aspx?eventid=1002</link>
      <guid>1002</guid>
      <pubDate>Mon, 15 Jan 2024 11:00:00 GMT</pubDate>
      <gdacs:eventtype>WF</gdacs:eventtype>
      <gdacs:alertlevel>Orange</gdacs:alertlevel>
      <gdacs:severity value="20000"/>
      <gdacs:iscurrent>true</gdacs:iscurrent>
      <geo:point>
        <geo:lat>34.0</geo:lat>
        <geo:long>-118.0</geo:long>
      </geo:point>
    </item>
    <item>
      <title>Flood in Bangladesh</title>
      <description>Severe flooding in Bangladesh region.</description>
      <link>https://www.gdacs.org/report.aspx?eventid=1003</link>
      <guid>1003</guid>
      <pubDate>Mon, 15 Jan 2024 10:00:00 GMT</pubDate>
      <gdacs:eventtype>FL</gdacs:eventtype>
      <gdacs:alertlevel>Green</gdacs:alertlevel>
      <gdacs:severity value="10000"/>
      <gdacs:iscurrent>true</gdacs:iscurrent>
      <geo:point>
        <geo:lat>24.0</geo:lat>
        <geo:long>90.0</geo:long>
      </geo:point>
    </item>
    <item>
      <title>Old event not current</title>
      <description>This event is no longer active.</description>
      <link>https://www.gdacs.org/report.aspx?eventid=1004</link>
      <guid>1004</guid>
      <pubDate>Mon, 10 Jan 2024 08:00:00 GMT</pubDate>
      <gdacs:eventtype>TC</gdacs:eventtype>
      <gdacs:alertlevel>Red</gdacs:alertlevel>
      <gdacs:severity value="30000"/>
      <gdacs:iscurrent>false</gdacs:iscurrent>
      <geo:point>
        <geo:lat>10.0</geo:lat>
        <geo:long>50.0</geo:long>
      </geo:point>
    </item>
  </channel>
</rss>
"""


def test_parse_current_events() -> None:
    """Test parsing RSS with multiple current events."""
    plugin = GDACSPlugin({})
    locations = plugin._parse_rss(SAMPLE_RSS)

    # Only 3 current events (iscurrent=true), 1 filtered out
    assert len(locations) == 3

    # Check event types
    cot_types = {loc["cot_type"] for loc in locations}
    assert cot_types == {"a-o-G"}

    # Find earthquake (Red alert -> red color, earthquake icon)
    eq_loc = next(l for l in locations if "1001" in l["uid"])
    assert eq_loc["lat"] == 35.0
    assert eq_loc["lon"] == 140.0
    assert "earthquake" in str(eq_loc["custom_cot_attrib"])
    assert eq_loc["description"].startswith("Event: Earthquake in Japan")

    # Find wildfire (Orange alert, wildfire icon)
    wf_loc = next(l for l in locations if "1002" in l["uid"])
    assert "firedept" in str(wf_loc["custom_cot_attrib"])
    assert "#GDACS" in wf_loc["description"]
    assert "#disaster" in wf_loc["description"]

    # Flood (Green alert)
    fl_loc = next(l for l in locations if "1003" in l["uid"])
    assert "water" in str(fl_loc["custom_cot_attrib"])


def test_parse_duplicate_events() -> None:
    """Test that duplicate events are skipped."""
    plugin = GDACSPlugin({})
    locations1 = plugin._parse_rss(SAMPLE_RSS)
    # Parse again - should return empty since all events already known
    locations2 = plugin._parse_rss(SAMPLE_RSS)
    assert len(locations2) == 0


def test_parse_empty_feed() -> None:
    """Test parsing empty feed."""
    plugin = GDACSPlugin({})
    empty_rss = b"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0"
  xmlns:gdacs="http://gdacs.org/"
  xmlns:geo="http://www.w3.org/2003/01/geo/wgs84_pos#">
  <channel>
    <title>GDACS alerts</title>
  </channel>
</rss>"""
    locations = plugin._parse_rss(empty_rss)
    assert len(locations) == 0


def test_parse_sorting() -> None:
    """Test events are sorted newest first."""
    plugin = GDACSPlugin({})
    locations = plugin._parse_rss(SAMPLE_RSS)
    assert len(locations) >= 2
    # First event should be newest (Earthquake, 12:00 GMT)
    assert "1001" in locations[0]["uid"]
    # Last should be oldest (Flood, 10:00 GMT)
    assert "1003" in locations[-1]["uid"]


if __name__ == "__main__":
    test_parse_current_events()
    test_parse_duplicate_events()
    test_parse_empty_feed()
    test_parse_sorting()
    print("All tests passed!")
