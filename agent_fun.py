# agent_fun.py
import asyncio
import json
import sys
from typing import Dict, Any, List
from contextlib import AsyncExitStack

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from ollama import chat

# Use a smaller, faster model that works with less RAM
MODEL = "qwen2.5:3b"  # Only needs ~2GB RAM vs 7GB for mistral

SYSTEM = (
    "You are Weekend Wizard. Output ONLY valid JSON.\n"
    "\n"
    "To call a tool: {\"action\":\"tool_name\",\"args\":{...}}\n"
    "To finish: {\"action\":\"final\",\"answer\":\"your response\"}\n"
    "\n"
    "Available tools:\n"
    "- get_weather: latitude, longitude\n"
    "- book_recs: topic, limit\n"
    "- random_joke: (no args)\n"
    "- random_dog: (no args)\n"
    "- trivia: (no args)\n"
    "\n"
    "Output ONLY the JSON. No extra text."
)

def llm_json(messages: List[Dict[str, str]]) -> Dict[str, Any]:
    """Call LLM and parse JSON response."""
    print("🤔 Thinking...", end=" ", flush=True)
    
    try:
        resp = chat(
            model=MODEL,
            messages=messages,
            options={
                "temperature": 0.1,
                "num_predict": 150,
                "stop": ["\n\n"]
            },
            format="json"  # Force JSON output
        )
        txt = resp["message"]["content"].strip()
        print("✓")
        
        # Extract JSON if needed
        if "{" in txt and "}" in txt:
            start = txt.find("{")
            end = txt.rfind("}") + 1
            txt = txt[start:end]
        
        parsed = json.loads(txt)
        
        # Validate
        if "action" not in parsed:
            print(f"⚠️  No action field in: {txt[:100]}")
            return {"action": "final", "answer": "I need to rethink that."}
        
        return parsed
        
    except Exception as e:
        print(f"✗ Error: {e}")
        
        # Handle memory errors
        if "system memory" in str(e).lower():
            print("\n❌ Not enough RAM! Please run: ollama pull qwen2.5:3b")
            return {"action": "final", "answer": "Model requires more memory. Please use a smaller model like qwen2.5:3b"}
        
        # Check if txt exists
        try:
            local_txt = txt
        except:
            print("📄 No response received from model")
            return {"action": "final", "answer": "Error communicating with AI model."}
        
        print(f"📄 Raw: {local_txt[:150]}...")
        
        # Last resort
        return {"action": "final", "answer": "I had trouble processing that. Please try rephrasing."}

async def main():
    server_path = sys.argv[1] if len(sys.argv) > 1 else "server_fun.py"
    exit_stack = AsyncExitStack()
    
    print("🧙 Weekend Wizard Starting...")
    print("=" * 60)
    print(f"🤖 Using model: {MODEL}")
    print("=" * 60)
    
    # Check if model is available
    try:
        from ollama import list as ollama_list
        models = [m['name'] for m in ollama_list().get('models', [])]
        if not any(MODEL in m for m in models):
            print(f"⚠️  Model {MODEL} not found!")
            print(f"📥 Please run: ollama pull {MODEL}")
            return
    except:
        pass
    
    # Connect to MCP server
    try:
        stdio = await exit_stack.enter_async_context(
            stdio_client(StdioServerParameters(command="python", args=[server_path]))
        )
        r_in, w_out = stdio
        session = await exit_stack.enter_async_context(ClientSession(r_in, w_out))
        await session.initialize()
    except Exception as e:
        print(f"❌ Failed to start MCP server: {e}")
        return

    # List available tools
    tools = (await session.list_tools()).tools
    tool_index = {t.name: t for t in tools}
    print(f"✅ Connected to MCP server")
    print(f"🔧 Available tools: {', '.join(tool_index.keys())}")
    print("=" * 60)
    print("\nType 'exit' or 'quit' to end.\n")

    history = [{"role": "system", "content": SYSTEM}]
    
    try:
        while True:
            user_input = input("🧑 You: ").strip()
            if not user_input or user_input.lower() in {"exit", "quit"}:
                print("\n👋 Goodbye!")
                break
            
            history.append({"role": "user", "content": user_input})
            print()
            
            # Agentic loop
            for step in range(8):
                print(f"[Step {step+1}]", end=" ")
                
                try:
                    decision = llm_json(history)
                except Exception as e:
                    print(f"❌ Error: {e}")
                    break
                
                action = decision.get("action", "")
                
                # Check if done
                if action == "final":
                    answer = decision.get("answer", "No answer provided.")
                    print(f"\n🧙 Weekend Wizard:\n{answer}\n")
                    history.append({"role": "assistant", "content": answer})
                    break
                
                # Execute tool
                args = decision.get("args", {})
                if action not in tool_index:
                    error = f"Unknown tool: {action}"
                    print(f"⚠️  {error}")
                    history.append({"role": "assistant", "content": f"[error] {error}"})
                    continue
                
                print(f"🔧 {action}({args})")
                
                try:
                    result = await session.call_tool(action, args)
                    payload = result.content[0].text if result.content else result.model_dump_json()
                    print(f"   ✅ Result: {payload[:100]}...")
                    history.append({
                        "role": "assistant",
                        "content": f"[tool:{action}] {payload}"
                    })
                except Exception as e:
                    print(f"   ❌ Tool error: {e}")
                    history.append({"role": "assistant", "content": f"[tool_error] {str(e)}"})
            
            print()
            
    except KeyboardInterrupt:
        print("\n\n👋 Interrupted. Goodbye!")
    finally:
        await exit_stack.aclose()

if __name__ == "__main__":
    asyncio.run(main())