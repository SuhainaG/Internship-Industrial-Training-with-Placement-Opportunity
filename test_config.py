# test_config.py
import os
from dotenv import load_dotenv

load_dotenv()

print("Environment variables:")
print(f"OPENAI_API_KEY: {'*' * 10 if os.getenv('OPENAI_API_KEY') else 'Not set'}")
print(f"MONGODB_URI: {os.getenv('MONGODB_URI', 'Not set')}")
print(f"SECRET_KEY: {'*' * 10 if os.getenv('SECRET_KEY') else 'Not set'}")

# Test OpenAI import
try:
    import openai
    openai.api_key = os.getenv('OPENAI_API_KEY')
    print("OpenAI import successful")
except Exception as e:
    print(f"OpenAI import error: {e}")