# gdacs.py from https://github.com/sgofferj/trakbridge-plugin-gdacs.git
#
# Copyright Stefan Gofferje
#
# Licensed under the Gnu General Public License Version 3 or higher (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at https://www.gnu.org/licenses/gpl-3.0.en.html

"""
GDACS Disaster Alert Plugin for TrakBridge
"""

import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from math import sqrt, pi
from typing import List, Dict, Any, Optional, cast

import aiohttp

# pylint: disable=import-error
from plugins.base_plugin import (
    BaseGPSPlugin,
    PluginConfigField,
)
from services.logging_service import get_module_logger

# pylint: enable=import-error

# Initialize module logger
logger = get_module_logger(__name__)

# GDACS RSS feed URL
GDACS_RSS_URL = "https://www.gdacs.org/xml/rss.xml"

# Event type to icon mapping
EVENT_ICONS: Dict[str, str] = {
    "WF": "ad78aafb-83a6-4c07-b2b9-a897a8b6a38f/Shapes/firedept.png",
    "DR": "ad78aafb-83a6-4c07-b2b9-a897a8b6a38f/Shapes/sunny.png",
    "EQ": "ad78aafb-83a6-4c07-b2b9-a897a8b6a38f/Shapes/earthquake.png",
    "TC": "ad78aafb-83a6-4c07-b2b9-a897a8b6a38f/Shapes/thunderstorm.png",
    "FL": "ad78aafb-83a6-4c07-b2b9-a897a8b6a38f/Shapes/water.png",
    "VO": "ad78aafb-83a6-4c07-b2b9-a897a8b6a38f/Shapes/volcano.png",
}

EVENT_NAMES: Dict[str, str] = {
    "WF": "Wildfire",
    "DR": "Drought",
    "EQ": "Earthquake",
    "TC": "Tropical Cyclone",
    "FL": "Flood",
    "VO": "Volcano",
}

# Alert level to ARGB color mapping
ALERT_COLORS: Dict[str, str] = {
    "Green": "-16711936",   # Green
    "Orange": "-35072",     # Orange
    "Red": "-65535",        # Red
}

DEFAULT_ICON = "ad78aafb-83a6-4c07-b2b9-a897a8b6a38f/Shapes/caution.png"
DEFAULT_COLOR = "-1"

# RSS namespaces
NS = {
    "gdacs": "http://gdacs.org/",
    "geo": "http://www.w3.org/2003/01/geo/wgs84_pos#",
}


