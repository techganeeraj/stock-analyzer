from flask import Flask, render_template, request, jsonify
import yfinance as yf
from google import genai
from google.genai import types
from typing import Dict, List, TypedDict, Tuple
from langgraph.graph import StateGraph, END
from dataclasses import dataclass, field
import os
import json
import requests
from urllib.parse import urlparse
import re

app = Flask(__name__)

# Initialize Gemini
def init_gemini():
    try:
        return genai.Client(
            vertexai=True,
            project="ng-project-102",
            location="us-central1",
        )
    except Exception as e:
        print(f"Error initializing Gemini: {str(e)}")
        raise

class AgentState(TypedDict):
    messages: List[str]
    intent: str
    stock_symbol: str
    next_agent: str

def create_initial_state(message: str) -> AgentState:
    return AgentState(
        messages=[message],
        intent="",
        stock_symbol="",
        next_agent=""
    )

class ConversationAgent:
    def __init__(self, client):
        self.client = client
        self.model = "gemini-2.0-flash-exp"

    def handle_conversation(self, state: AgentState) -> AgentState:
        try:
            content = types.Content(
                role="user",
                parts=[
                    types.Part(text=f"""You are a friendly stock market assistant. Respond with a single, natural line:

Input: "{state['messages'][-1]}"

Guidelines:
1. Greetings:
   - Match the greeting style simply
   Examples:
   - "Hi! How can I help you today? 👋"
   - "Hello there! What can I help you find?"

2. Help questions:
   - Keep it brief and welcoming
   Example: "I can help you check stock prices and get company news. What interests you?"

3. Non-financial queries:
   - Polite, single-line redirect
   Example: "I can only help with stock market information - feel free to ask about any company's stock!"

4. General financial queries:
   - Brief acknowledgment and redirect
   Example: "I focus on stock market info - which company would you like to know about?"

Rules:
- Use only ONE sentence or short response
- Be polite and friendly
- Don't list capabilities unless specifically asked
- Keep emojis minimal (only for greetings)""")
                ]
            )

            config = types.GenerateContentConfig(
                temperature=0.2,
                top_p=0.95,
                max_output_tokens=1024
            )

            response = self.client.models.generate_content(
                model=self.model,
                contents=[content],
                config=config
            )
            
            state['messages'].append(response.text)
            state['next_agent'] = "end"
            
        except Exception as e:
            print(f"Error in conversation: {str(e)}")
            state['messages'].append("Hi there! How can I help you today? 👋")
            
        return state

