from dotenv import load_dotenv
from openai import OpenAI
import os

load_dotenv()

client = OpenAI(
    api_key=os.getenv("OPENAI_API_KEY"),
    base_url=os.getenv("OPENAI_BASE_URL")
)

response = client.responses.create(
    model="openrouter/auto",
    input="Say hello in one short sentence."
)

print(response.output_text)

