from flask import Flask, request, jsonify, render_template
from dotenv import load_dotenv
from functools import wraps
from veryfi import Client
import tempfile
import os

load_dotenv()

app = Flask(__name__)

FRAUD_DETECTION_ENABLED = True  # Set to True to re-enable fraud detection

def _extract_fraud(response):
    """Returns fraud object from response, or a neutral placeholder when disabled."""
    if not FRAUD_DETECTION_ENABLED:
        return {"color": "green", "score": None, "types": [], "decision": "", "attribution": ""}

    # Check for explicit fraud object first
    fraud_obj = response.get("fraud") or response.get("meta", {}).get("fraud", {}) or {}

    return {
        "color": fraud_obj.get("color", "green"),
        "score": fraud_obj.get("score", 1.0),
        "decision": fraud_obj.get("decision", ""),
        "attribution": fraud_obj.get("attribution", ""),
        "types": fraud_obj.get("types", []),
    }

def get_veryfi_client():
    """Creates and configures a Veryfi client instance."""
    client = Client(
        client_id=os.getenv("VERYFI_CLIENT_ID"),
        client_secret=os.getenv("VERYFI_CLIENT_SECRET"),
        username=os.getenv("VERYFI_USERNAME"),
        api_key=os.getenv("VERYFI_API_KEY")
    )
    # This header helps prevent connection reset errors on Windows by disabling keep-alive
    client._session.headers.update({"Connection": "close"})
    return client

def with_veryfi_processing(process_logic_func):
    """
    A decorator to handle boilerplate for Veryfi processing endpoints:
    - Validates file presence.
    - Creates a Veryfi client.
    - Saves the uploaded file to a temporary path.
    - Calls the decorated function with the client and path.
    - Ensures the temporary file is deleted and the client session is closed.
    """
    @wraps(process_logic_func)
    def wrapper(*args, **kwargs):
        if "file" not in request.files:
            return jsonify({"error": "No file provided"}), 400

        client = get_veryfi_client()
        file = request.files["file"]

        with tempfile.NamedTemporaryFile(delete=False, suffix=os.path.splitext(file.filename)[1]) as tmp:
            file.save(tmp.name)
            tmp_path = tmp.name
        try:
            return process_logic_func(client, tmp_path, *args, **kwargs)
        finally:
            os.unlink(tmp_path)
            client._session.close() # Explicitly close session to fix ConnectionResetError
    return wrapper

@app.route("/")
def index():
    return render_template("index.html", client_id=os.getenv("VERYFI_CLIENT_ID"))

@app.route("/loyalty")
def loyalty():
    return render_template("loyalty.html", client_id=os.getenv("VERYFI_CLIENT_ID"))

@app.route("/kyc")
def kyc():
    return render_template("kyc.html", client_id=os.getenv("VERYFI_CLIENT_ID"))

@app.route("/process", methods=["POST"])
@with_veryfi_processing
def process_document(client, tmp_path):
    # 1. Classify the document first to determine its type
    classification = client.classify_document(tmp_path)
    doc_class = classification.get("document_type", "unknown")

    # 2. Route to the appropriate processing API based on classification
    if doc_class in ["w-2", "w2"]:
        response = client.process_any_document(file_path=tmp_path, blueprint_name="w2")
    elif doc_class in ["w-9", "w9"]:
        response = client.process_any_document(file_path=tmp_path, blueprint_name="w9")
    elif doc_class == "bank_statement":
        response = client.process_bank_statement_document(file_path=tmp_path)
    else:
        # Default to standard receipt/invoice extraction
        response = client.process_document(file_path=tmp_path)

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


@app.route("/process-loyalty", methods=["POST"])
@with_veryfi_processing
def process_loyalty(client, tmp_path):
    # Process the document as a standard receipt.
    response = client.process_document(file_path=tmp_path)

    line_items = response.get("line_items", [])
    fraud = _extract_fraud(response)

    vendor_name = response.get("vendor_name") or (response.get("vendor", {})).get("name", "")

    return jsonify({
        "doc_type": response.get("document_type", ""),
        "is_duplicate": response.get("is_duplicate", False),
        "line_items": line_items,
        "fraud": fraud,
        "raw": response,
        "vendor": vendor_name,
        **{k: v for k, v in response.items() if k not in (
            "raw", "fraud", "line_items", "transactions", "document_type",
            "is_duplicate", "pdf_url", "ocr_text", "img_url", "img_thumbnail_url",
            "img_file_name", "duplicate_of", "vendor", "vendor_name"
        )},
    })