class IntentClassifierAgent:
    def __init__(self, client):
        self.client = client
        self.model = "gemini-2.0-flash-exp"

    def classify_intent(self, state: AgentState) -> AgentState:
        try:
            content = types.Content(
                role="user",
                parts=[
                    types.Part(text=f"""You are a stock market assistant. Classify this message's intent:

Input: "{state['messages'][-1]}"

Instructions:
1. For stock price queries (price, value, worth):
   - Set intent to "STOCK_PRICE"
   - Extract stock symbol
   Example: "What's AAPL's price?" → {{"intent": "STOCK_PRICE", "stock_symbol": "AAPL"}}

2. For news queries (news, updates, information):
   - Set intent to "STOCK_NEWS"
   - Extract stock symbol
   Example: "Tell me news about Tesla" → {{"intent": "STOCK_NEWS", "stock_symbol": "TSLA"}}

3. For greetings or general queries (hi, hello, help):
   - Set intent to "CONVERSATION"
   - No stock symbol needed
   Example: "Hi, how can you help me?" → {{"intent": "CONVERSATION", "stock_symbol": ""}}

4. For unclear or non-financial queries:
   - Set intent to "CONVERSATION"
   Example: "What's the weather?" → {{"intent": "CONVERSATION", "stock_symbol": ""}}

Respond with ONLY a JSON object:
{{"intent": "STOCK_PRICE|STOCK_NEWS|CONVERSATION", "stock_symbol": "SYMBOL"}}""")
                ]
            )

            print(f"\nProcessing message: {state['messages'][-1]}")
            response = self.client.models.generate_content(
                model=self.model,
                contents=[content]
            )
            print(f"Raw Gemini response: {response.text}")
            
            # Clean the response text to ensure it's valid JSON
            cleaned_response = response.text.strip()
            if cleaned_response.startswith('```') and cleaned_response.endswith('```'):
                cleaned_response = cleaned_response[3:-3].strip()
            if cleaned_response.startswith('json'):
                cleaned_response = cleaned_response[4:].strip()
                
            print(f"Cleaned response: {cleaned_response}")
            
            try:
                result = json.loads(cleaned_response)
                print(f"Parsed JSON: {result}")
            except json.JSONDecodeError as e:
                print(f"JSON parsing error: {e}")
                result = {"intent": "UNKNOWN", "stock_symbol": ""}
            
            state['intent'] = result.get("intent", "UNKNOWN")
            state['stock_symbol'] = result.get("stock_symbol", "")
            state['next_agent'] = {
                "STOCK_PRICE": "get_price",
                "STOCK_NEWS": "get_news",
                "CONVERSATION": "converse"
            }.get(state['intent'], "end")
            
            # Add a confirmation message
            if state['intent'] == "STOCK_PRICE":
                state['messages'].append(f"Looking up the current stock price for {state['stock_symbol']}")
            elif state['intent'] == "STOCK_NEWS":
                state['messages'].append(f"Searching for recent news about {state['stock_symbol']}")
            else:
                state['messages'].append("I'm not sure what you're asking for. Try asking something like 'What's the price of AAPL?' or 'Tell me news about Tesla'")
            
        except Exception as e:
            print(f"Error in intent classification: {str(e)}")
            state['intent'] = "CONVERSATION"
            state['next_agent'] = "converse"
            state['messages'].append("I'm sorry, I couldn't understand your request. How can I help you with stocks today?")
            
        return state

class SymbolLookupAgent:
    def __init__(self, client):
        self.client = client
        self.model = "gemini-2.0-flash-exp"

    def find_symbol(self, company_name: str) -> str:
        try:
            content = types.Content(
                role="user",
                parts=[
                    types.Part(text=f"""Search for the stock symbol of this company on Yahoo Finance:
Company: {company_name}

Instructions:
1. Search specifically on Yahoo Finance for the stock symbol
2. Look for patterns like:
   - "{company_name} (SYMBOL)" format
   - "SYMBOL: XXX" format
   - Stock symbols are usually 1-5 letters
3. For Indian companies, add .NS suffix
4. Return ONLY the symbol if found, or "NOT_FOUND" if unclear

Example responses:
- "AAPL" for Apple
- "GOOGL" for Google
- "RELIANCE.NS" for Reliance Industries
- "NOT_FOUND" if company symbol cannot be determined

Respond with ONLY the symbol or NOT_FOUND, nothing else.""")
                ]
            )

            tools = [types.Tool(google_search=types.GoogleSearch())]
            config = types.GenerateContentConfig(
                temperature=0.1,
                top_p=0.95,
                max_output_tokens=100,
                tools=tools,
            )

            response = self.client.models.generate_content(
                model=self.model,
                contents=[content],
                config=config
            )
            
            symbol = response.text.strip().upper()
            return symbol if symbol != "NOT_FOUND" else ""
            
        except Exception as e:
            print(f"Error in symbol lookup: {str(e)}")
            return ""

