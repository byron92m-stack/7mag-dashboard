"""Safe XML parsing for untrusted SEC instance documents."""

from __future__ import annotations

import xml.etree.ElementTree as ET

MAX_XML_BYTES = 100 * 1024 * 1024


def parse_xml(xml_bytes: bytes, *, max_bytes: int = MAX_XML_BYTES) -> ET.Element:
    """Parse an SEC XML instance with DTD/entity and size guards.

    External entities are not resolved by ElementTree, but internal entity
    expansion and oversized documents are still a denial-of-service risk.
    """
    if len(xml_bytes) > max_bytes:
        raise ValueError(f"XML document exceeds {max_bytes} bytes")
    lowered = xml_bytes.lower()
    if b"<!doctype" in lowered or b"<!entity" in lowered:
        raise ValueError("XML DTDs and entities are not allowed")
    return ET.fromstring(xml_bytes)
