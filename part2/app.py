"""
Simple chat app for Part 2.

This page keeps a chat history and collects a few registration details
through the conversation.
"""

import os
import streamlit as st
from dotenv import load_dotenv

from llm_extractor import extract_profile_fields_llm
from knowledge import load_knowledge, search_knowledge
from qa_answerer import answer_question


# Load environment variables from a .env file (for Azure OpenAI settings).
load_dotenv()


def main() -> None:
    st.title("Part 2 – Medical Chat Demo")

    st.write(
        "This page is a simple chat demo for Part 2.\n\n"
        "The chat collects a few basic personal details like name, ID number "
        "and HMO. Later this will be used for a medical help flow."
    )

    # Initialize chat history if it does not exist yet.
    if "messages" not in st.session_state:
        st.session_state["messages"] = [
            {
                "role": "assistant",
                "content": (
                    "היי! אני כאן כדי לעזור לך להירשם.\n\n"
                    "אני צריך כמה פרטים בסיסיים:\n"
                    "- שם פרטי\n"
                    "- שם משפחה\n"
                    "- מספר תעודת זהות (9 ספרות)\n"
                    "- מין (זכר/נקבה)\n"
                    "- גיל (0–120)\n"
                    "- קופת חולים (מכבי/מאוחדת/כללית)\n"
                    "- מספר כרטיס קופת חולים (9 ספרות)\n"
                    "- מסלול (זהב/כסף/ארד)\n\n"
                    "אפשר לכתוב את כל הפרטים ביחד בהודעה אחת, או לענות לאט לאט על כל שאלה בנפרד.\n"
                    "בוא נתחיל – מה השם הפרטי שלך?"
                ),
            }
        ]

    # Initialize the profile, phase, and last extracted values for the details flow.
    if "profile" not in st.session_state:
        st.session_state["profile"] = {
            "firstName": "",
            "lastName": "",
            "idNumber": "",
            "gender": "",
            "age": "",
            "hmo": "",
            "hmoCardNumber": "",
            "tier": "",
        }
    if "phase" not in st.session_state:
        st.session_state["phase"] = "collect"
    if "last_extracted" not in st.session_state:
        st.session_state["last_extracted"] = {}
    if "knowledge_chunks" not in st.session_state:
        st.session_state["knowledge_chunks"] = _load_knowledge_chunks()
    if "last_qa_sources" not in st.session_state:
        st.session_state["last_qa_sources"] = []

    # Show all messages we have so far.
    for msg in st.session_state["messages"]:
        with st.chat_message(msg["role"]):
            st.write(msg["content"])

    # Let the user type a new chat message.
    user_input = st.chat_input("Type your message here...")

    if user_input:
        # Add the user's message to the chat history.
        st.session_state["messages"].append(
            {"role": "user", "content": user_input}
        )
        with st.chat_message("user"):
            st.write(user_input)

        # Decide how to respond based on the current phase.
        reply = handle_user_message(user_input)

        st.session_state["messages"].append(
            {"role": "assistant", "content": reply}
        )
        with st.chat_message("assistant"):
            st.write(reply)

    # Optional small debug panel to see the collected profile.
    # Also show which fields are still missing and the last extracted values.
    # This is mainly to help while developing and testing.
    debug_order = [
        "firstName",
        "lastName",
        "idNumber",
        "gender",
        "age",
        "hmo",
        "hmoCardNumber",
        "tier",
    ]
    debug_missing = [
        key for key in debug_order if not st.session_state["profile"].get(key)
    ]

    with st.expander("Debug: current profile", expanded=False):
        st.write("Profile:")
        st.json(st.session_state["profile"])
        st.write("Missing fields:", debug_missing)
        st.write("Last extracted from LLM:")
        st.json(st.session_state.get("last_extracted", {}))


def handle_user_message(user_message: str) -> str:
    """
    Handle the user's message during the details collection flow.
    """
    phase = st.session_state.get("phase", "collect")

    if phase == "collect":
        return _handle_collect_phase(user_message)
    if phase == "confirm":
        return _handle_confirm_phase(user_message)
    if phase == "qa":
        return _handle_qa_phase(user_message)

    # For any other phase, just echo for now.
    return "For now I only handle basic registration. Please wait for the next steps."


def _handle_collect_phase(user_message: str) -> str:
    """
    Try to fill missing fields from the user's message and ask for the next one.
    """
    profile = st.session_state["profile"]
    text = user_message.strip()

    # Build the list of missing fields in the order we care about.
    order = [
        "firstName",
        "lastName",
        "idNumber",
        "gender",
        "age",
        "hmo",
        "hmoCardNumber",
        "tier",
    ]
    missing_fields = [key for key in order if not profile.get(key)]

    # Ask the LLM to extract only the fields that are still missing.
    if missing_fields:
        try:
            extracted = extract_profile_fields_llm(text, missing_fields, profile)
            st.session_state["last_extracted"] = extracted
            profile.update(extracted)
        except ValueError as ve:
            # Show the error (for example, when JSON is invalid) but keep the flow running.
            st.error(str(ve))
            st.session_state["last_extracted"] = {}
        except Exception as e:
            # Any other unexpected error should not crash the app.
            st.error("I couldn't connect to Azure OpenAI yet. Please check your .env settings.")
            st.session_state["last_extracted"] = {}

    # Decide which field to ask for next.
    missing_field = _get_next_missing_field(profile)

    if missing_field is None:
        # All fields are filled, move to confirm phase.
        st.session_state["phase"] = "confirm"
        return _build_confirmation_message(profile)

    # Ask a short question for the next missing field.
    return _question_for_field(missing_field)