class SourceLinkVerifierAgent:
    def __init__(self):
        self.valid_domains = {
            'reuters.com', 'bloomberg.com', 'finance.yahoo.com', 
            'cnbc.com', 'marketwatch.com', 'fool.com',
            'investing.com', 'wsj.com', 'ft.com'
        }
        
    def extract_links(self, html_content: str) -> List[str]:
        """Extract all source URLs from the news HTML content."""
        pattern = r'<a href="([^"]+)"[^>]*class=\'news-source\''
        return re.findall(pattern, html_content)
    
    def verify_link(self, url: str) -> Tuple[bool, str]:
        """Verify if a link is valid and accessible."""
        try:
            # Basic URL validation
            parsed = urlparse(url)
            if not parsed.scheme or not parsed.netloc:
                return False, "Invalid URL format"
            
            # Check if domain is from trusted sources
            domain = parsed.netloc.lower()
            if not any(trusted in domain for trusted in self.valid_domains):
                return False, f"Domain {domain} not in trusted sources"
            
            # Try accessing the URL
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
            }
            response = requests.head(url, headers=headers, timeout=5, allow_redirects=True)
            
            if response.status_code == 200:
                return True, "Valid"
            else:
                return False, f"HTTP status code: {response.status_code}"
                
        except requests.RequestException as e:
            return False, f"Connection error: {str(e)}"
        except Exception as e:
            return False, f"Verification error: {str(e)}"

class StockPriceAgent:
    def __init__(self, client):
        self.client = client
        self.symbol_lookup = SymbolLookupAgent(client)

    def get_price(self, state: AgentState) -> AgentState:
        try:
            symbol = state['stock_symbol']
            
            # If no symbol, try to find it
            if not symbol:
                company_name = state['messages'][-1]  # Use the last message as company name
                symbol = self.symbol_lookup.find_symbol(company_name)
                if not symbol:
                    state['messages'].append(f"Sorry, I couldn't find a stock symbol for that company. Please try with the exact company name or provide the stock symbol directly.")
                    return state
                state['stock_symbol'] = symbol
            
            stock = yf.Ticker(symbol)
            today_data = stock.history(period='1d')
            
            if today_data.empty:
                state['messages'].append(f"No data available for symbol: {symbol}")
                return state
                
            current_price = today_data['Close'][0]
            company_name = stock.info.get('longName', symbol)
            currency_symbol = "₹" if symbol.endswith(".NS") else "$"
            
            # New format: Company name (SYMBOL) : PRICE
            response = f"{company_name} ({symbol}) : {currency_symbol}{current_price:.2f}"
            state['messages'].append(response)
            
        except Exception as e:
            state['messages'].append(f"Error fetching stock price: {str(e)}")
        
        return state

