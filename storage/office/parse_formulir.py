import os
import json
from dotenv import load_dotenv
from pdfminer.high_level import extract_text

# Load environment variables from .env (expects GOOGLE_VISION_API_KEY)
load_dotenv(dotenv_path=os.path.join(os.path.dirname(__file__), ".env"))
# Load the API key if needed for other purposes (not used for Vision client)
api_key = os.getenv("GOOGLE_VISION_API_KEY")

def ocr_to_json(pdf_path: str, output_json: str):
***REMOVED***
    Extract text from a PDF using pdfminer.six and save it to a JSON file.

***REMOVED***
        pdf_path (str): Path to the input PDF file.
        output_json (str): Path where the JSON output will be saved.
***REMOVED***
    # Extract raw text from the PDF
    try:
        full_text = extract_text(pdf_path)
    except Exception as e:
        raise RuntimeError(f"pdfminer extraction error: {e}")

    # Prepare JSON structure
    result = {
        "pdf_path": pdf_path,
        "extracted_text": full_text
    }

    # Write JSON output
    with open(output_json, "w", encoding="utf-8") as out_f:
        json.dump(result, out_f, ensure_ascii=False, indent=2)

    print(f"JSON saved to {output_json}")

if __name__ == "__main__":
    # Example usage:
    # Ensure the environment variable GOOGLE_APPLICATION_CREDENTIALS points to your service account key,
    # or set up API key authentication as needed.
    pdf_file = os.path.join(os.path.dirname(__file__), "raw", "formulir.pdf")
    json_output = os.path.join(os.path.dirname(__file__), "raw", "formulir_parsed.json")
    ocr_to_json(pdf_file, json_output)