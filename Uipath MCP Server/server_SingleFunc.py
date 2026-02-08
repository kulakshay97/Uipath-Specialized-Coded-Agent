import math
from supabase import create_client
from typing import Any, Dict, List
from mcp.server.fastmcp import FastMCP
import os
from dotenv import load_dotenv
load_dotenv()
mcp = FastMCP("Advanced Math Operations Server")

SUPABASE_URL = os.environ["SUPABASE_URL"]
SUPABASE_KEY = os.environ["SUPABASE_KEY"]
supabase = create_client(SUPABASE_URL, SUPABASE_KEY)

mcp = FastMCP("Inventory MCP Server")

@mcp.tool(description="Return stock details for a given part number")
def check_stock(part_number: str) -> dict:
    resp = supabase.table("inventory").select("*").eq("part_number", part_number).limit(1).execute()
    rows = resp.data or []
    if not rows:
        raise ToolError(f"Part {part_number} not found")
    return rows[0]
print("Server.py executed")


# Run the server when the script is executed
if __name__ == "__main__":
    mcp.run()