class NewsAgent:
    def __init__(self, client):
        self.client = client
        self.model = "gemini-2.0-flash-exp"
        self.link_verifier = SourceLinkVerifierAgent()
        self.max_retries = 1  # Maximum 2 retries (total 3 attempts)

    def get_news(self, state: AgentState) -> AgentState:
        try:
            for attempt in range(self.max_retries + 1):
                print(f"\nAttempt {attempt + 1}/{self.max_retries + 1} to get news with valid links")
                
                # Get news content
                response = self._get_news_content(state['stock_symbol'])
                
                # Verify all links
                links = self.link_verifier.extract_links(response.text)
                invalid_links = []
                
                print(f"Verifying {len(links)} news source links...")
                for link in links:
                    is_valid, reason = self.link_verifier.verify_link(link)
                    if not is_valid:
                        print(f"Invalid link found: {link} - Reason: {reason}")
                        invalid_links.append((link, reason))
                
                if not invalid_links:
                    print("✓ All links verified successfully")
                    state['messages'].append(response.text)
                    return state
                
                if attempt < self.max_retries:
                    print(f"! Attempt {attempt + 1} had {len(invalid_links)} invalid links. Retrying...")
                    response = self._correct_links(state['stock_symbol'], invalid_links)
                else:
                    print(f"X Max retries ({self.max_retries}) reached. Replacing invalid links with 'Undisclosed'")
                    # Replace invalid links with "Undisclosed" text
                    modified_content = response.text
                    for invalid_link, _ in invalid_links:
                        # Replace the entire anchor tag containing the invalid link
                        modified_content = re.sub(
                            f'<a href="{invalid_link}"[^>]*>.*?</a>',
                            '<span class="news-source-disabled">Undisclosed</span>',
                            modified_content
                        )
                    state['messages'].append(modified_content)
                    
            return state
            
        except Exception as e:
            print(f"Error in news fetching: {str(e)}")
            state['messages'].append(f"Error fetching recent news: {str(e)}")
            return state

    def _get_news_content(self, symbol: str) -> types.GenerateContentResponse:
        """Get initial news content."""
        content = types.Content(
            role="user",
            parts=[
                types.Part(text=f"""Find, summarize, and analyze the latest news about {symbol} stock or company from the past 30 days only.

Instructions:
1. Find 3-4 recent significant news items from the LAST 30 DAYS ONLY
2. For each news item:
   - Include the exact date (must be within the last 30 days)
   - Format date as "MMM DD, YYYY" (e.g., "Mar 14, 2024")
   - Provide a concise 2-3 sentence summary
   - Highlight key numbers or statistics in <strong> tags
   - Include the source URL as a citation
   - Skip any news older than 30 days
3. At the end:
   - Provide a brief overall summary of recent developments
   - Analyze the current sentiment (Bullish/Bearish/Neutral) based on recent news only
4. Format the response in HTML with this structure:

<div class='news-container'>
    <h3 class='news-header'>Latest News for [Company Name] (Last 30 Days)</h3>
    <ul class='news-list'>
        <li class='news-item'>
            <span class='news-date'>[Recent Date within 30 days]</span>
            <p class='news-summary'>[Concise Summary with <strong>key metrics</strong>]</p>
            <a href="[SOURCE_URL]" class='news-source' target="_blank">Source</a>
        </li>
        <!-- Repeat for each recent news item -->
    </ul>
    
    <div class='news-analysis'>
        <h4>Key Takeaways</h4>
        <p class='summary'>[Overall summary of recent developments]</p>
        
        <div class='sentiment-analysis'>
            <h4>Current Market Sentiment</h4>
            <p class='sentiment'><span class='sentiment-badge'>[BULLISH/BEARISH/NEUTRAL]</span></p>
            <p class='sentiment-reason'>[Explanation based on recent news]</p>
        </div>
    </div>
</div>

Rules:
- Only include news from the last 30 days
- Format dates consistently as "MMM DD, YYYY"
- If no recent news found, state "No significant news in the past 30 days"
- Base sentiment analysis only on recent developments
- Keep summaries focused on current impacts
- Include source URLs for verification""")
            ]
        )

        tools = [types.Tool(google_search=types.GoogleSearch())]
        config = types.GenerateContentConfig(
            temperature=1,
            top_p=0.95,
            max_output_tokens=8192,
            tools=tools,
        )

        return self.client.models.generate_content(
            model=self.model,
            contents=[content],
            config=config
        )

    def _correct_links(self, symbol: str, invalid_links: List[Tuple[str, str]]) -> types.GenerateContentResponse:
        """Request correction of invalid links."""
        invalid_links_str = "\n".join([f"- {link}: {reason}" for link, reason in invalid_links])
        
        content = types.Content(
            role="user",
            parts=[
                types.Part(text=f"""Find, summarize, and analyze the latest news about {symbol} stock or company from the past 30 days only.
The previous response had invalid source links:
{invalid_links_str}

Please provide the news summary again with valid, accessible URLs from trusted financial news sources (Reuters, Bloomberg, Yahoo Finance, CNBC, MarketWatch).

Use the same format as before, but ensure all source URLs are:
1. Complete URLs (starting with https://)
2. From trusted financial news websites
3. Currently accessible
4. Directly linked to the specific news article

... [Rest of the previous prompt remains the same] ...""")
            ]
        )

        tools = [types.Tool(google_search=types.GoogleSearch())]
        config = types.GenerateContentConfig(
            temperature=1,
            top_p=0.95,
            max_output_tokens=8192,
            tools=tools,
        )

        return self.client.models.generate_content(
            model=self.model,
            contents=[content],
            config=config
        )

