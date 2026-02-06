## Part 1 – Document Processing (OCR → LLM → Validation)

This folder contains **Part 1** of the home assignment.  
The goal of Part 1 is to take a document file, extract its text with **Azure Document Intelligence**, convert that text into structured fields using **Azure OpenAI**, and then run **basic validation** on the extracted data.

All three steps (OCR, extraction, validation) are implemented inside this single `part1` project in a simple, junior-friendly way.

### Steps Overview (high level)

- **Step 1 – OCR (Azure Document Intelligence)**  
  - Upload a PDF/JPG/PNG file.  
  - Use the **prebuilt-layout** model to read text from the document.  
  - Show the raw extracted text to the user.

- **Step 2 – LLM-based field extraction (Azure OpenAI)**  
  - Send the OCR text to an Azure OpenAI **chat model**.  
  - Ask the model to return **only JSON** that matches a fixed schema.  
  - The schema includes fields like `firstName`, `lastName`, `idNumber`, dates, address, and medical information.

- **Step 3 – Validation**  
  - Run simple checks on the JSON payload.  
  - Mark **blocking errors** (missing required fields, bad dates).  
  - Mark **non‑blocking warnings** (missing optional information, suspicious formats).  
  - Always show the OCR text and JSON even if validation fails.

The app shows all three steps together in the UI so you can see the full pipeline from input file to validated structured data.

---

## End‑to‑end Flow (What the App Does)

When you click **“Run OCR”**, the app performs these steps:

1. **Upload and read the file (Streamlit UI)**  
   - You upload a `pdf`, `jpg`, `jpeg`, or `png` file.  
   - `app.py` reads the file bytes and the MIME type (content type).

2. **Step 1 – OCR (Azure Document Intelligence)**  
   - `app.py` calls `extract_text` from `ocr.py`.  
   - `ocr.py` sends the bytes to Azure Document Intelligence using the **prebuilt-layout** model.  
   - The SDK returns pages and lines; the helper collects all lines into one big string.  
   - The raw OCR text is shown in a large text area so you can inspect it.

3. **Step 2 – LLM Extraction (Azure OpenAI)**  
   - If OCR returns any text, `app.py` calls `extract_fields` from `extractor.py`.  
   - `extractor.py` uses the official `AzureOpenAI` client.  
   - It sends a **system message** that explains the JSON schema and rules (only JSON, no markdown, missing fields → empty strings).  
   - It passes the OCR text as the user message.  
   - The model response is cleaned (removing ```json fences if present) and parsed with `json.loads`.  
   - The result is merged into a base empty payload from `schema.py` so all fields are always present.  
   - The final JSON is displayed with `st.json(...)` under **“Extracted JSON (Step 2)”**.

4. **Step 3 – Validation (basic checks)**  
   - `app.py` calls `validate_payload` from `validator.py` with the JSON payload.  
   - `validator.py` returns a simple report:
     - `is_valid`: `True` if there are no blocking errors.  
     - `errors`: list of blocking problems (for example: missing required fields, bad date structure).  
     - `warnings`: list of non‑blocking issues (for example: missing city, suspicious ID format).  
   - Below the JSON, the app shows:
     - A green success message if there are no blocking errors.  
     - A red list of errors (if any).  
     - A yellow list of warnings (if any).  
   - Even if validation fails, the OCR text and JSON are still visible so the user is not blocked.

---

## Files in This Folder

- `app.py`  
  - The **main Streamlit app**.  
  - Handles the UI (file upload, buttons, text areas).  
  - Orchestrates the three steps:
    - Calls `extract_text` from `ocr.py` (Step 1 – OCR).  
    - Calls `extract_fields` from `extractor.py` and shows JSON (Step 2 – LLM extraction).  
    - Calls `validate_payload` from `validator.py` and shows validation messages (Step 3 – validation).

- `ocr.py`  
  - Contains `extract_text(file_bytes: bytes, content_type: str) -> str`.  
  - Reads `DOCUMENT_INTELLIGENCE_ENDPOINT` and `DOCUMENT_INTELLIGENCE_KEY` from the environment.  
  - Uses `DocumentIntelligenceClient` with the **prebuilt-layout** model.  
  - Collects all recognized text lines into a single string (one line per OCR line).

- `schema.py`  
  - Defines Pydantic models for the **final JSON schema** (`FormPayload`, `Address`, `DateFields`, `MedicalInstitutionFields`).  
  - Provides `empty_payload()`, which returns a dict where:
    - All expected top‑level keys exist.  
    - All values are empty strings (or nested objects with empty strings).  
  - This ensures the UI always gets a complete JSON structure, even if the LLM skips some fields.

- `extractor.py`  
  - Contains `extract_fields(ocr_text: str) -> dict`.  
  - Uses `AzureOpenAI` with `AZURE_OPENAI_ENDPOINT`, `AZURE_OPENAI_API_KEY`, and `AZURE_OPENAI_API_VERSION`.  
  - Reads the deployment name from `AZURE_OPENAI_CHAT_DEPLOYMENT`.  
  - Builds a clear system prompt that describes the JSON schema and rules.  
  - Calls `client.chat.completions.create(...)` to get the model output.  
  - Cleans the text (removes ```json fences if necessary), parses JSON, and merges it into `empty_payload()`.

