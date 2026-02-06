import json
import os
from typing import Dict, List

from openai import AzureOpenAI


ALLOWED_KEYS = {
    "firstName",
    "lastName",
    "idNumber",
    "gender",
    "age",
    "hmo",
    "hmoCardNumber",
    "tier",
}


def _create_client() -> AzureOpenAI:
    """
    Create an Azure OpenAI client using environment variables.
    """
    endpoint = os.getenv("AZURE_OPENAI_ENDPOINT")
    api_key = os.getenv("AZURE_OPENAI_API_KEY")
    api_version = os.getenv("AZURE_OPENAI_API_VERSION")

    if not endpoint or not api_key or not api_version:
        raise ValueError(
            "Azure OpenAI settings are missing. Please set "
            "AZURE_OPENAI_ENDPOINT, AZURE_OPENAI_API_KEY and "
            "AZURE_OPENAI_API_VERSION in your .env file."
        )

    return AzureOpenAI(
        azure_endpoint=endpoint,
        api_key=api_key,
        api_version=api_version,
    )


def _clean_json_text(raw_text: str) -> str:
    """
    Remove ```json fences if the model returns them.
    """
    text = raw_text.strip()

    if text.startswith("```"):
        if text.startswith("```json"):
            text = text[len("```json") :].strip()
        else:
            text = text[3:].strip()

        if text.endswith("```"):
            text = text[:-3].strip()

    return text


def _normalize_value(key: str, value: str) -> str | None:
    """
    Make sure the value fits the simple rules for each key.
    Returns the normalized value or None if it is not valid.
    """
    value = (value or "").strip()

    if key in {"firstName", "lastName"}:
        return value or None

    if key in {"idNumber", "hmoCardNumber"}:
        if value.isdigit() and len(value) == 9:
            return value
        return None

    if key == "age":
        if value.isdigit():
            num = int(value)
            if 0 <= num <= 120:
                return str(num)
        return None

    if key == "gender":
        if value in {"זכר", "נקבה"}:
            return value
        return None

    if key == "hmo":
        if value in {"מכבי", "מאוחדת", "כללית"}:
            return value
        # Try to handle small variations.
        if "מכבי" in value:
            return "מכבי"
        if "מאוחדת" in value:
            return "מאוחדת"
        if "כללית" in value:
            return "כללית"
        return None

    if key == "tier":
        if value in {"זהב", "כסף", "ארד"}:
            return value
        if "זהב" in value:
            return "זהב"
        if "כסף" in value:
            return "כסף"
        if "ארד" in value:
            return "ארד"
        return None

    return None


def extract_profile_fields_llm(
    user_message: str, missing_fields: List[str], current_profile: Dict[str, str]
) -> Dict[str, str]:
    """
    Use Azure OpenAI to pull profile fields from a single user message.
    Only returns keys that are both allowed and currently missing.
    """
    text = (user_message or "").strip()
    if not text or not missing_fields:
        return {}

    deployment = os.getenv("AZURE_OPENAI_CHAT_DEPLOYMENT")
    if not deployment:
        raise ValueError(
            "Azure OpenAI chat deployment name is missing. "
            "Please set AZURE_OPENAI_CHAT_DEPLOYMENT in your .env file."
        )

    client = _create_client()

    missing_str = ", ".join(missing_fields)
    allowed_str = ", ".join(sorted(ALLOWED_KEYS))

    system_message = (
        "You extract simple profile fields from a single user message.\n"
        "Only read the message you see. Do not guess or invent values.\n"
        "User messages may be in Hebrew.\n"
        "Your job is to return a JSON object with zero or more of these keys:\n"
        f"{allowed_str}\n\n"
        "Rules:\n"
        "- Keys are case-sensitive and must match the names above exactly.\n"
        "- Only include keys that are clearly present in the message.\n"
        "- If you are not sure about a value, do not include that key.\n"
        "- Do not include keys that are not in the allowed list.\n"
        "- Output JSON only. No markdown, no explanations.\n"
        "- All values must be strings.\n"
        '- hmo must be one of: \"מכבי\", \"מאוחדת\", \"כללית\".\n'
        '- tier must be one of: \"זהב\", \"כסף\", \"ארד\".\n'
        '- gender must be one of: \"זכר\", \"נקבה\".\n'
        "- age must be a string number between 0 and 120.\n"
        "- idNumber and hmoCardNumber must be 9 digit strings.\n"
        "- Heuristic: if hmoCardNumber is missing and the message contains exactly "
        "one 9-digit number, treat that number as hmoCardNumber.\n"
        "- Heuristic: if idNumber is missing and the message contains exactly "
        "one 9-digit number, treat that number as idNumber.\n"
        "- Do not apply these heuristics if there are multiple different 9-digit "
        "numbers in the message.\n\n"
        "Example of valid JSON output:\n"
        '{"firstName":"דנה"}\n'
    )

    user_prompt = (
        f"Fields that are still missing (in order): {missing_str}.\n"
        "The user is now answering the next missing field in this list.\n\n"
        f"User message:\n{text}\n\n"
        "Return a JSON object with only the fields you can clearly read from "
        "this message. If none are present, return an empty JSON object {}."
    )

    response = client.chat.completions.create(
        model=deployment,
        messages=[
            {"role": "system", "content": system_message},
            {"role": "user", "content": user_prompt},
        ],
        temperature=0,
    )

    try:
        raw_output = response.choices[0].message.content
    except Exception:
        # If the format is not what we expect, just return nothing.
        return {}

    cleaned = _clean_json_text(raw_output)

    try:
        data = json.loads(cleaned)
    except json.JSONDecodeError as e:
        # During development, surface bad JSON so it is easier to debug.
        raise ValueError(f"LLM output was not valid JSON:\n{raw_output}") from e

    if not isinstance(data, dict):
        return {}

    result: Dict[str, str] = {}

    for key, value in data.items():
        if key not in ALLOWED_KEYS:
            continue
        if key not in missing_fields:
            continue
        if not isinstance(value, str):
            continue

        normalized = _normalize_value(key, value)
        if normalized is not None:
            result[key] = normalized

    return result


