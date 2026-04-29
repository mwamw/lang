import os
from offergraph.env import load_project_env
from offergraph.agents.llm import get_llm_provider
from offergraph.schemas import CandidateProfile

load_project_env()
try:
    print("Testing complete directly...")
    llm = get_llm_provider()
    print("Using llm provider:", type(llm).__name__)
    if hasattr(llm, "model"):
        print("Model:", llm.model)
        print("Base URL:", llm.base_url)
    
    raw = llm.complete(
        "Parse the following candidate profile text into JSON:\n\n我叫李雷，有3年Python经验，做过AI推荐系统。", 
        system="You are an expert HR agent parsing raw resume text into structured JSON. Return ONLY valid JSON.",
        json_model=CandidateProfile
    )
    print("Raw output:", repr(raw))
except Exception as e:
    import traceback
    traceback.print_exc()
