from langchain_core.messages import HumanMessage, SystemMessage
from langgraph.graph import StateGraph, START, END
from pydantic import BaseModel
from langchain.chat_models import init_chat_model
from dotenv import load_dotenv
import os
import json
import logging
import asyncio
from fastmcp import Client  # Import FastMCP Client
from System_Prompt import system_prompt  # Import system prompt
from slack_bolt.async_app import AsyncApp
#from slack_bolt.adapter.socket_mode import AsyncSocketModeHandler
#from slack_sdk.socket_mode.aiohttp import asyncSocketModeHandler
from slack_bolt.adapter.socket_mode.aiohttp import AsyncSocketModeHandler
from System_Prompt_Output import SYSTEM_PROMPT_OUTPUT
from uipath import UiPath

# Load environment and configure logging
load_dotenv(".env")
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

UIPATH_URL = os.environ["UIPATH_URL"]
sdk=UiPath(base_url=UIPATH_URL)
# Initialize LLM
llm = init_chat_model("gemini-2.5-flash", model_provider="google_genai")

# MCP Server Configuration
MCP_URL = os.getenv("MCP_SERVER_URL")  # Must include /mcp
MCP_API_KEY = os.getenv("MCP_API_KEY")
print("MCP_SERVER_URL loaded:", MCP_URL is not None)
print("MCP_API_KEY loaded:", MCP_API_KEY is not None)

SLACK_BOT_TOKEN = os.getenv("SLACK_BOT_TOKEN")
SLACK_APP_TOKEN = os.getenv("SLACK_APP_TOKEN")

if not SLACK_BOT_TOKEN or not SLACK_APP_TOKEN:
    raise ValueError("Missing SLACK_BOT_TOKEN or SLACK_APP_TOKEN in environment")

app = AsyncApp(token=SLACK_BOT_TOKEN)

async def start_slack_listener():
    """Start the async Slack bot listener."""
    logger = app.logger
    logger.info("Starting Slack bot...")
    handler = AsyncSocketModeHandler(app, SLACK_APP_TOKEN)
    await handler.start_async()



@app.message("")
async def handle_message_events(say, body, logger):
    # Ignore bot messages
    message = body["event"]
    if message.get("subtype") == "bot_message":
        return

    user_input = message.get("text", "").strip()
    if not user_input:
        return

    logger.info(f"Received Slack message: {user_input}")

    # ✅ Call your async agent
    try:
        # Replace with your actual agent invocation
        result = await graph.ainvoke({"query": user_input})
        response = result["response"]
    except Exception as e:
        response = "Sorry, I couldn't process your request."
        print(f"Error: {e}")
        logger.error(f"Agent error: {e}")

    # ✅ Send response back to Slack
    await say(response)

async def run_agent(query: str) -> str:
    result = await graph.ainvoke({"query": query})
    return result["response"]

# State and Output Models
class GraphState(BaseModel):
    query: str
    tools: list = []
    selected_tool: str = None
    tool_args: dict = {}
    tool_result: dict = {}

class GraphOutput(BaseModel):
    response: str
    tool_used: str = None
    tool_result: dict = {}
print("GraphState and GraphOutput models defined.")
# --- Async Tool Interaction via FastMCP Client ---
async def listen_slack(state: GraphState):
    """Start Slack bot listener and wait for a message."""
    await start_slack_listener()  # Your existing function that starts Slack bot
    # This function suspends the graph until a slack message triggers your handlers
    # Returning empty or default state after Slack session ends (usually never ends)
    return {"query": ""}


async def get_tools_from_mcp():
    """Fetch all available tools using FastMCP Client."""
    if not MCP_URL:
        logger.error("MCP_SERVER_URL not set.")
        return []
    try:
        async with Client(MCP_URL,auth=MCP_API_KEY) as client:
            tools = await client.list_tools()
            print("Tools:"+str(tools))
            return tools
    except Exception as e:
        logger.error(f"Failed to fetch tools: {e}")
        return []

async def invoke_tool_on_mcp(tool_name: str, args: dict):
    """Invoke a tool using FastMCP Client."""
    try:
        async with Client(MCP_URL,auth=MCP_API_KEY) as client:
            result = await client.call_tool(tool_name, args)
            return {"success": True, "data": result}
    except Exception as e:
        logger.error(f"Tool invocation failed: {e}")
        return {"success": False, "error": str(e)}
    
async def create_purchase_order_action(payload):
    print("Creating purchase order with payload:", payload)
    response = await sdk.actions.create_async(
    title="Purchase Order Approval",
    data=payload,
    app_name="Purchase_Order_Approval_App",
    app_folder_path="Shared",
    app_version=4
    )
    print("Action Center response:", response)
    print("Task ID: "+str(response.key))
    return response.key

async def wait_for_action_outcome(task_key):
    while True:
        status = await sdk.actions.retrieve_async(action_key=task_key)
        print("Current action status: "+ str(status.status))
        print("Action label: "+str(status.action))
        if status.action in ["Approve", "Reject","Fail"]:
            break
        print("Waiting for user action...")
        await asyncio.sleep(5)  # Poll every 5 seconds
    return status.action



# --- LangGraph Nodes ---
async def fetch_tools(state: GraphState):
    """Fetch tools from MCP server."""
    logger.info("📋 Fetching tools...")
    tools = await get_tools_from_mcp()
    logger.info(f"✅ Found {len(tools)} tools")
    return {"tools": tools}

