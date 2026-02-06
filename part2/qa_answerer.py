import os
from typing import Dict, List

from openai import AzureOpenAI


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


def answer_question(
    question: str, profile: Dict[str, str], sources: List[Dict[str, str]]
) -> str:
    """
    Use Azure OpenAI to answer a medical question based only on the given sources.
    """
    question = (question or "").strip()
    if not question:
        return "אפשר לשאול אותי שאלה רפואית קצרה, ואני אנסה לענות לפי המידע שברשותי."

    deployment = os.getenv("AZURE_OPENAI_CHAT_DEPLOYMENT")
    if not deployment:
        raise ValueError(
            "Azure OpenAI chat deployment name is missing. "
            "Please set AZURE_OPENAI_CHAT_DEPLOYMENT in your .env file."
        )

    client = _create_client()

    # Only include non-sensitive profile fields.
    safe_profile = {
        "firstName": (profile.get("firstName") or "").strip(),
        "age": (profile.get("age") or "").strip(),
        "gender": (profile.get("gender") or "").strip(),
        "hmo": (profile.get("hmo") or "").strip(),
        "tier": (profile.get("tier") or "").strip(),
    }
    # Build a simple Hebrew system message.
    system_message = (
        "אתה עוזר רפואי שעונה בעברית.\n"
        "אתה חייב להשתמש אך ורק במקטעי המידע שניתנו לך כמקורות.\n"
        "אל תשתמש בידע כללי מחוץ למקורות.\n"
        "אם אין מספיק מידע במקורות כדי לענות בוודאות, כתוב במפורש:\n"
        "\"אין לי מספיק מידע במקורות כדי לענות בוודאות.\"\n"
        "התשובה צריכה להיות קצרה ומעשית (2–6 משפטים).\n"
        "בסוף התשובה הוסף שורה עם שמות הקבצים שבהם השתמשת בצורה הבאה:\n"
        "\"מקורות: <שמות קבצים מופרדים בפסיק>\"\n"
    )

    # Prepare sources as numbered excerpts.
    source_lines = []
    filenames_used = []
    for idx, item in enumerate(sources, start=1):
        name = item.get("source", "unknown")
        text = item.get("text", "")
        filenames_used.append(name)
        source_lines.append(f"[{idx}] source={name}\ntext={text}\n")

    sources_block = "\n".join(source_lines)
    files_line = ", ".join(filenames_used)

    # Build the user message with context and sources.
    profile_desc_parts = []
    if safe_profile["firstName"]:
        profile_desc_parts.append(f"שם: {safe_profile['firstName']}")
    if safe_profile["age"]:
        profile_desc_parts.append(f"גיל: {safe_profile['age']}")
    if safe_profile["gender"]:
        profile_desc_parts.append(f"מין: {safe_profile['gender']}")
    if safe_profile["hmo"]:
        profile_desc_parts.append(f"קופת חולים: {safe_profile['hmo']}")
    if safe_profile["tier"]:
        profile_desc_parts.append(f"מסלול: {safe_profile['tier']}")

    profile_desc = " | ".join(profile_desc_parts) if profile_desc_parts else "אין פרטי פרופיל מיוחדים."

    user_message = (
        f"שאלת המשתמש:\n{question}\n\n"
        f"פרטי המשתמש (ללא מזהים רגישים):\n{profile_desc}\n\n"
        "להלן מקורות המידע שעליהם מותר לך להסתמך:\n"
        f"{sources_block}\n\n"
        f"בעת ניסוח התשובה, השתמש רק במידע שמופיע במקורות האלה. "
        f"אם אתה משתמש במקור, ודא שהוא אחד מהקבצים הבאים: {files_line}.\n"
    )

    response = client.chat.completions.create(
        model=deployment,
        messages=[
            {"role": "system", "content": system_message},
            {"role": "user", "content": user_message},
        ],
        temperature=0,
    )

    try:
        return response.choices[0].message.content
    except Exception:
        # If the format is not as expected, fall back to a simple message.
        return "משהו השתבש בזמן יצירת תשובה. נסי שוב."


