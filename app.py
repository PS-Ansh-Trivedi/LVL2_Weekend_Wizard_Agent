# app.py
from flask import Flask, render_template, request, jsonify, Response
from flask_cors import CORS
import asyncio
import json
import sys
from typing import Dict, Any, List
from datetime import datetime

from contextlib import AsyncExitStack
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from ollama import chat

app = Flask(__name__)
CORS(app)

# Use lighter model
MODEL = "qwen2.5:3b"

# Base system prompt - will be enhanced with actual tool list at runtime
SYSTEM_BASE = (
    "You are Weekend Wizard. Output ONLY valid JSON.\n"
    "\n"
    "To call a tool: {\"action\":\"EXACT_TOOL_NAME\",\"args\":{...}}\n"
    "To finish: {\"action\":\"final\",\"answer\":\"your response\"}\n"
    "\n"
    "CRITICAL RULES:\n"
    "1. Use EXACT tool names as listed below. Do NOT add prefixes like 'tool_' or suffixes.\n"
    "2. Do NOT invent new tool names like 'tool_retries', 'retry_tool', etc.\n"
    "3. If a tool fails, you can call the SAME tool again once, or provide a final answer explaining the issue.\n"
    "4. Never create new action names - only use the exact tool names provided.\n"
    "5. IMPORTANT: If the user asks for MULTIPLE things (e.g., 'tell me a joke AND show a dog pic'), you MUST call ALL required tools before finishing.\n"
    "6. After each tool call, check if you've completed ALL parts of the user's request. Only use 'final' when EVERYTHING is done.\n"
    "\n"
    "Available tools (use these EXACT names):\n"
    "- get_weather (args: latitude, longitude)\n"
    "- book_recs (args: topic, limit)\n"
    "- random_joke (no args)\n"
    "- random_dog (no args)\n"
    "- trivia (no args)\n"
    "\n"
    "Example for 'tell me a joke and show a dog pic':\n"
    "Step 1: {\"action\":\"random_joke\",\"args\":{}}\n"
    "Step 2: {\"action\":\"random_dog\",\"args\":{}}\n"
    "Step 3: {\"action\":\"final\",\"answer\":\"Here's a joke: [joke]. And here's a dog: [dog image]\"}\n"
    "\n"
    "Output ONLY the JSON. No extra text."
)


def log(level: str, message: str) -> None:
    """Simple logging function."""
    timestamp = datetime.now().strftime("%H:%M:%S")
    print(f"[{timestamp}] [{level}] {message}")


def llm_json(messages: List[Dict[str, str]]) -> Dict[str, Any]:
    """Call LLM and parse JSON response."""
    log("LLM", "Calling model...")

    try:
        resp = chat(
            model=MODEL,
            messages=messages,
            options={
                "temperature": 0.1,
                "num_predict": 150,
            },
            format="json",
        )
        txt = resp["message"]["content"].strip()
        log("LLM", f"Received: {txt[:100]}...")

        # Extract JSON
        if "{" in txt and "}" in txt:
            start = txt.find("{")
            end = txt.rfind("}") + 1
            txt = txt[start:end]

        parsed = json.loads(txt)

        if "action" not in parsed:
            log("WARN", f"No action field in response. Got: {parsed}")
            # If we have a "tool" field but no "action", try to extract it
            if "tool" in parsed:
                tool_val = parsed.get("tool")
                if tool_val and isinstance(tool_val, str) and tool_val in ["random_joke", "random_dog", "get_weather", "book_recs", "trivia"]:
                    log("NORM", f"Extracted action from 'tool' field: {tool_val}")
                    return {"action": tool_val, "args": parsed.get("args", {})}
            # Otherwise, add a helpful error message to guide the model
            return {
                "action": "final", 
                "answer": "I encountered an error processing that. Please use the format: {\"action\":\"tool_name\",\"args\":{...}} or {\"action\":\"final\",\"answer\":\"...\"}"
            }

        log("SUCCESS", f"Action: {parsed.get('action')}")
        return parsed

    except Exception as e:
        log("ERROR", f"LLM error: {e}")
        return {
            "action": "final",
            "answer": "I had trouble processing that. Please try again.",
        }


