async function checkStock(symbol) {
    const resultDiv = document.getElementById('result');
    
    try {
        addLoadingMessage();  // Show loading animation
        
        const response = await fetch('/get_stock_price', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({ symbol: symbol })
        });
        
        const data = await response.json();
        
        removeLoadingMessage();  // Remove loading animation
        
        if (data.error) {
            resultDiv.innerHTML = `<div class="error">${data.error}</div>`;
            addMessage('bot', `Error: ${data.error}`);
        } else {
            resultDiv.innerHTML = `
                <div class="success">
                    <p>Company: ${data.company}</p>
                    <p>Current Price: ${data.price}</p>
                </div>`;
            addMessage('bot', `${data.company}'s current price is ${data.price}`);
        }
    } catch (error) {
        removeLoadingMessage();  // Remove loading animation on error
        resultDiv.innerHTML = `<div class="error">Error connecting to server</div>`;
        addMessage('bot', 'Sorry, there was an error connecting to the server');
    }
}

function addMessage(type, text) {
    const chatMessages = document.getElementById('chatMessages');
    const messageDiv = document.createElement('div');
    messageDiv.className = `message ${type}`;
    
    // Clean the text: remove markdown code blocks and trailing backticks
    let cleanText = text;
    if (text.includes('```')) {
        cleanText = text.replace(/```html|```/g, '').trim();  // Remove both ```html and ``` markers
    }
    cleanText = cleanText.replace(/`+$/, '').trim();  // Remove any trailing backticks
    
    // Check if the message contains HTML
    if (cleanText.includes('<div class="news-container"') || 
        cleanText.includes("<div class='news-container'")) {
        messageDiv.innerHTML = cleanText;  // Render as HTML
        
        // Add sentiment badge colors dynamically
        const badge = messageDiv.querySelector('.sentiment-badge');
        if (badge) {
            const sentiment = badge.textContent.trim().toUpperCase();
            if (sentiment.includes('BULLISH')) {
                badge.style.backgroundColor = '#d4edda';
                badge.style.color = '#155724';
            } else if (sentiment.includes('BEARISH')) {
                badge.style.backgroundColor = '#f8d7da';
                badge.style.color = '#721c24';
            } else if (sentiment.includes('NEUTRAL')) {
                badge.style.backgroundColor = '#fff3cd';
                badge.style.color = '#856404';
            }
        }
    } else {
        messageDiv.textContent = cleanText;  // Render as plain text
    }
    
    chatMessages.appendChild(messageDiv);
    chatMessages.scrollTop = chatMessages.scrollHeight;
}

function addLoadingMessage() {
    const chatMessages = document.getElementById('chatMessages');
    const loadingDiv = document.createElement('div');
    loadingDiv.className = 'message bot loading-message';
    loadingDiv.id = 'loadingMessage';
    loadingDiv.innerHTML = `
        Processing
        <div class="loading">
            <div></div>
            <div></div>
            <div></div>
            <div></div>
        </div>
    `;
    chatMessages.appendChild(loadingDiv);
    chatMessages.scrollTop = chatMessages.scrollHeight;
}

function removeLoadingMessage() {
    const loadingMessage = document.getElementById('loadingMessage');
    if (loadingMessage) {
        loadingMessage.remove();
    }
}

async function processUserMessage(message) {
    try {
        addLoadingMessage();  // Show loading animation
        
        const response = await fetch('/process_message', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({ message: message })
        });
        
        const data = await response.json();
        
        removeLoadingMessage();  // Remove loading animation
        
        if (data.success) {
            addMessage('bot', data.response);
        } else {
            addMessage('bot', `Error: ${data.error}`);
        }
    } catch (error) {
        removeLoadingMessage();  // Remove loading animation on error
        addMessage('bot', 'Sorry, there was an error processing your request');
    }
}

function sendMessage() {
    const input = document.getElementById('chatInput');
    const message = input.value.trim();
    
    if (message) {
        addMessage('user', message);
        processUserMessage(message);
        input.value = '';
    }
}

// Click handlers
function handleMainSearch() {
    const symbol = document.getElementById('stockSymbol').value;
    if (symbol) {
        checkStock(symbol);
    }
}

// Enter key functionality
document.getElementById('stockSymbol').addEventListener('keypress', function(e) {
    if (e.key === 'Enter') {
        handleMainSearch();
    }
});

document.getElementById('chatInput').addEventListener('keypress', function(e) {
    if (e.key === 'Enter') {
        sendMessage();
    }
}); 