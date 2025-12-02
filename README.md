## Stock & News Assistant (Flask + Gemini + LangGraph)

This project is a web-based stock assistant that lets you:

- **Check live stock prices** (US and Indian `.NS` symbols) via Yahoo Finance (`yfinance`)
- **View recent news + sentiment** for a stock, with source links
- **Chat with an assistant** that:
  - Detects your intent (price vs. news vs. small talk)
  - Answers basic stock/finance-related questions
  - Politely declines non‑financial queries

Under the hood it uses **Google Gemini (Vertex AI)**, **LangGraph** for a multi‑agent workflow, and **Flask** for the web UI and API.

---

### 1. Features Overview

- **Modern web UI**
  - Main panel for symbol input and price results
  - Right‑side chat panel (about one‑fourth width) with typing indicator and styled messages
  - News panel with:
    - Dated bullet items
    - Highlighted key metrics
    - Source links (or “Undisclosed” if the link can’t be verified)

- **Agents (LangGraph)**
  - **Intent Classifier Agent**
    - Uses Gemini to classify each chat message as:
      - `STOCK_PRICE`
      - `STOCK_NEWS`
      - `CONVERSATION`
    - Extracts a stock symbol / company name when possible.
  - **Stock Price Agent**
    - Uses `yfinance` (Yahoo Finance) to fetch the latest close price.
    - Uses a **symbol lookup helper** (Gemini + Google Search on Yahoo results) when the user gives only a company name.
    - Responds in the format:  
      `Company Name (SYMBOL) : <currency><price>`  
      (₹ for `.NS`, $ otherwise).
  - **News Agent**
    - Uses Gemini + Google Search tools to:
      - Collect **recent (last 30 days)** news items for a stock
      - Summarize them into short bullet items
      - Compute an overall **Bullish / Bearish / Neutral** sentiment with reasoning
      - Return formatted HTML for the UI with news + sentiment + citations.
    - Includes a **Source Link Verifier** helper:
      - Extracts all news source URLs
      - Validates them (basic URL check + HEAD request + trusted domain check)
      - If links fail, retries once with feedback; if still bad, marks them as **“Undisclosed”** and disables the link.
  - **Conversation Agent**
    - Handles greetings and generic financial/stock‑related small talk.
    - Responds in a **single, polite line** (no long paragraphs).
    - Politely restricts itself to stock/finance topics for unrelated questions.

---

### 2. Project Structure

- `app.py`  
  Main Flask app plus LangGraph multi‑agent workflow:
  - HTTP endpoints for:
    - `/` – main web page
    - `/get_stock_price` – REST API for direct price lookup
    - `/process_message` – chat endpoint using the multi‑agent graph
  - Agent implementations:
    - Intent classifier, stock price, news, conversation, symbol lookup, link verifier.

- `templates/index.html`  
  Main HTML layout using a split screen:
  - Left: stock input, results, sample symbols
  - Right: chat window.

- `static/style.css`  
  Styling for:
  - Layout and typography
  - Chat bubbles
  - News container, sentiment badges, and loading indicator.

- `static/script.js`  
  Front‑end logic:
  - Sends AJAX requests to `/get_stock_price` and `/process_message`
  - Renders chat messages (plain text + HTML news blocks)
  - Shows/hides a loading animation while requests are in flight.

- `stock_checker.py`  
  Standalone **Tkinter** desktop app for quick symbol‑based price lookup (US + Indian symbols).

---

### 3. Prerequisites

- **Python** 3.10+ (tested with Python 3.12)
- A **Google Cloud project** with:
  - Vertex AI API enabled
  - Access to **Gemini 2.0 Flash (experimental)** in the chosen region (e.g. `us-central1`)
- A **service account key JSON** with appropriate Vertex AI permissions  
  (the code expects it at something like `C:\Projects\key\ng-project-102-XXXX.json` – adjust path in `app.py`).

---

### 4. Setup & Installation

From the project root (e.g. `C:\Projects\sa`):

```bash
python -m venv .venv
.venv\Scripts\activate  # on Windows PowerShell

pip install flask yfinance requests langgraph langchain-core google-cloud-aiplatform google-genai
```

> Note: The exact Google client package may be `google-genai` or `google-cloud-genai` depending on the SDK version you’re using. Use the same library you used in the working `trail.py` sample.

Configure the **service account key** path inside `app.py` wherever Gemini/Vertex AI is initialized, for example:

```python
key_path = r"C:\Projects\key\ng-project-102-XXXX.json"
os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = key_path
```

Make sure:
- The `project` ID and `location` in the Gemini client config match your GCP project.
- The service account has at least the Vertex AI User role.

---

### 5. Running the Web App

From the project root:

```bash
.venv\Scripts\activate
python app.py
```

Then open a browser and go to:

```text
http://127.0.0.1:5000/
```

You can:
- Type a **stock symbol** (e.g., `AAPL`, `MSFT`) in the main input and click **Check Price**.
- Use the **chat window** on the right to:
  - Ask “What is the price of AAPL?”
  - Ask “Show me the latest news on Tesla”
  - Say “Hi” or “Hello” and get a brief greeting.

---

### 6. Running the Tkinter Desktop App

To use the simple desktop price checker:

```bash
.venv\Scripts\activate
python stock_checker.py
```

Enter a stock symbol (e.g. `AAPL` or `RELIANCE.NS`) and click **Check Price**.

---

### 7. Notes & Limitations

- **Data sources**
  - Prices: Yahoo Finance via `yfinance` (may have slight delays vs. live exchange feed).
  - News: public web search via Gemini + Google Search tool; quality depends on what’s indexed.

- **Latency**
  - News + sentiment calls can take longer due to:
    - Web search
    - Link verification
    - Optional retry cycle for broken links.

- **Security**
  - Never commit your service account key JSON to source control.
  - In production, use environment variables or a secret manager instead of hard‑coding paths.

---

### 8. Extending the Project

Ideas for future improvements:

- Add **watchlists** and simple **portfolio tracking**.
- Cache recent price/news responses for popular symbols.
- Add more specialized agents (e.g., “Earnings Summary Agent”).
- Add authentication and user‑specific settings.


