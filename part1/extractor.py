import json
import os
from typing import Any, Dict

from openai import AzureOpenAI

from schema import empty_payload


def _create_client() -> AzureOpenAI:
    endpoint = os.getenv("AZURE_OPENAI_ENDPOINT")
    api_key = os.getenv("AZURE_OPENAI_API_KEY")
    api_version = os.getenv("AZURE_OPENAI_API_VERSION")

    if not endpoint or not api_key or not api_version:
        raise ValueError(
            "Azure OpenAI settings are missing. Please set AZURE_OPENAI_ENDPOINT, "
            "AZURE_OPENAI_API_KEY and AZURE_OPENAI_API_VERSION in your .env file."
        )

    return AzureOpenAI(
        azure_endpoint=endpoint,
        api_key=api_key,
        api_version=api_version,
    )


def _clean_json_text(raw_text: str) -> str:
    """
    Remove ```json``` fences if the model returns them.
    """
    text = raw_text.strip()

    if text.startswith("```"):
        # Handle ```json ... ``` or ``` ... ```
        if text.startswith("```json"):
            text = text[len("```json") :].strip()
        else:
            text = text[3:].strip()

        if text.endswith("```"):
            text = text[:-3].strip()

    return text


def extract_fields(ocr_text: str) -> Dict[str, Any]:
    """
    Send the OCR text to Azure OpenAI and return a dict matching the schema.
    """
    if not ocr_text or not ocr_text.strip():
        return empty_payload()

    deployment = os.getenv("AZURE_OPENAI_CHAT_DEPLOYMENT")
    if not deployment:
        raise ValueError(
            "Azure OpenAI chat deployment name is missing. "
            "Please set AZURE_OPENAI_CHAT_DEPLOYMENT in your .env file."
        )

    client = _create_client()

    system_message = (
        "You are a helpful assistant that extracts structured form fields from raw OCR text. "
        "Read the OCR text of an insurance form and output ONLY a JSON object that exactly "
        "matches this schema (field names are case-sensitive):\n\n"
        "{\n"
        '  "lastName": "",\n'
        '  "firstName": "",\n'
        '  "idNumber": "",\n'
        '  "gender": "",\n'
        '  "dateOfBirth": { "day": "", "month": "", "year": "" },\n'
        '  "address": {\n'
        '    "street": "", "houseNumber": "", "entrance": "", "apartment": "",\n'
        '    "city": "", "postalCode": "", "poBox": ""\n'
        "  },\n"
        '  "landlinePhone": "",\n'
        '  "mobilePhone": "",\n'
        '  "jobType": "",\n'
        '  "dateOfInjury": { "day": "", "month": "", "year": "" },\n'
        '  "timeOfInjury": "",\n'
        '  "accidentLocation": "",\n'
        '  "accidentAddress": "",\n'
        '  "accidentDescription": "",\n'
        '  "injuredBodyPart": "",\n'
        '  "signature": "",\n'
        '  "formFillingDate": { "day": "", "month": "", "year": "" },\n'
        '  "formReceiptDateAtClinic": { "day": "", "month": "", "year": "" },\n'
        '  "medicalInstitutionFields": {\n'
        '    "healthFundMember": "", "natureOfAccident": "", "medicalDiagnoses": ""\n'
        "  }\n"
        "}\n\n"
        "Rules:\n"
        "- Output MUST be valid JSON only (no markdown, no backticks, no explanations).\n"
        "- If a field is missing or unknown, set it to an empty string \"\".\n"
        "- Do not add extra fields.\n"
    )

    messages = [
        {"role": "system", "content": system_message},
        {"role": "user", "content": ocr_text},
    ]

    # Use the chat completions API, which is widely supported for chat models.
    response = client.chat.completions.create(
        model=deployment,
        messages=messages,
        temperature=0,
    )

    try:
        raw_output = response.choices[0].message.content
    except Exception as e:  # pragma: no cover - defensive
        raise ValueError(f"Unexpected Azure OpenAI response format: {e}")

    cleaned = _clean_json_text(raw_output)

    try:
        parsed = json.loads(cleaned)
    except json.JSONDecodeError as e:
        # UI can catch this and display a friendly message.
        raise ValueError("Model response was not valid JSON.") from e

    # Make sure all expected keys exist, filling missing ones with empty strings.
    base = empty_payload()
    if isinstance(parsed, dict):
        for key, value in parsed.items():
            if key in base:
                base[key] = value

    return base