def normalize_tool_name(action: str, available_tools: Dict[str, Any]) -> str:
    """
    Normalize tool names to handle model variations.
    Returns the normalized tool name, or the original if no match found.
    """
    # Direct match
    if action in available_tools:
        return action
    
    # Common variations to normalize
    tool_aliases = {
        # Weather tool variations
        "tool_get_weather": "get_weather",
        "get_weather_tool": "get_weather",
        "weather": "get_weather",
        "get_weather_info": "get_weather",
        
        # Book recommendations variations
        "tool_book_recs": "book_recs",
        "book_recs_tool": "book_recs",
        "book_recommendations": "book_recs",
        "books": "book_recs",
        
        # Joke variations
        "tool_random_joke": "random_joke",
        "random_joke_tool": "random_joke",
        "joke": "random_joke",
        "get_joke": "random_joke",
        
        # Dog image variations
        "tool_random_dog": "random_dog",
        "random_dog_tool": "random_dog",
        "get_random_dog_pic": "random_dog",
        "random_dog_pic": "random_dog",
        "dog_pic": "random_dog",
        "dog_image": "random_dog",
        "get_dog": "random_dog",
        
        # Trivia variations
        "tool_trivia": "trivia",
        "trivia_tool": "trivia",
        "get_trivia": "trivia",
        "trivia_question": "trivia",
    }
    
    # Check aliases
    normalized = tool_aliases.get(action)
    if normalized and normalized in available_tools:
        log("NORM", f"Normalized '{action}' -> '{normalized}'")
        return normalized
    
    # Try case-insensitive match
    action_lower = action.lower()
    for tool_name in available_tools.keys():
        if tool_name.lower() == action_lower:
            log("NORM", f"Case-insensitive match: '{action}' -> '{tool_name}'")
            return tool_name
    
    return action