- `validator.py`  
  - Contains `validate_payload(payload: dict) -> dict`.  
  - Runs simple, readable checks using only the Python standard library:
    - Required fields: `firstName`, `lastName`, `idNumber` must not be empty (errors).  
    - Date objects (`dateOfBirth`, `dateOfInjury`, `formFillingDate`, `formReceiptDateAtClinic`) must be either fully empty or fully valid.  
    - ID number: digits‑only and exactly 9 digits (warnings).  
    - Time of injury: `HH:MM` format with valid hour and minute (warning).  
    - Address city/street, `accidentDescription`, and `injuredBodyPart` missing (warnings).  
  - Returns a report with `is_valid`, `errors`, and `warnings` that the UI displays under the JSON.

- `requirements.txt`  
  - Python dependencies for Part 1:
    - `streamlit` – web UI.  
    - `python-dotenv` – load environment variables from a `.env` file.  
    - `azure-ai-documentintelligence` and `azure-core` – Azure Document Intelligence SDK.  
    - `openai` – Azure OpenAI Python client.  
    - `pydantic` – simple data models and `empty_payload` helper.

- `.env.example` (or `env.example` in some setups)  
  - Template for environment variables needed to talk to Azure services.

- `.env` (or `env`)  
  - Local file (not committed) that holds **your** real keys and endpoints.  
  - Loaded by `python-dotenv` in `app.py`.

- `README.md` – This file.

---

## How to Run Part 1

These instructions assume you have **Python 3.9+** installed.

### 1. Create and activate a virtual environment

On Windows (PowerShell):

```bash
python -m venv .venv
.venv\Scripts\activate
```

On macOS / Linux:

```bash
python -m venv .venv
source .venv/bin/activate
```

### 2. Install Python dependencies

From inside the `part1` folder:

```bash
pip install -r requirements.txt
```

### 3. Create your `.env` file

> Note: If your file explorer or Git settings hide files starting with a dot,  
> this project ships with `env.example` and `env` instead.  
> You can simply **rename** them to `.env.example` and `.env`, or leave the names
> as-is if you prefer.

1. In the `part1` folder, **copy** `env.example` to `env` (or `.env.example` to `.env` if you renamed them).  
2. Open the new `.env` file.  
3. Go to the **Azure Portal** and collect the values for:
   - **Document Intelligence** → *Keys and Endpoint* (for OCR).  
   - **Azure OpenAI** → *Keys and Endpoint* (for LLM extraction).  
4. Paste the values into the `.env` file, for example:

```text
DOCUMENT_INTELLIGENCE_ENDPOINT=YOUR_DI_ENDPOINT_HERE
DOCUMENT_INTELLIGENCE_KEY=YOUR_DI_KEY_HERE

AZURE_OPENAI_ENDPOINT=YOUR_AOAI_ENDPOINT_HERE
AZURE_OPENAI_API_KEY=YOUR_AOAI_KEY_HERE
AZURE_OPENAI_API_VERSION=2024-02-01
AZURE_OPENAI_CHAT_DEPLOYMENT=YOUR_CHAT_DEPLOYMENT_NAME
```

Make sure there are **no quotes** around the values.

### 4. Run the Streamlit app

From inside the `part1` folder (with your virtual environment activated):

```bash
streamlit run app.py
```

Your browser should open with the app. If it does not, follow the link printed in the terminal.

### 5. Use the app

1. Upload a **PDF**, **JPG**, or **PNG** file.  
2. Click **"Run OCR"**.  
3. Wait a few seconds while Azure processes the document.  
4. The raw text from the document will appear in a large text area (Step 1).  
5. Under the text, the app will show the **extracted JSON** (Step 2).  
6. Under the JSON, the app will show **validation results** (Step 3) – errors and warnings.

If something goes wrong (for example, wrong key or missing environment variables), the app will show a **simple, friendly error message** explaining what to check.

---

## Notes

- This implementation is written in a **junior-friendly style**:  
  - straightforward functions  
  - minimal abstractions  
  - many comments  
  - no advanced patterns




