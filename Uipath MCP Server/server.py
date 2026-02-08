import math
from supabase import create_client
from typing import Any, Dict, List
from mcp.server.fastmcp import FastMCP
import os


from dotenv import load_dotenv
load_dotenv()
import logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)
logger.info("Starting MCP server...")
mcp = FastMCP("Inventory Management MCP Server")
try:
    from CreatePO import create_PO
    from ContextGrounding import perform_context_grounding
    logger.info("Custom modules imported successfully")
except Exception as e:
    logger.error(f"Import failed: {e}")
    raise
try:
    SUPABASE_URL = os.environ["SUPABASE_URL"]
    SUPABASE_KEY = os.environ["SUPABASE_KEY"]
    supabase = create_client(SUPABASE_URL, SUPABASE_KEY)
except Exception as e:
    logger.error(f"Supabase init failed: {e}")
    raise


@mcp.tool(description="Return stock details for a given Product_Name")
def check_stock(Product_Name: str) -> Dict[str, Any]:
    resp = supabase.table("Inventory_Stock").select("*").eq("Product_Name", Product_Name).limit(1).execute()
    rows = resp.data or []
    if not rows:
        raise ToolError(f"Part {Product_Name} not found")
    return rows[0]


@mcp.tool(description="Create a purchase order and return details")
def create_purchase_order(Product_Name: str) -> Dict[str, Any]: 
    result=create_PO(Product_Name)
    print("Create PO Result: "+str(result))
    return result




@mcp.tool(description="Perform context grounding using UiPath")
def context_grounding_tool(query: str) -> dict:
    results = perform_context_grounding(query)
    return results

print("Server.py executed")
# Run the server when the script is executed
if __name__ == "__main__":
    import asyncio
    asyncio.run(mcp.run_stdio_async())