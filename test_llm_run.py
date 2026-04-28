import os
from dotenv import load_dotenv

load_dotenv()
print("API_KEY loaded:", os.getenv("OPENAI_API_KEY"))
from offergraph.agents.llm import get_llm_provider
print("Provider:", get_llm_provider())

from offergraph.cli import demo
try:
    demo(approve_all=True, save=False)
except Exception as e:
    print(f"ERROR: {type(e).__name__}: {e}")
