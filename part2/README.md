## Part 2 – Chat‑based medical assistant

In Part 2 I built a small chat app in Streamlit that behaves like a simple medical assistant.  
The idea is that instead of filling a form, the user talks to a bot that:

- collects their basic details in a natural conversation
- confirms the details
- then answers medical questions based **only** on provided HTML knowledge files using Azure OpenAI

Everything for Part 2 lives inside the `part2` folder so it is easy to read and run on its own.

---

## High‑level flow – collect → confirm → qa

The app has three main phases, stored in `st.session_state["phase"]`:

- **`collect`** – the bot asks the user for required personal details and fills a `profile` dict.
- **`confirm`** – when all fields are filled, the bot shows a summary and asks if it is correct.
- **`qa`** – after the user confirms, the bot switches to question‑answer mode and answers medical questions.

This state machine is very simple and easy to follow in `part2/app.py`.

---

## Step 2 – Collecting profile details via chat

In Step 2 I implemented a basic chat UI and a “registration” flow.
The app collects the following fields into `st.session_state["profile"]`:

- `firstName`
- `lastName`
- `idNumber` (9 digits)
- `gender`
- `age` (0–120)
- `hmo` (מכבי / מאוחדת / כללית)
- `hmoCardNumber` (9 digits)
- `tier` (זהב / כסף / ארד)

The logic is:

- The first assistant message explains which details are needed and that the user can answer all at once or step‑by‑step.
- The user types messages in the chat.
- For every user message, the app calls a handler that checks which fields are still missing and asks the next question.
- Once all fields are filled, the flow moves to the `confirm` phase.

This keeps the experience “chatty” but still controlled and simple.

---

## Step 3 – Replacing rules with Azure OpenAI extraction

In the first version I had a rule‑based parser that tried to guess fields from the user’s message.  
In Step 3 I replaced that logic with an Azure OpenAI call so the model extracts the fields.

This lives mainly in two places:

- `part2/llm_extractor.py` – `extract_profile_fields_llm(...)`
- `_handle_collect_phase(...)` in `part2/app.py`

The flow in collect phase now looks like this:

1. Build a list of missing fields in the desired order.
2. Call `extract_profile_fields_llm(user_message, missing_fields, profile)`.
3. The LLM returns a small JSON with only the fields it is confident about.
4. The app updates `profile` with these values.
5. If something goes wrong (for example, invalid JSON), I show an error in the UI and keep going.

The extractor prompt:

- lists the **exact** allowed field names
- asks for JSON only (no markdown)
- explains that missing/uncertain fields must be omitted
- includes a tiny example like `{"firstName":"דנה"}`

There is also a small heuristic inside the LLM instructions for the case where the user sends a message that only contains a single 9‑digit number (so the model can map it to `idNumber` or `hmoCardNumber` when appropriate).

---

## Step 4A – Loading medical HTML knowledge

For the medical Q&A part I got a few HTML files under `phase2_data` (for example, information about different clinic services).

In **Step 4A** I added `part2/knowledge.py` with a very simple loader:

- Look for a folder with the HTML files (`../phase2_data` is the main one).
- Read all `.html` files recursively.
- Strip HTML tags with a small regex and `html.unescape` (no heavy libraries).
- Split each file into text chunks of about 1000 characters.
- Return a list of chunks: `{"source": filename, "text": chunk_text}`.

In `app.py` I call `_load_knowledge_chunks()` once when the app starts and store the list in `st.session_state["knowledge_chunks"]`.

---

## Step 4B – Retrieving relevant chunks

In **Step 4B** I added a tiny search function in `knowledge.py`:

- `search_knowledge(chunks, query, k=3)`
  - splits the query into words
  - scores each chunk by how many query words appear in its text (case‑insensitive)
  - returns the top‑`k` chunks with a positive score

In `_handle_qa_phase(...)` I use it like this:

- Look up the best chunks for the user’s question.
- If no chunks match, I answer in Hebrew that I didn’t find suitable sources.
- Otherwise I keep the results and (from Step 4C) pass them to the LLM to generate an answer.

At this stage the retrieval is intentionally simple and junior‑level but works well enough for small sets of HTML files.

---

## Step 4C – Generating grounded answers with Azure OpenAI

In **Step 4C** I connected Azure OpenAI to actually write the answer, but **only** based on the retrieved snippets.

