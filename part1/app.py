import os

import streamlit as st
from dotenv import load_dotenv

from ocr import extract_text
from extractor import extract_fields
from schema import empty_payload
from validator import validate_payload


# Load environment variables from a .env file if it exists.
# This makes DOCUMENT_INTELLIGENCE_ENDPOINT and DOCUMENT_INTELLIGENCE_KEY
# available via os.getenv.
load_dotenv()


def main():
    # Main title for the app.
    st.title("Part 1 – Document Processing Demo")

    st.write(
        "This page shows the first part of the assignment.\n\n"
        "After uploading a document, the app:\n"
        "- Extracts text using OCR (Azure Document Intelligence).\n"
        "- Converts the text into structured fields using an Azure OpenAI model.\n"
        "- Runs basic validation checks and reports errors or warnings.\n\n"
        "This demonstrates a simple document processing pipeline from input file to validated structured data."
    )

    # Simple file uploader. We only allow the types requested in the assignment.
    uploaded_file = st.file_uploader(
        "Choose a file to analyze (PDF, JPG, PNG):",
        type=["pdf", "png", "jpg", "jpeg"],
    )

    # Button to trigger OCR.
    if st.button("Run OCR"):
        if uploaded_file is None:
            # If user clicked the button without a file, show a friendly message.
            st.warning("Please upload a file first.")
            return

        # Read all bytes from the uploaded file.
        file_bytes = uploaded_file.read()
        content_type = uploaded_file.type

        try:
            # Call our simple OCR helper function.
            text = extract_text(file_bytes, content_type)

            if not text:
                # Azure did not return any text.
                st.info("No text was detected in this document.")
                return

            # Show the extracted text in a big text area so it is easy to read.
            st.text_area(
                "Extracted text (raw OCR result):",
                value=text,
                height=400,
            )

            # Step 2 – Use Azure OpenAI to extract structured JSON.
            try:
                result = extract_fields(text)
                st.subheader("Extracted JSON (Step 2)")
                st.json(result)

                # Step 3 – Validate the extracted JSON.
                report = validate_payload(result)

                if report.get("is_valid"):
                    st.success("Validation passed (no blocking errors).")
                else:
                    st.error("Validation errors:")
                    for err in report.get("errors", []):
                        st.write(f"- {err}")

                warnings = report.get("warnings", [])
                if warnings:
                    st.warning("Validation warnings:")
                    for w in warnings:
                        st.write(f"- {w}")
            except ValueError as ve:
                st.error(
                    "Something went wrong while extracting fields with Azure OpenAI.\n\n"
                    f"{ve}"
                )
                st.subheader("Extracted JSON (Step 2)")
                st.json(empty_payload())

        except ValueError as ve:
            # This is likely thrown when environment variables are missing.
            st.error(
                "There is a configuration problem:\n\n"
                f"{ve}\n\n"
                "Make sure you created a .env file based on .env.example and "
                "copied the correct endpoint and key from the Azure Portal "
                "(Document Intelligence → Keys and Endpoint)."
            )
        except Exception as e:
            # Catch-all for unexpected errors. Message is kept simple on purpose.
            st.error(
                "Something went wrong while running OCR. "
                "Please check your Azure settings and try again.\n\n"
                f"Technical details: {e}"
            )


if __name__ == "__main__":
    main()


