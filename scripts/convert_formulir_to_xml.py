#!/usr/bin/env python3
"""
Convert the OCR JSON output of ``formulir.pdf`` into a clean XML file.

Usage:
    python scripts/convert_formulir_to_xml.py \
        /home/aseps/MCP/storage/office/raw/formulir_vision_ocr.json \
        /home/aseps/MCP/storage/office/raw/formulir_converted.xml

The script:
1. Loads the JSON produced by ``process_formulir_ocr.py``.
2. Extracts simple ``key: value`` pairs from the combined OCR text.
   (Lines without a colon are ignored – this keeps the conversion robust.)
3. Builds an XML tree with a root element ``<Formulir>`` and a child
   ``<Field name="...">value</Field>`` for each extracted pair.
4. Writes a pretty‑printed XML file (UTF‑8) to the target location.

No external dependencies are required – the script uses only the Python
standard library.
"""

import json
import sys
from pathlib import Path
import xml.etree.ElementTree as ET
import xml.dom.minidom as minidom


def load_ocr_json(json_path: Path) -> dict:
***REMOVED***Read the OCR JSON file and return the parsed dictionary."""
    if not json_path.is_file():
        raise FileNotFoundError(f"JSON file not found: {json_path}")
    with json_path.open("r", encoding="utf-8") as f:
        return json.load(f)


def extract_key_values(combined_text: str) -> dict:
***REMOVED***
    Very simple heuristic: treat any line that contains a colon (``:``)
    as a ``key: value`` pair. Whitespace around the key/value is stripped.
***REMOVED***
    data = {}
    for line in combined_text.splitlines():
        if ":" in line:
            key, value = line.split(":", 1)
            key = key.strip()
            value = value.strip()
            if key:  # ignore empty keys
                data[key] = value
    return data


def build_xml(data: dict) -> ET.Element:
***REMOVED***Create an XML ElementTree with a root <Formulir>."""
    root = ET.Element("Formulir")
    for key, value in data.items():
        field_el = ET.SubElement(root, "Field", name=key)
        field_el.text = value
    return root


def pretty_xml(element: ET.Element) -> str:
***REMOVED***Return a pretty‑printed XML string (UTF‑8)."""
    rough_string = ET.tostring(element, "utf-8")
    reparsed = minidom.parseString(rough_string)
    return reparsed.toprettyxml(indent="  ")


def main():
    if len(sys.argv) != 3:
        print(
            "Usage: python scripts/convert_formulir_to_xml.py "
            "<ocr_json_path> <output_xml_path>"
        )
        sys.exit(1)

    json_path = Path(sys.argv[1])
    output_path = Path(sys.argv[2])

    ocr_data = load_ocr_json(json_path)

    # ``text`` contains the concatenated OCR output for all pages.
    combined_text = ocr_data.get("text", "")
    if not combined_text:
        combined_text = "\n".join(ocr_data.get("pages", []))

    extracted = extract_key_values(combined_text)

    if not extracted:
        print("Warning: No key/value pairs detected – creating empty XML.")
        root = ET.Element("Formulir")
    else:
        root = build_xml(extracted)

    xml_str = pretty_xml(root)

    # Ensure parent directory exists
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(xml_str, encoding="utf-8")
    print(f"XML file successfully created at {output_path}")


if __name__ == "__main__":
    main()