This logic is in:

- `part2/qa_answerer.py` – `answer_question(question, profile, sources)`
- `_handle_qa_phase(...)` in `part2/app.py`

The flow in QA phase is:

1. The user asks a medical question in the chat (phase is `qa`).
2. The app calls `search_knowledge(...)` to get the top relevant chunks.
3. If there are no results, the bot says it found no relevant sources.
4. If there are results, the app calls `answer_question(...)` with:
   - the **question**
   - the **profile** (only non‑sensitive fields)
   - the selected **sources** (chunks)
5. `answer_question(...)` builds a Hebrew prompt for Azure OpenAI that:
   - explains the assistant must answer **in Hebrew**
   - says it **must only use** the provided sources (no general world knowledge)
   - tells it to answer shortly (2–6 sentences)
   - if there isn’t enough info, say: `"אין לי מספיק מידע במקורות כדי לענות בוודאות."`
   - at the end, add: `"מקורות: <שמות קבצים מופרדים בפסיק>"`
6. The sources are passed as numbered blocks like:

   ```text
   [1] source=alternative_services.html
   text=...
   ```

7. Azure OpenAI returns the answer text, which is shown in the chat.

If something is wrong with the environment variables (missing endpoint, key, or deployment), I raise a `ValueError` and in the UI I show a clear, short Hebrew error instead of crashing.

### Important privacy / grounding notes

- **Sensitive fields are not sent to the model**:  
  I do **not** send `idNumber` or `hmoCardNumber` to Azure OpenAI.  
  The profile context in the QA prompt only includes: `firstName`, `age`, `gender`, `hmo`, `tier` (when they exist).

- **Answers are grounded only in the sources**:  
  The system message explicitly tells the model to use only the given chunks and not to rely on outside knowledge.  
  If the information is missing or unclear, the answer should say there isn’t enough data in the sources.

This matches the assignment requirement that the QA should be based on the provided HTML knowledge and not on general internet knowledge.

---

## How to run Part 2 locally

These steps assume you already have Python 3.9+ installed.

1. **Create and activate a virtual environment** (from the project root, or inside `part2`):

   ```bash
   python -m venv .venv
   .venv\Scripts\activate  # on Windows
   # or
   source .venv/bin/activate  # on macOS / Linux
   ```

2. **Install dependencies** (same `requirements.txt` as Part 1):

   ```bash
   pip install -r part1/requirements.txt
   ```

   I reused the existing packages:
   - `streamlit`
   - `python-dotenv`
   - `openai`
   - Azure packages already used in Part 1

3. **Set environment variables** in a `.env` file (in the project root or `part2`):

   ```text
   AZURE_OPENAI_ENDPOINT=...
   AZURE_OPENAI_API_KEY=...
   AZURE_OPENAI_API_VERSION=...
   AZURE_OPENAI_CHAT_DEPLOYMENT=...
   ```

   These values come from the Azure OpenAI resource (not the public OpenAI API).

4. **Run the Part 2 app**:

   ```bash
   streamlit run part2/app.py
   ```

5. **Use the app**:
   - Start by answering the registration questions in the chat (or send everything in one message).
   - Confirm your details.
   - Then ask a medical question in Hebrew.  
     The bot will look up relevant chunks in the HTML knowledge and then ask Azure OpenAI to write a short answer based only on those chunks.

---

## How this meets the assignment requirements

- The UI is **chat‑based**, not a form.  
  All profile details are collected naturally through conversation.

- Profile collection uses **Azure OpenAI** to parse user messages into fields, instead of hand‑written rules only.

- Medical Q&A is based on **HTML knowledge files** (`phase2_data`), which are loaded and split into chunks.

- The assistant uses **Azure OpenAI** (via `AzureOpenAI` client and `chat.completions.create`) to generate answers.

- Answers in QA phase are **grounded only in the provided sources**.  
  The prompt clearly instructs the model not to use general world knowledge and to admit uncertainty when the sources are not enough.

- Sensitive identifiers like `idNumber` and `hmoCardNumber` are **never sent** to the LLM in the QA step; only non‑sensitive context is used.

Overall, Part 2 shows a small but complete flow:  
from collecting the user’s details in chat, through confirming them, to answering medical questions using Azure OpenAI on top of local HTML knowledge.  