async def choose_tool(state: GraphState):
    """Ask LLM to select a tool and arguments."""
    if not state.tools:
        return {"selected_tool": None, "tool_args": {}, "tool_result": {"error": "No tools available"}}

    tools_text = "\n".join([f"- {t.name}: {t.description}" for t in state.tools])
    print("Tools Text:"+tools_text)
    print("User Query:"+state.query)
    prompt = (
        f"AVAILABLE_TOOLS:\n{tools_text}\n\n"
        f"USER_QUERY:\n{state.query}\n\n" 
    )
    print("Prompt:"+prompt)
    messages = [
        SystemMessage(content=system_prompt),
        HumanMessage(content=prompt)
    ]
    output = await llm.ainvoke(messages)
    text = output.content.strip()
    print("LLM Output:"+text)
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        start = text.find("{")
        end = text.rfind("}") + 1
        try:
            parsed = json.loads(text[start:end])
            print("Parsed JSON:"+str(parsed))
            tool_data = parsed.get("tool_call") or parsed
            tool_name = tool_data.get("tool")
            args = tool_data.get("args", {})
            print("selected_tool: " + tool_name + " tool_args: " + str(args))
            
        except:
            parsed = {"tool": None, "args": {}}

    return {
        "selected_tool": tool_name,
        "tool_args": args
        
    }

async def invoke_tool(state: GraphState):
    print("Tool args at invoke start"+str(state))
    """Invoke the selected tool using FastMCP Client."""
    if not state.selected_tool:
        return {"tool_result": {"message": "No tool selected"}}

    logger.info(f"🔧 Invoking: {state.selected_tool}")
    print("Tool args in invoke tool: "+str(state.tool_args))

    # Special case for Action Center
    if state.selected_tool == "create_purchase_order":
        result = await create_purchase_order_action(state.tool_args)
        print("Result from create_purchase_order_action: "+str(result))

        ActionOutcome=await wait_for_action_outcome(result)
        print("Action Outcome: "+str(ActionOutcome))

        if ActionOutcome=="Approve":
            print("User approved the PO. Proceeding to create purchase order.")

        if ActionOutcome in ["Reject","Fail"]: 
            return {"tool_result": {"success": False, "error": f"Action {ActionOutcome}"}}

    result = await invoke_tool_on_mcp(state.selected_tool, state.tool_args)
    return {"tool_result": result}

async def format_response(state: GraphState):
    """Format final response."""
    tool_name = state.selected_tool
    result = state.tool_result
    print("Tool result in format response: "+str(result))
    if not tool_name:
        response = "No suitable tool found for your request."
    elif not result.get("success"):
        response = f"❌ Execution failed: {result.get('error', 'Unknown error')}"
    else:
        data = result.get("data", "")
        #data_content = data.structured_content.get("result") if hasattr(data, "structured_content") else (data.data.result if hasattr(data, "data") else {})
        if hasattr(data, "structured_content") and data.structured_content is not None:
            data_content = data.structured_content.get("result", data.structured_content)
        elif hasattr(data, "data") and data.data is not None:
            data_content = data.data.result if hasattr(data.data, "result") else data.data
        elif hasattr(data, "content") and data.content:
            data_content = [json.loads(item.text) for item in data.content if item.type == "text"]
        else:
            data_content = {}

        response = f"✅ {tool_name} executed successfully:\n{json.dumps(data_content, indent=2)}"
        #response = f"✅ {tool_name} executed successfully:\n{json.dumps(data, indent=2)}"

    return {
        "response": response,
        "tool_used": tool_name,
        "tool_result": result
    }

async def generate_response_with_llm(state: GraphState):
    """Ask LLM to create response for user."""

    prompt = (
        f"User Query:\n{state.query}\n\n" 
        f"Tool Response:\n{state.tool_result}\n\n"
    )
    print("Output Prompt:"+prompt)
    messages = [
        SystemMessage(content=SYSTEM_PROMPT_OUTPUT),
        HumanMessage(content=prompt)
    ]
    output = await llm.ainvoke(messages)
    text = output.content.strip()
    print("LLM Output:"+text)
    return {
        "response": text
    }
# --- Build Graph ---
builder = StateGraph(GraphState, output=GraphOutput)

builder.add_node("fetch_tools", fetch_tools)
builder.add_node("choose_tool", choose_tool)
builder.add_node("invoke_tool", invoke_tool)
builder.add_node("format_response", format_response)
builder.add_node("generate_response_with_llm", generate_response_with_llm)


builder.add_edge(START, "fetch_tools")
builder.add_edge("fetch_tools", "choose_tool")
builder.add_edge("choose_tool", "invoke_tool")
builder.add_edge("invoke_tool", "format_response")
builder.add_edge("format_response", "generate_response_with_llm")
builder.add_edge("generate_response_with_llm", END)

graph = builder.compile()

# --- Example Execution ---
# async def main():
#     user_query = "What is the current stock level of Spark Plug?"
#     result = await graph.ainvoke({"query": user_query})
#     print("Response:", result["response"])
#     print("Tool Used:", result["tool_used"])

if __name__ == "__main__":
    import asyncio
    asyncio.run(start_slack_listener()) 
