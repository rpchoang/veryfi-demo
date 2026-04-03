# Veryfi OCR Demo

A Flask web application that demonstrates [Veryfi's](https://www.veryfi.com/) document processing APIs. Upload or capture documents via camera and extract structured data in real time.

## Features

- **Document Classification** — Auto-detects document type (receipts, invoices, W-2, W-9, bank statements) and routes to the appropriate Veryfi API.
- **Customer Loyalty** — Processes receipts and returns line items, totals, and fraud signals.
- **KYC Check** — Extracts identity data from driver's licenses and verifies it against utility bills or bank statements.

## Prerequisites

- Python 3.8+
- A [Veryfi account](https://hub.veryfi.com/signup/) with API credentials

## Setup

1. **Clone the repository**

   ```bash
   git clone <repo-url>
   cd veryfi-demo
   ```

2. **Create and activate a virtual environment**

   ```bash
   python -m venv venv
   # Windows
   venv\Scripts\activate
   # macOS/Linux
   source venv/bin/activate
   ```

3. **Install dependencies**

   ```bash
   pip install flask veryfi python-dotenv
   ```

4. **Configure credentials**

   Create a `.env` file in the project root:

   ```env
   VERYFI_CLIENT_ID=your_client_id
   VERYFI_CLIENT_SECRET=your_client_secret
   VERYFI_USERNAME=your_username
   VERYFI_API_KEY=your_api_key
   ```

   Credentials can be found in the [Veryfi Hub](https://hub.veryfi.com/).

5. **Run the app**

   ```bash
   python app.py
   ```

   Open `http://127.0.0.1:5000` in your browser.

## Routes

| Route | Description |
|---|---|
| `/` | Document Classification demo |
| `/loyalty` | Customer Loyalty receipt processing |
| `/kyc` | KYC identity verification |

## API Endpoints

| Endpoint | Method | Description |
|---|---|---|
| `/process` | POST | Classify and extract any document |
| `/process-loyalty` | POST | Extract receipt data with fraud detection |
| `/process-id` | POST | Extract US driver's license data |
| `/process-utility` | POST | Extract utility bill data |
| `/process-bank-kyc` | POST | Extract bank statement data |

All endpoints accept a `multipart/form-data` POST request with a `file` field.

## Privacy

See [PRIVACY.md](PRIVACY.md) for information on how document data is handled.
