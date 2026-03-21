from flask import Flask, request, jsonify, render_template
from dotenv import load_dotenv
from veryfi import Client
import tempfile
import os
import base64

load_dotenv()

app = Flask(__name__)

client = Client(
    client_id=os.getenv("VERYFI_CLIENT_ID"),
    client_secret=os.getenv("VERYFI_CLIENT_SECRET"),
    username=os.getenv("VERYFI_USERNAME"),
    api_key=os.getenv("VERYFI_API_KEY")
)

@app.route("/")
def index():
    return render_template("index.html")

@app.route("/process", methods=["POST"])
def process_document():
    if "file" not in request.files:
        return jsonify({"error": "No file provided"}), 400

    file = request.files["file"]

    with tempfile.NamedTemporaryFile(delete=False, suffix=os.path.splitext(file.filename)[1]) as tmp:
        file.save(tmp.name)
        tmp_path = tmp.name

    try:
        # 1. Classify the document first
        if hasattr(client, "classify_document"):
            classification = client.classify_document(tmp_path)
            doc_class = classification.get("document_type", "unknown")
        else:
            doc_class = "unknown"

        # 2. Route to the appropriate processing API based on classification
        if doc_class in ["w-2", "w2"]:
            response = client.process_w2_document(tmp_path)
        elif doc_class in ["w-9", "w9"]:
            response = client.process_w9_document(tmp_path)
        elif doc_class == "bank_statement":
            response = client.process_bank_statement(tmp_path)
        else:
            # Default to standard receipt/invoice extraction
            response = client.process_document(tmp_path)
    finally:
        os.unlink(tmp_path)

    # Find the primary array of items (could be 'line_items' or 'transactions')
    line_items = response.get("line_items", [])
    if not line_items and "transactions" in response:
        line_items = response.get("transactions", [])

    # 3. Dynamically build the response data
    result = {
        "doc_type": response.get("document_type", doc_class),
        "is_duplicate": response.get("is_duplicate", False),
        "line_items": line_items,
        "raw": response
    }

    # Extract all top-level scalar values and named objects for the metadata table
    for key, value in response.items():
        if key in [
            "line_items", "transactions", "document_type", "is_duplicate", "raw",
            "pdf_url", "ocr_text", "img_url", "img_thumbnail_url", "img_file_name",
            "duplicate_of"
        ]:
            continue
        
        if isinstance(value, (str, int, float, bool)) and value != "":
            result[key] = value
        elif isinstance(value, dict) and "name" in value and value["name"]:
            result[key] = value["name"]

    return jsonify(result)

if __name__ == "__main__":
    app.run(debug=True)