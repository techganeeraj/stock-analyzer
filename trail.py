from google import genai
from google.genai import types
import base64


def generate():
 client = genai.Client(
     vertexai=True,
     project="ng-project-102",
     location="us-central1",
 )




 model = "gemini-2.0-flash-exp"
 content = types.Content(
   role="user",
   parts=[
     types.Part(text="Find me the latest news on Facebook")
   ]
 )
 tools = [
   types.Tool(google_search=types.GoogleSearch())
 ]
 generate_content_config = types.GenerateContentConfig(
   temperature = 1,
   top_p = 0.95,
   max_output_tokens = 8192,
   response_modalities = ["TEXT"],
   safety_settings = [types.SafetySetting(
     category="HARM_CATEGORY_HATE_SPEECH",
     threshold="OFF"
   ),types.SafetySetting(
     category="HARM_CATEGORY_DANGEROUS_CONTENT",
     threshold="OFF"
   ),types.SafetySetting(
     category="HARM_CATEGORY_SEXUALLY_EXPLICIT",
     threshold="OFF"
   ),types.SafetySetting(
     category="HARM_CATEGORY_HARASSMENT",
     threshold="OFF"
   )],
   tools = tools,
 )


 for chunk in client.models.generate_content_stream(
   model = model,
   contents = [content],
   config = generate_content_config,
   ):
   if not chunk.candidates or not chunk.candidates[0].content.parts:
       continue
   print(chunk.text, end="")


generate()