@app.route("/process-id", methods=["POST"])
@with_veryfi_processing
def process_id(client, tmp_path):
    # Built-in blueprints: us_driver_license, uk_drivers_license, us_passport, etc.
    response = client.process_any_document(
        blueprint_name="us_driver_license",
        file_path=tmp_path,
    )

    fraud = _extract_fraud(response)

    # Extract name and address for cross-document matching
    first = response.get("first_name", "")
    last = response.get("last_name", "")
    kyc_name = response.get("full_name") or (f"{first} {last}".strip()) or response.get("name", "")
    kyc_address = response.get("address", "")

    return jsonify({
        "raw": response,
        "fraud": fraud,
        "kyc_name": kyc_name,
        "kyc_address": kyc_address,
        **{k: v for k, v in response.items() if k not in (
            "raw", "fraud", "full_name", "first_name", "last_name", "name", "address"
        )},
    })


@app.route("/process-utility", methods=["POST"])
@with_veryfi_processing
def process_utility(client, tmp_path):
    # Using 'vendor_statement' as the closest available blueprint for utility bills
    response = client.process_any_document(
        blueprint_name="vendor_statement", file_path=tmp_path
    )

    fraud = _extract_fraud(response)

    # Extract specific fields for the KYC display
    kyc_name = response.get("bill_to_name") or response.get("account_holder", "")
    kyc_address = response.get("bill_to_address") or response.get("address", "")
    vendor_name = response.get("vendor_name") or (response.get("vendor", {})).get("name", "")

    # Extract total and account_number from line_items if available
    total_amount = None
    account_num = None
    line_items = response.get("line_items", [])
    if line_items:
        first_line_item = line_items[0]
        total_amount = first_line_item.get("invoice_amount") or first_line_item.get("balance")
        account_num = first_line_item.get("invoice_number")

    # Build the result dictionary for the frontend
    return jsonify({
        "raw": response,
        "fraud": fraud,
        "kyc_name": kyc_name,
        "kyc_address": kyc_address,
        "vendor": vendor_name,
        "doc_type": response.get("template_name", "vendor_statement"), # Use template_name for blueprint
        "date": response.get("date"),
        "due_date": response.get("due_date"), # This might be None if not extracted by blueprint
        "total": total_amount,
        "account_number": account_num,
        **{k: v for k, v in response.items() if k not in (
            "raw", "fraud", "bill_to_name", "bill_to_address", "vendor_name",
            "vendor", "template_name", "date", "due_date", "line_items", "account_holder", "address"
        )},
    })


@app.route("/process-bank-kyc", methods=["POST"])
@with_veryfi_processing
def process_bank_kyc(client, tmp_path):
    # Use the dedicated API for bank statements for highest accuracy.
    response = client.process_bank_statement_document(
        file_path=tmp_path,
    )

    fraud = _extract_fraud(response)
    # Extract account holder name and address for cross-document matching
    kyc_name = response.get("account_holder_name") or response.get("account_holder", "")
    kyc_address = response.get("account_holder_address") or response.get("address", "")

    # Build a clean dictionary for the response, ensuring all needed keys are present.
    result = {
        "raw": response,
        "fraud": fraud,
        "kyc_name": kyc_name,
        "kyc_address": kyc_address,
        "doc_type": response.get("document_type", "bank_statement"),
        "bank_name": response.get("bank_name") or response.get("account_type"),
        "account_number": response.get("account_number"),
        "date": response.get("statement_date"),
        "opening_balance": response.get("beginning_balance"),
        "closing_balance": response.get("ending_balance"),
    }
    return jsonify(result)


if __name__ == "__main__":
    app.run(debug=True)