async def process_query_async(user_input: str):
    """
    Process a single user query using a fresh MCP session.

    This mirrors the logic from agent_fun.py but yields structured events
    for the web frontend instead of printing to the console.
    """
    log("QUERY", f"Processing: {user_input[:50]}...")

    # Initial status event
    yield {"type": "status", "content": "Thinking..."}

    # Start a new MCP server process and client session for this request
    exit_stack = AsyncExitStack()
    server_path = "server_fun.py"

    try:
        stdio = await exit_stack.enter_async_context(
            stdio_client(StdioServerParameters(command="python", args=[server_path]))
        )
        r_in, w_out = stdio
        session = await exit_stack.enter_async_context(ClientSession(r_in, w_out))
        await session.initialize()

        tools = (await session.list_tools()).tools
        tool_index = {t.name: t for t in tools}
        log("SUCCESS", f"Connected to MCP. Tools: {list(tool_index.keys())}")
        
        # Build system prompt with actual available tools
        tool_list = "\n".join([f"- {name}" for name in sorted(tool_index.keys())])
        system_prompt = SYSTEM_BASE + f"\n\nActual available tools:\n{tool_list}\n"
        
        history: List[Dict[str, str]] = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_input},
        ]

        # Agentic loop – up to 8 tool/decision steps
        consecutive_errors = 0
        max_consecutive_errors = 3
        
        for step in range(8):
            log("STEP", f"Step {step + 1}")

            try:
                decision = llm_json(history)
                action = decision.get("action", "")

                # Finished – send final answer
                if action == "final":
                    answer = decision.get("answer", "No answer provided.")
                    log("FINAL", f"Answer: {answer[:100]}...")
                    yield {"type": "answer", "content": answer}
                    yield {"type": "done"}
                    return

                # Tool call
                args = decision.get("args", {}) or {}
                original_action = action  # Save original for error messages

                # CRITICAL: Extract tool name from wrapper actions FIRST
                # Handle tool_retries immediately - this is the most common issue
                extracted = False
                
                if action == "tool_retries" or action == "tool_retry" or action == "retry_tool":
                    log("NORM", f"FIXING: Detected '{action}', extracting from args: {args}")
                    inner_tool = args.get("tool_name")
                    if isinstance(inner_tool, str) and inner_tool:
                        if inner_tool in tool_index:
                            log("NORM", f"FIXING: Extracted '{inner_tool}' from '{action}'")
                            action = inner_tool
                            args = {k: v for k, v in args.items() if k != "tool_name"}
                            extracted = True
                        else:
                            normalized = normalize_tool_name(inner_tool, tool_index)
                            if normalized in tool_index:
                                log("NORM", f"FIXING: Extracted and normalized '{normalized}' from '{action}'")
                                action = normalized
                                args = {k: v for k, v in args.items() if k != "tool_name"}
                                extracted = True
                
                if action == "tool_name":
                    # Sometimes the model returns:
                    # {"action": "tool_name", "args": {"tool_name": "random_dog", "args": {...}}}
                    inner_tool = args.get("tool_name")
                    inner_args = args.get("args", {}) or {}
                    if isinstance(inner_tool, str) and inner_tool:
                        action = inner_tool
                        args = inner_args
                        extracted = True
                        log("NORM", f"Extracted from tool_name wrapper: '{action}'")
                        
                elif action in ["tool_retries", "tool_retry", "retry_tool"] or (action.startswith("tool_") and action not in tool_index):
                    # Model is trying to retry or wrap a tool - extract the actual tool name
                    log("NORM", f"Processing wrapper action: '{action}', args: {args}, tool_index keys: {list(tool_index.keys())}")
                    
                    # Try to extract from tool_name field first
                    inner_tool = args.get("tool_name")
                    if isinstance(inner_tool, str) and inner_tool:
                        # Try direct match first
                        if inner_tool in tool_index:
                            old_action = action
                            action = inner_tool
                            args = {k: v for k, v in args.items() if k != "tool_name"}
                            extracted = True
                            log("NORM", f"Extracted tool from '{old_action}': '{action}', remaining args: {args}")
                        else:
                            # Try normalizing it
                            normalized = normalize_tool_name(inner_tool, tool_index)
                            if normalized in tool_index:
                                old_action = action
                                action = normalized
                                args = {k: v for k, v in args.items() if k != "tool_name"}
                                extracted = True
                                log("NORM", f"Extracted and normalized tool from '{old_action}': '{action}'")
                    
                    # If still not extracted, search through all args values
                    if not extracted:
                        for key, value in args.items():
                            if isinstance(value, str):
                                if value in tool_index:
                                    old_action = action
                                    action = value
                                    args = {k: v for k, v in args.items() if k != key}
                                    extracted = True
                                    log("NORM", f"Fallback: Found tool '{action}' in args key '{key}' from '{old_action}'")
                                    break
                                normalized = normalize_tool_name(value, tool_index)
                                if normalized in tool_index:
                                    old_action = action
                                    action = normalized
                                    args = {k: v for k, v in args.items() if k != key}
                                    extracted = True
                                    log("NORM", f"Fallback normalized: Found tool '{action}' in args key '{key}' from '{old_action}'")
                                    break
                    
                    if not extracted:
                        log("WARN", f"Could not extract tool_name from '{action}' args: {args}")

                # Normalize tool name to handle variations (only if not already extracted)
                if not extracted:
                    action = normalize_tool_name(action, tool_index)

                if action not in tool_index:
                    consecutive_errors += 1
                    
                    # Special handling: if we still have tool_retries or similar, try one more extraction
                    if original_action in ["tool_retries", "tool_retry", "retry_tool"] and args:
                        # Try to find any valid tool name in the args
                        for key, value in args.items():
                            if isinstance(value, str) and value in tool_index:
                                log("NORM", f"Found tool name '{value}' in args key '{key}', using it")
                                action = value
                                # Remove the tool name from args
                                args = {k: v for k, v in args.items() if k != key}
                                break
                    
                    # Check again after fallback extraction
                    if action not in tool_index:
                        # Provide helpful error message with available tools
                        available = ", ".join(sorted(tool_index.keys()))
                        error_msg = f"Unknown tool: '{original_action}'. Available: {available}"
                        log("ERROR", error_msg)
                        
                        # Add error to history so model can learn - be very explicit
                        history.append({
                            "role": "assistant",
                            "content": (
                                f"[error] Tool '{original_action}' not found. "
                                f"Available tools: {available}. "
                                f"CRITICAL: Do NOT use '{original_action}' or any tool_* prefix. "
                                f"Use ONLY these exact names: {available}. "
                                f"If you need to retry a tool, call it again with the SAME exact name."
                            )
                        })
                        yield {"type": "error", "content": error_msg}
                        
                        # If too many consecutive errors, give up
                        if consecutive_errors >= max_consecutive_errors:
                            yield {
                                "type": "answer",
                                "content": f"I'm having trouble with tool names. Please try rephrasing your request. Available tools: {available}."
                            }
                            yield {"type": "done"}
                            return
                        continue
                    else:
                        # Fallback extraction worked, reset error counter
                        consecutive_errors = 0
                        log("NORM", f"Fallback extraction successful: using '{action}'")
                
                # Reset error counter on successful tool name
                consecutive_errors = 0

                log("TOOL", f"Calling {action} with {args}")
                yield {"type": "tool", "content": f"Calling {action}..."}

                try:
                    result = await session.call_tool(action, args)
                    payload = (
                        result.content[0].text
                        if result.content
                        else result.model_dump_json()
                    )
                    log("TOOL", f"Got result: {payload[:100]}...")

                    # Check if tool returned an error
                    tool_error = None
                    try:
                        if isinstance(payload, str):
                            tool_data = json.loads(payload)
                        else:
                            tool_data = payload
                        
                        if isinstance(tool_data, dict) and "error" in tool_data:
                            tool_error = tool_data.get("error", "Unknown error")
                            log("WARN", f"Tool {action} returned error: {tool_error}")
                    except:
                        pass  # Not JSON or no error field, continue normally

                    # Special handling for random_dog: extract image URL and send to frontend
                    if action == "random_dog" and not tool_error:
                        try:
                            # Parse the JSON payload to get the image URL
                            if isinstance(payload, str):
                                tool_data = json.loads(payload)
                            else:
                                tool_data = payload
                            
                            image_url = tool_data.get("message") or tool_data.get("url")
                            if image_url:
                                yield {"type": "image", "url": image_url, "tool": "random_dog"}
                                log("TOOL", f"Extracted dog image URL: {image_url}")
                        except Exception as e:
                            log("WARN", f"Could not extract image URL: {e}")

                    # Feed tool result back into the LLM with helpful context if there's an error
                    if tool_error:
                        # Provide guidance when tool fails
                        error_context = (
                            f"[tool:{action}] Error: {tool_error}. "
                            f"If this is a network/API error, you can try calling {action} again once, "
                            f"or provide a helpful response explaining the issue to the user. "
                            f"Do NOT invent new tool names. Use only: {', '.join(sorted(tool_index.keys()))}"
                        )
                        history.append({
                            "role": "assistant",
                            "content": error_context
                        })
                        yield {"type": "error", "content": f"Tool {action} error: {tool_error}"}
                    else:
                        # Normal successful result - format it to encourage continuation if needed
                        tool_result_msg = f"[tool:{action}] {payload}"
                        
                        # Add the original user request as context to help with multi-step requests
                        if step < 7:  # Still have steps left
                            # Get the original user input from history
                            user_request = None
                            for msg in history:
                                if msg.get("role") == "user":
                                    user_request = msg.get("content", "")
                                    break
                            
                            if user_request:
                                # Check if user asked for multiple things (common keywords)
                                multi_keywords = ["and", "also", "plus", "both", "as well"]
                                if any(keyword in user_request.lower() for keyword in multi_keywords):
                                    tool_result_msg += f"\n[User asked: '{user_request}'. Make sure you've completed ALL parts before using 'final'.]"
                        
                        history.append(
                            {
                                "role": "assistant",
                                "content": tool_result_msg,
                            }
                        )
                except Exception as e:
                    log("ERROR", f"Tool execution error: {e}")
                    # Don't immediately give up - let the model try to handle it
                    error_context = (
                        f"[tool:{action}] Execution failed: {str(e)}. "
                        f"You can try calling {action} again once, or provide a helpful response. "
                        f"Do NOT invent new tool names. Use only: {', '.join(sorted(tool_index.keys()))}"
                    )
                    history.append({
                        "role": "assistant",
                        "content": error_context
                    })
                    yield {"type": "error", "content": f"Tool {action} execution error: {str(e)}"}

            except Exception as e:
                log("ERROR", f"Step error: {e}")
                yield {"type": "error", "content": str(e)}
                yield {"type": "done"}
                return

        # Safety net if loop doesn't finish naturally
        yield {
            "type": "answer",
            "content": "I couldn't complete the request in time. Please try again.",
        }
        yield {"type": "done"}

    finally:
        # Clean up MCP session and server process
        try:
            await exit_stack.aclose()
        except Exception as e:
            log("WARN", f"Error during MCP cleanup: {e}")


