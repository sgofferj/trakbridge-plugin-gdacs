# trakbridge-plugin-gdacs
GDACS disaster alert plugin for TrakBridge

(C) 2026 Stefan Gofferje

Licensed under the GNU General Public License V3 or later.

## Description
### What is GDACS?
GDACS or Global Disaster Alert and Coordination System (https://www.gdacs.org) is a cooperation framework between the United Nations and the European Commission. It includes disaster managers and disaster information systems worldwide and aims at filling the information and coordination gaps in the first phase after major disasters.

GDACS provides real-time access to web-based disaster information systems and related coordination tools.
A more detailed description of GDACS purpose, content and guidelines, agreed and approved by the steering committee can be found [here](https://www.gdacs.org/Documents/GDACS%20Guidelines%202014_-_FINAL.PDF).

### TrakBridge plugin
This plugin pulls the RSS feed from GDACS, converts current disaster events to CoT messages and feeds them into TrakBridge. ATAK, WinTAK and WebTAK will show the events with icons corresponding to the type of event and the severity.

**Please note that neither the author nor this software project are in any way affiliated with GDACS.**

## Configuration

| Variable | Default | Purpose |
|----------|---------|---------|
| poll_interval | 300 | (optional) Poll interval in seconds (min 60, max 3600) |

## Event types and icons

| Type | Name           | Icon                          |
|------|----------------|-------------------------------|
| WF   | Wildfire       | Fire department icon          |
| DR   | Drought        | Sunny icon                    |
| EQ   | Earthquake     | Earthquake icon               |
| TC   | Tropical Cyclone | Thunderstorm icon           |
| FL   | Flood          | Water icon                    |
| VO   | Volcano        | Volcano icon                  |

## Alert levels and colors

| Level  | Color  |
|--------|--------|
| Green  | Green  |
| Orange | Orange |
| Red    | Red    |

## Changelog

### 0.1.0
- Initial release
- Pull current disaster events from GDACS RSS feed
- Event-type specific icons
- Severity-based color coding
- Remarks with description and link to GDACS event page
- Deduplication of already-seen events
