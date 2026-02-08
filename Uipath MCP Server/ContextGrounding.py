from uipath import UiPath
import os 
from dotenv import load_dotenv
load_dotenv()


UIPATH_URL = os.environ["UIPATH_URL"]
UIPATH_ACCESS_TOKEN = os.environ.get("UIPATH_ACCESS_TOKEN")
print(UIPATH_URL)
sdk=UiPath(base_url=UIPATH_URL)
def perform_context_grounding(query: str) -> dict:
    # Example: use UiPathSDK for grounding
    results = sdk.context_grounding.search(
    name="InventoryKnowledge_Index",
    query=query,
    number_of_results=2
    )
    return results
print("ContextGrounding.py executed")