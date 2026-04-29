import os
from offergraph.env import load_project_env
from offergraph.tools.profile_importer import profile_from_text

load_project_env()
try:
    print("Testing parse...")
    res = profile_from_text("我叫李雷，有3年Python经验，做过AI推荐系统。")
    print(res)
except Exception as e:
    import traceback
    traceback.print_exc()
