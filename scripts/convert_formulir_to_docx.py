#!/usr/bin/env python3
"""
Convert the OCR JSON output of ``formulir.pdf`` into a nicely formatted
``.docx`` file that also contains an embedded XML representation of the
extracted data.

Usage:
    python scripts/convert_formulir_to_docx.py \
        /home/aseps/MCP/storage/office/raw/formulir_vision_ocr.json \
        /home/aseps/MCP/storage/office/raw/formulir_converted.docx

The script:
1. Loads the JSON produced by ``process_formulir_ocr.py``.
2. Extracts simple ``key: value`` pairs from the combined OCR text.
   (If a line does not contain a colon it is ignored – this keeps the
   conversion robust for noisy OCR output.)
3. Creates a ``python-docx`` document:
   * Adds a heading that matches the original form title.
   * Inserts a two‑column table (field – value) for each extracted pair.
4. Generates an XML representation of the same data (using only the
   standard library) and embeds it as a pre‑formatted paragraph at the
   end of the document.
5. Saves the resulting ``.docx`` next to the original PDF (or to a
   user‑specified location).

Dependencies:
    pip install --quiet --break-system-packages python-docx lxml
"""

import json
import sys
from pathlib import Path

from docx import Document
from docx.shared import Pt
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
    as a ``key: value`` pair.  Whitespace around the key/value is stripped.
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


def build_docx(data: dict, output_path: Path):
***REMOVED***Create a .docx file with a heading, a two‑column table, and embedded XML."""
    doc = Document()

    # Title – you can adjust this to match the exact form title you need.
    doc.add_heading("FORMULIR PENDAFTARAN JPT PRATAMA", level=0)

    # Add a table: one row per key/value pair.
    table = doc.add_table(rows=1, cols=2)
    table.style = "Table Grid"

    # Header row
    hdr_cells = table.rows[0].cells
    hdr_cells[0].text = "Field"
    hdr_cells[1].text = "Value"

    # Populate rows
    for key, value in data.items():
        row_cells = table.add_row().cells
        row_cells[0].text = key
        row_cells[1].text = value

    # Optional: make the font a bit smaller for better fit
    for paragraph in doc.paragraphs:
        for run in paragraph.runs:
            run.font.size = Pt(10)

    # ------------------------------------------------------------------
    # Embed XML representation
    # ------------------------------------------------------------------
    xml_root = ET.Element("Formulir")
    for key, value in data.items():
        field_el = ET.SubElement(xml_root, "Field", name=key)
        field_el.text = value

    rough_string = ET.tostring(xml_root, "utf-8")
    reparsed = minidom.parseString(rough_string)
    pretty_xml = reparsed.toprettyxml(indent="  ")

    doc.add_page_break()
    doc.add_heading("Embedded XML Representation", level=1)
    # Insert XML as a pre‑formatted paragraph (preserve indentation)
    xml_paragraph = doc.add_paragraph(pretty_xml)
    xml_paragraph.style = doc.styles["Normal"]
    xml_paragraph.runs[0].font.name = "Courier New"
    xml_paragraph.runs[0].font.size = Pt(9)

    doc.save(output_path)


def main():
    if len(sys.argv) != 3:
        print(
            "Usage: python scripts/convert_formulir_to_docx.py "
            "<ocr_json_path> <output_docx_path>"
        )
        sys.exit(1)

    json_path = Path(sys.argv[1])
    output_path = Path(sys.argv[2])

    ocr_data = load_ocr_json(json_path)

    # ``text`` contains the concatenated OCR output for all pages.
    combined_text = ocr_data.get("text", "")
    if not combined_text:
        # Fallback to joining the per‑page texts if ``text`` is missing.
        combined_text = "\n".join(ocr_data.get("pages", []))

    extracted = extract_key_values(combined_text)

    if not extracted:
        print("Warning: No key/value pairs were detected in the OCR text.")
        # Still create a document with the raw text as a single paragraph.
        doc = Document()
        doc.add_heading("FORMULIR PENDAFTARAN JPT PRATAMA", level=0)
        doc.add_paragraph(combined_text)
        doc.save(output_path)
        print(f"Document saved (raw text) to {output_path}")
        sys.exit(0)

    build_docx(extracted, output_path)
    print(f"Document successfully created at {output_path}")


if __name__ == "__main__":
    main()