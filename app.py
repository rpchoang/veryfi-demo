from flask import Flask, request, jsonify, render_template
from dotenv import load_dotenv
from veryfi import Client
import os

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
    file_bytes = file.read()

    response = client.process_document_from_file(
        file_bytes,
        file_name=file.filename
    )

    return jsonify({
        "doc_type": response.get("document_type", "unknown"),
        "vendor": response.get("vendor", {}).get("name", ""),
        "total": response.get("total", ""),
        "date": response.get("date", ""),
        "line_items": response.get("line_items", []),
        "is_duplicate": response.get("is_duplicate", False),
        "raw": response
    })

if __name__ == "__main__":
    app.run(debug=True)