def process_query_sync(user_input: str):
    """Synchronous wrapper for async processing used by the Flask endpoint."""
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)

    try:
        async_gen = process_query_async(user_input)

        while True:
            try:
                event = loop.run_until_complete(async_gen.__anext__())
                yield event
            except StopAsyncIteration:
                break
    finally:
        loop.close()

@app.route('/')
def index():
    """Serve the main page."""
    log("HTTP", "GET / - Serving index page")
    return render_template('index.html')

@app.route('/api/chat', methods=['POST'])
def chat_endpoint():
    """Handle chat requests with streaming."""
    data = request.json
    user_input = data.get('message', '')
    
    log("API", f"POST /api/chat - Message: {user_input[:50]}...")
    
    def generate():
        try:
            for event in process_query_sync(user_input):
                yield f"data: {json.dumps(event)}\n\n"
        except Exception as e:
            log("ERROR", f"Stream error: {e}")
            yield f"data: {json.dumps({'type': 'error', 'content': str(e)})}\n\n"
            yield f"data: {json.dumps({'type': 'done'})}\n\n"
    
    return Response(generate(), mimetype='text/event-stream')

@app.route('/api/tools', methods=['GET'])
def get_tools():
    """Get available tools."""
    log("API", "GET /api/tools")
    # Since we spin up a fresh MCP server per request, we don't have a
    # persistent tool index here. Just advertise the logical tools that
    # the agent knows how to call.
    return jsonify(
        {
            "tools": [
                "get_weather",
                "book_recs",
                "random_joke",
                "random_dog",
                "trivia",
            ],
            "model": MODEL,
        }
    )

@app.route('/api/health', methods=['GET'])
def health_check():
    """Health check endpoint."""
    return jsonify(
        {
            "status": "ok",
            "mcp_mode": "per-request",
            "model": MODEL,
        }
    )

if __name__ == '__main__':
    print("\n" + "="*70)
    print("🧙 Weekend Wizard Web Server")
    print("="*70 + "\n")
    
    # Check model
    try:
        from ollama import list as ollama_list
        models = [m['name'] for m in ollama_list().get('models', [])]
        if not any(MODEL in m for m in models):
            print(f"⚠️  Model {MODEL} not found!")
            print(f"📥 Run: ollama pull {MODEL}\n")
            sys.exit(1)
        else:
            log("SUCCESS", f"Model {MODEL} found")
    except Exception as e:
        log("WARN", f"Could not check models: {e}")

    log("SUCCESS", "🌐 Open http://localhost:5000 in your browser")
    print("\n" + "="*70 + "\n")

    try:
        app.run(debug=False, use_reloader=False, port=5000, threaded=True)
    except KeyboardInterrupt:
        print("\n\n👋 Shutting down...")
    finally:
        print("✅ Cleanup complete\n")