# Initialize the Gemini client
gemini_client = init_gemini()

def create_agent_graph():
    # Initialize agents with the Gemini client
    intent_agent = IntentClassifierAgent(gemini_client)
    price_agent = StockPriceAgent(gemini_client)
    news_agent = NewsAgent(gemini_client)  # Link verification is handled internally
    conversation_agent = ConversationAgent(gemini_client)
    
    # Create workflow graph
    workflow = StateGraph(AgentState)
    
    # Add nodes with different names
    workflow.add_node("classify_intent", intent_agent.classify_intent)
    workflow.add_node("get_price", price_agent.get_price)
    workflow.add_node("get_news", news_agent.get_news)
    workflow.add_node("converse", conversation_agent.handle_conversation)
    
    # Define conditional edges
    def router(state: AgentState) -> str:
        if state['next_agent'] == "get_price":
            return "get_price"
        elif state['next_agent'] == "get_news":
            return "get_news"
        elif state['next_agent'] == "converse":
            return "converse"
        return END
    
    # Add conditional edges
    workflow.add_conditional_edges(
        "classify_intent",
        router
    )
    
    # Add remaining edges
    workflow.add_edge("get_price", END)
    workflow.add_edge("get_news", END)
    workflow.add_edge("converse", END)
    
    # Set entry point
    workflow.set_entry_point("classify_intent")
    
    return workflow.compile()

# Initialize the agent graph
agent_graph = create_agent_graph()

@app.route('/process_message', methods=['POST'])
def process_message():
    try:
        message = request.json['message']
        print(f"\n=== New Message ===")
        print(f"Received message: {message}")
        
        # Initialize state using the helper function
        state = create_initial_state(message)
        
        # Run the agent graph with invoke
        final_state = agent_graph.invoke(state)
        print(f"Final state: {final_state}")
        print(f"Intent: {final_state['intent']}")
        print(f"Stock Symbol: {final_state['stock_symbol']}")
        print(f"Next Agent: {final_state['next_agent']}")
        print(f"Messages: {final_state['messages']}")
        
        # Get all messages after the initial one
        response_messages = final_state['messages'][1:]
        
        if not response_messages:
            return jsonify({
                'response': "I apologize, but I couldn't process your request. Please try asking about a stock price or news.",
                'success': True
            })
        
        return jsonify({
            'response': response_messages[-1],
            'success': True
        })
        
    except Exception as e:
        print(f"Error processing message: {str(e)}")
        return jsonify({
            'error': str(e),
            'success': False
        })

@app.route('/')
def home():
    return render_template('index.html')

@app.route('/get_stock_price', methods=['POST'])
def get_stock_price():
    try:
        symbol = request.json['symbol'].strip().upper()
        
        if not symbol:
            return jsonify({'error': 'Please enter a company symbol'})
        
        stock = yf.Ticker(symbol)
        today_data = stock.history(period='1d')
        
        if today_data.empty:
            return jsonify({'error': f'No data available for symbol: {symbol}'})
            
        current_price = today_data['Close'][0]
        
        try:
            company_name = stock.info['longName']
        except:
            company_name = symbol
        
        currency_symbol = "₹" if symbol.endswith(".NS") else "$"
        
        # New format: Company name (SYMBOL) : PRICE
        formatted_price = f"{company_name} ({symbol}) : {currency_symbol}{current_price:.2f}"
        
        return jsonify({
            'company': company_name,
            'price': formatted_price,
            'success': True
        })
        
    except Exception as e:
        error_msg = str(e)
        if "HTTP Error 404" in error_msg:
            error_msg = f"Invalid stock symbol: {symbol}"
        elif "JSON" in error_msg:
            error_msg = "Error connecting to the server. Please try again."
        
        return jsonify({'error': error_msg})

if __name__ == '__main__':
    app.run(debug=True) 