import tkinter as tk
from tkinter import ttk, messagebox
import yfinance as yf

class StockCheckerApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Stock Price Checker")
        self.root.geometry("500x450")  # Made window larger for more symbols
        
        # Create and configure main frame
        self.main_frame = ttk.Frame(self.root, padding="20")
        self.main_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        # Common symbols label
        common_symbols = """US Stocks:
AAPL (Apple)
MSFT (Microsoft)
GOOGL (Google)
AMZN (Amazon)
META (Meta/Facebook)

Indian Stocks (Add .NS):
RELIANCE.NS (Reliance Industries)
TCS.NS (Tata Consultancy)
INFY.NS (Infosys)
HDFCBANK.NS (HDFC Bank)
ICICIBANK.NS (ICICI Bank)
BHARTIARTL.NS (Bharti Airtel)
WIPRO.NS (Wipro)
ITC.NS (ITC Limited)
TATAMOTORS.NS (Tata Motors)
SBIN.NS (State Bank of India)"""

        ttk.Label(self.main_frame, text=common_symbols, justify=tk.LEFT).grid(row=0, column=0, sticky=tk.W, pady=(0,10))
        
        # Note about Indian stocks
        note_text = "Note: For Indian stocks, add .NS after the symbol (e.g., RELIANCE.NS)"
        ttk.Label(self.main_frame, text=note_text, foreground='dark green').grid(row=1, column=0, sticky=tk.W, pady=(0,10))
        
        # Company name label and entry
        ttk.Label(self.main_frame, text="Enter Company Symbol:").grid(row=2, column=0, sticky=tk.W)
        self.company_var = tk.StringVar()
        self.company_entry = ttk.Entry(self.main_frame, textvariable=self.company_var)
        self.company_entry.grid(row=3, column=0, sticky=(tk.W, tk.E), pady=5)
        
        # Check price button
        ttk.Button(self.main_frame, text="Check Price", command=self.get_stock_price).grid(row=4, column=0, pady=10)
        
        # Result label
        self.result_var = tk.StringVar()
        self.result_label = ttk.Label(self.main_frame, textvariable=self.result_var, wraplength=450)
        self.result_label.grid(row=5, column=0, pady=10)

    def get_stock_price(self):
        try:
            # Get the stock symbol
            symbol = self.company_var.get().strip().upper()
            
            if not symbol:
                messagebox.showerror("Error", "Please enter a company symbol")
                return
            
            # Create a Ticker object
            stock = yf.Ticker(symbol)
            
            # Get the current price using history
            today_data = stock.history(period='1d')
            if today_data.empty:
                raise Exception(f"No data available for symbol: {symbol}. Please check if the symbol is correct.")
                
            current_price = today_data['Close'][0]
            
            # Try to get company name, use symbol if not available
            try:
                company_name = stock.info['longName']
            except:
                company_name = symbol
            
            # Determine currency symbol based on stock exchange
            currency_symbol = "₹" if symbol.endswith(".NS") else "$"
            
            # Update result label
            self.result_var.set(f"Company: {company_name}\nCurrent Stock Price: {currency_symbol}{current_price:.2f}")
            
        except Exception as e:
            error_msg = str(e)
            if "HTTP Error 404" in error_msg:
                error_msg = f"Invalid stock symbol: {symbol}\nPlease check the symbol from the list above."
            elif "JSON" in error_msg:
                error_msg = "Error connecting to the server. Please try again."
            
            messagebox.showerror("Error", f"Unable to fetch stock price.\n{error_msg}")
            self.result_var.set("")

def main():
    root = tk.Tk()
    app = StockCheckerApp(root)
    root.mainloop()

if __name__ == "__main__":
    main() 