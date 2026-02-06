import os

from azure.ai.documentintelligence import DocumentIntelligenceClient
from azure.core.credentials import AzureKeyCredential


def extract_text(file_bytes: bytes, content_type: str) -> str:
    """
    This function sends a file (as bytes) to Azure Document Intelligence
    and returns all the recognized text as one big string.

    It uses the built-in "prebuilt-layout" model, which is good for
    reading general documents like PDFs and images.
    """

    # Read the endpoint and key from environment variables.
    # These should be loaded from a .env file before running the app.
    endpoint = os.getenv("DOCUMENT_INTELLIGENCE_ENDPOINT")
    key = os.getenv("DOCUMENT_INTELLIGENCE_KEY")

    if not endpoint or not key:
        # If these are missing, we cannot call Azure.
        # The Streamlit app will catch this error and show a friendly message.
        raise ValueError(
            "Azure Document Intelligence settings are missing. "
            "Please set DOCUMENT_INTELLIGENCE_ENDPOINT and DOCUMENT_INTELLIGENCE_KEY in your .env file."
        )

    # Create a simple client that knows how to talk to Azure Document Intelligence.
    client = DocumentIntelligenceClient(endpoint=endpoint, credential=AzureKeyCredential(key))

    # We use the "prebuilt-layout" model to detect text and layout from the document.
    # begin_analyze_document starts the operation and returns a poller.
    # Newer SDK versions expect the file bytes as "body" and require "content_type".
    poller = client.begin_analyze_document(
        model_id="prebuilt-layout",
        body=file_bytes,
        content_type=content_type,
    )

    # Wait for Azure to finish processing and get the result.
    result = poller.result()

    # Collect all text lines from all pages.
    lines = []
    if result is not None and result.pages:
        for page in result.pages:
            # Each page has a list of "lines" that contain the recognized text.
            if page.lines:
                for line in page.lines:
                    # line.content is the text content of that line.
                    # Some SDK versions may use "content" or "text"; here we use "content".
                    text = getattr(line, "content", None) or getattr(line, "text", "")
                    if text:
                        lines.append(text)

    # Join all lines into a single string separated by newlines.
    if lines:
        return "\n".join(lines)

    # If Azure did not find any text, just return an empty string.
    return ""


