import google.generativeai as genai
import os
from google.cloud import aiplatform

def test_gemini():
    try:
        # Set credentials
        key_path = r"C:\Projects\key\ng-project-102-fe2816abf8ee.json"
        os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = key_path
        
        # Initialize Vertex AI
        aiplatform.init(
            project="ng-project-102",
            location="us-central1",
            credentials=aiplatform.Credentials.from_service_account_file(key_path)
        )
        
        # Configure Gemini
        genai.configure(
            credentials=aiplatform.Credentials.from_service_account_file(key_path),
            project="ng-project-102",
            location="us-central1"
        )
        
        # Create model instance
        model = genai.GenerativeModel('gemini-pro')
        
        # Test prompt
        response = model.generate_content("Hello, how are you?")
        print("Response:", response.text)
        print("Test successful!")
        
    except Exception as e:
        print(f"Error: {str(e)}")
        print(f"Error type: {type(e)}")

if __name__ == "__main__":
    test_gemini() 