class GDACSPlugin(BaseGPSPlugin):
    """GDACS disaster alert integration"""

    PLUGIN_NAME = "gdacs"

    def __init__(self, config: Dict[str, Any]) -> None:
        super().__init__(config)
        self._known_event_ids: set[str] = set()

    @classmethod
    def get_plugin_name(cls) -> str:
        return cls.PLUGIN_NAME

    @property
    def plugin_name(self) -> str:
        return self.PLUGIN_NAME

    @property
    def plugin_metadata(self) -> Dict[str, Any]:
        return {
            "display_name": "GDACS Disaster Alert Plugin",
            "description": "Get global disaster alerts from GDACS",
            "icon": "fas fa-exclamation-triangle",
            "category": "custom",
            "min_poll_interval": 60,
            "hide_cot_type": True,
            "config_fields": [
                PluginConfigField(
                    name="poll_interval",
                    label="Poll interval (seconds)",
                    field_type="number",
                    required=False,
                    default_value=300,
                    help_text="How often to check for new alerts (min 60s)",
                    min_value=60,
                    max_value=3600,
                ),
            ],
            "help_sections": [
                {
                    "title": "Overview",
                    "content": [
                        "This plugin pulls global disaster alerts from ",
                        "the GDACS RSS feed.",
                        "GDACS (Global Disaster Alert and Coordination System) ",
                        "is a cooperation framework between the United Nations ",
                        "and the European Commission.",
                        "",
                        "Displays alerts as map markers with event-specific icons:",
                        "- Wildfire (WF): fire department icon",
                        "- Drought (DR): sunny icon",
                        "- Earthquake (EQ): earthquake icon",
                        "- Tropical Cyclone (TC): thunderstorm icon",
                        "- Flood (FL): water icon",
                        "- Volcano (VO): volcano icon",
                        "",
                        "Alerts are color-coded by severity:",
                        "- Green: low severity",
                        "- Orange: medium severity",
                        "- Red: high severity",
                    ],
                }
            ],
        }

    def _get_argb_color(self, alert_level: str) -> str:
        """Get ARGB color for alert level."""
        return ALERT_COLORS.get(alert_level, DEFAULT_COLOR)

    def _get_event_icon(self, event_type: str) -> str:
        """Get icon path for event type."""
        return EVENT_ICONS.get(event_type, DEFAULT_ICON)

    def _get_event_name(self, event_type: str) -> str:
        """Get human-readable event name."""
        return EVENT_NAMES.get(event_type, event_type)

    async def _fetch_rss(self, session: aiohttp.ClientSession) -> bytes:
        """Fetch RSS feed from GDACS."""
        async with session.get(GDACS_RSS_URL) as response:
            response.raise_for_status()
            return await response.read()

    def _parse_rss(self, xml_content: bytes) -> List[Dict[str, Any]]:
        """Parse GDACS RSS feed and return current events."""
        root = ET.fromstring(xml_content)
        channel = root.find("channel")
        if channel is None:
            return []

        locations: List[Dict[str, Any]] = []
        now = datetime.now(timezone.utc)
        event_timestamps: Dict[str, datetime] = {}

        for item in channel.findall("item"):
            # Only process current events
            iscurrent = item.find("gdacs:iscurrent", NS)
            if iscurrent is None or iscurrent.text != "true":
                continue

            # Parse coordinates
            geo_point = item.find("geo:point", NS)
            if geo_point is None:
                continue
            lat_elem = geo_point.find("geo:lat", NS)
            lon_elem = geo_point.find("geo:long", NS)
            if lat_elem is None or lon_elem is None or not lat_elem.text or not lon_elem.text:
                continue

            try:
                latitude = float(lat_elem.text)
                longitude = float(lon_elem.text)
            except (ValueError, TypeError):
                continue

            # Parse event details
            event_type_elem = item.find("gdacs:eventtype", NS)
            alert_level_elem = item.find("gdacs:alertlevel", NS)
            severity_elem = item.find("gdacs:severity", NS)
            guid_elem = item.find("guid")
            title_elem = item.find("title")
            description_elem = item.find("description")
            link_elem = item.find("link")
            pub_date_elem = item.find("pubDate")

            event_type = event_type_elem.text if event_type_elem is not None and event_type_elem.text else ""
            alert_level = alert_level_elem.text if alert_level_elem is not None and alert_level_elem.text else ""
            guid = guid_elem.text if guid_elem is not None and guid_elem.text else ""
            title = title_elem.text if title_elem is not None and title_elem.text else ""
            description = description_elem.text if description_elem is not None and description_elem.text else ""
            link = link_elem.text if link_elem is not None and link_elem.text else ""

            # Parse pubDate
            pub_date_str = pub_date_elem.text if pub_date_elem is not None and pub_date_elem.text else ""
            pub_date: Optional[datetime] = None
            if pub_date_str:
                try:
                    # RSS pubDate format: "Mon, 01 Jan 2024 12:00:00 GMT"
                    pub_date = datetime.strptime(
                        pub_date_str, "%a, %d %b %Y %H:%M:%S %Z"
                    ).replace(tzinfo=timezone.utc)
                except (ValueError, TypeError):
                    pub_date = now

            # Parse severity (area in km^2)
            severity_value = severity_elem.attrib.get("value", "0") if severity_elem is not None else "0"
            try:
                area = float(severity_value)
            except (ValueError, TypeError):
                area = 0.0

            # Calculate circular error from area
            ce = sqrt(area / pi) * 1000 if area > 0 else 1000.0

            # Build UID and callsign
            raw_uid = f"gdacs-{alert_level}-{guid}" if guid else f"gdacs-{event_type}-{now.timestamp()}"
            uid = raw_uid.lower()
            callsign = uid.upper()

            # Color by alert level
            argb = self._get_argb_color(alert_level)

            # Icon by event type
            icon_path = self._get_event_icon(event_type)
            event_name = self._get_event_name(event_type)

            # Build remarks
            remarks_parts: List[str] = []
            if title:
                remarks_parts.append(f"Event: {title}")
            if event_type:
                remarks_parts.append(f"Type: {event_type} ({event_name})")
            if alert_level:
                remarks_parts.append(f"Alert level: {alert_level}")
            if description:
                remarks_parts.append(f"\n{description}")
            if link:
                remarks_parts.append(f"\n{link}")
            if pub_date_str:
                remarks_parts.append(f"\nPublished: {pub_date_str}")
            remarks_parts.append("\n#GDACS #disaster")

            remarks = "\n".join(remarks_parts)

            # CoT type based on severity
            cot_type = "a-o-G"

            # Track known events to avoid duplicates
            event_key = guid if guid else uid
            if event_key in self._known_event_ids:
                continue
            self._known_event_ids.add(event_key)

            timestamp_str = now.strftime("%Y-%m-%dT%H:%M:%S.%fZ")

            locations.append({
                "uid": uid,
                "name": callsign,
                "lat": latitude,
                "lon": longitude,
                "hae": 0.0,
                "ce": ce,
                "le": 0.0,
                "timestamp": timestamp_str,
                "description": remarks,
                "cot_type": cot_type,
                "custom_cot_attrib": {
                    "detail": {
                        "usericon": {
                            "_attributes": {
                                "iconsetpath": icon_path,
                            }
                        },
                        "color": {"_attributes": {"argb": argb}},
                    }
                },
                "_pub_date": pub_date or now,
            })

        # Sort by publication date (newest first)
        locations.sort(key=lambda x: cast(datetime, x["_pub_date"]), reverse=True)
        for loc in locations:
            loc.pop("_pub_date")

        return locations

    async def fetch_locations(
        self, session: aiohttp.ClientSession
    ) -> List[Dict[str, Any]]:
        """Fetch current GDACS disaster alerts."""
        try:
            xml_content = await self._fetch_rss(session)
            locations = self._parse_rss(xml_content)
            if locations:
                logger.info("Fetched %d GDACS events", len(locations))
            return locations
        except aiohttp.ClientError as e:
            logger.error("HTTP error fetching GDACS feed: %s", e)
            return []
        except ET.ParseError as e:
            logger.error("XML parse error: %s", e)
            return []
        except Exception as e:  # pylint: disable=broad-except
            logger.error("Error fetching GDACS data: %s", e)
            return []

    def validate_config(self) -> bool:
        """Validate configuration."""
        return True

    async def test_connection(self) -> Dict[str, Any]:
        """Test connection by fetching current events."""
        try:
            async with aiohttp.ClientSession() as session:
                xml_content = await self._fetch_rss(session)
                root = ET.fromstring(xml_content)
                channel = root.find("channel")
                if channel is not None:
                    item_count = len(list(channel))
                    return {
                        "success": True,
                        "message": f"Connected to GDACS feed ({item_count} items in feed)",
                    }
                return {"success": False, "message": "Could not parse GDACS feed"}
        except Exception as e:  # pylint: disable=broad-except
            return {"success": False, "message": f"Connection failed: {e}"}