def _get_next_missing_field(profile: dict) -> str | None:
    """
    Return the next missing field name in the order we want to ask.
    """
    order = [
        "firstName",
        "lastName",
        "idNumber",
        "gender",
        "age",
        "hmo",
        "hmoCardNumber",
        "tier",
    ]
    for key in order:
        if not profile.get(key):
            return key
    return None


def _question_for_field(field_name: str) -> str:
    """
    Small helper that returns a short question for a field.
    """
    questions = {
        "firstName": "מה השם הפרטי שלך?",
        "lastName": "מה שם המשפחה שלך?",
        "idNumber": "מה מספר תעודת הזהות שלך? (9 ספרות)",
        "gender": "מה המין שלך? (זכר או נקבה)",
        "age": "בן/בת כמה אתה? (0–120)",
        "hmo": "באיזו קופת חולים אתה חבר? (מכבי, מאוחדת, כללית)",
        "hmoCardNumber": "מה מספר כרטיס קופת החולים שלך? (9 ספרות)",
        "tier": "מה המסלול שלך בקופה? (זהב, כסף, ארד)",
    }
    return questions.get(field_name, "Please provide this detail.")


def _build_confirmation_message(profile: dict) -> str:
    """
    Build a small summary of the profile and ask the user to confirm.
    """
    lines = [
        "רק מוודא שהבנתי נכון:",
        f"שם פרטי: {profile['firstName']}",
        f"שם משפחה: {profile['lastName']}",
        f"תעודת זהות: {profile['idNumber']}",
        f"מין: {profile['gender']}",
        f"גיל: {profile['age']}",
        f"קופת חולים: {profile['hmo']}",
        f"מספר כרטיס קופת חולים: {profile['hmoCardNumber']}",
        f"מסלול: {profile['tier']}",
        "",
        "זה נכון? (כן/לא)",
    ]
    return "\n".join(lines)


def _handle_confirm_phase(user_message: str) -> str:
    """
    Handle yes/no answers when we ask the user to confirm the details.
    """
    text = user_message.strip().lower()

    yes_words = ["yes", "y", "כן"]
    no_words = ["no", "n", "לא"]

    if any(word in text for word in yes_words):
        st.session_state["phase"] = "qa"
        return (
            "Great, your details are saved for this session. "
            "Next I will be able to answer medical questions (not implemented yet)."
        )

    if any(word in text for word in no_words):
        # Simple approach: reset everything and start again.
        st.session_state["profile"] = {
            "firstName": "",
            "lastName": "",
            "idNumber": "",
            "gender": "",
            "age": "",
            "hmo": "",
            "hmoCardNumber": "",
            "tier": "",
        }
        st.session_state["phase"] = "collect"
        return (
            "No problem, let's try again.\n\n"
            "To start, please tell me your first name."
        )

    return "Please answer yes/כן or no/לא so I know if the details are correct."


def _handle_qa_phase(user_message: str) -> str:
    """
    Handle simple medical questions using the loaded knowledge chunks.
    """
    chunks = st.session_state.get("knowledge_chunks") or []
    if not chunks:
        return "כרגע אין לי מקורות ידע טעונים, אז אני לא יכול לענות על השאלה הזו."

    results = search_knowledge(chunks, user_message, k=3)
    if not results:
        return "לא מצאתי מקורות מתאימים לשאלה הזו במידע שיש לי."

    # Store the last QA sources for optional debug purposes.
    st.session_state["last_qa_sources"] = [r.get("source", "unknown") for r in results]

    try:
        return answer_question(user_message, st.session_state["profile"], results)
    except ValueError:
        return "חסרים פרטי התחברות ל-Azure OpenAI (.env). אנא בדקי את ההגדרות ונסי שוב."
    except Exception:
        return "משהו השתבש בזמן יצירת תשובה. נסי שוב."


def _load_knowledge_chunks():
    """
    Try to load knowledge HTML files from a few possible folders.
    """
    base_dir = os.path.dirname(__file__)
    candidates = [
        os.path.join(base_dir, "..", "phase2_data"),
        os.path.join(base_dir, "data"),
        os.path.join(base_dir, "..", "data"),
        os.path.join(base_dir, "..", "part2", "data"),
    ]

    for path in candidates:
        if os.path.isdir(path):
            return load_knowledge(path)

    # If nothing is found, return an empty list.
    return []


if __name__ == "__main__":
    main()

