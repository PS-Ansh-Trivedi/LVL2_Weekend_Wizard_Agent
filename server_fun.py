# server_fun.py
from mcp.server.fastmcp import FastMCP
from typing import Optional, Dict, Any, List
import requests
import html
import urllib3

# Disable SSL warnings for development (Windows often has certificate issues)
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# Common headers for API requests
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "en-US,en;q=0.9",
    "Accept-Encoding": "gzip, deflate, br",
    "Connection": "keep-alive",
    "Referer": "https://openlibrary.org/",
    "Origin": "https://openlibrary.org"
}

mcp = FastMCP("FunTools")

# ---- Weather (Open-Meteo) ----
@mcp.tool()
def get_weather(latitude: float, longitude: float) -> Dict[str, Any]:
    """Current weather at coordinates via Open-Meteo."""
    url = "https://api.open-meteo.com/v1/forecast"
    params = {
        "latitude": latitude,
        "longitude": longitude,
        "current": "temperature_2m,weather_code,wind_speed_10m",
        "timezone": "auto",
    }
    try:
        r = requests.get(url, params=params, headers=HEADERS, timeout=20, verify=False)
        r.raise_for_status()
        current = r.json().get("current", {})
        return {
            "temperature_c": current.get("temperature_2m"),
            "weather_code": current.get("weather_code"),
            "wind_speed_kmh": current.get("wind_speed_10m"),
            "time": current.get("time")
        }
    except Exception as e:
        return {"error": str(e)}

# ---- Book recs (Google Books API - more reliable) ----
@mcp.tool()
def book_recs(topic: str, limit: int = 5) -> Dict[str, Any]:
    """Simple book suggestions for a topic via Google Books API."""
    try:
        # Use Google Books API instead - it's more permissive
        r = requests.get(
            "https://www.googleapis.com/books/v1/volumes",
            params={
                "q": topic,
                "maxResults": limit,
                "orderBy": "relevance"
            },
            headers=HEADERS,
            timeout=20,
            verify=False
        )
        r.raise_for_status()
        data = r.json()
        items = data.get("items", [])
        picks: List[Dict[str, Any]] = []
        
        for item in items[:limit]:
            volume_info = item.get("volumeInfo", {})
            picks.append({
                "title": volume_info.get("title", "Unknown"),
                "author": ", ".join(volume_info.get("authors", ["Unknown"])),
                "year": volume_info.get("publishedDate", "").split("-")[0] if volume_info.get("publishedDate") else None,
                "description": volume_info.get("description", "")[:200] + "..." if volume_info.get("description") else None,
            })
        
        if not picks:
            return {
                "topic": topic,
                "results": [],
                "message": f"No books found for '{topic}'. Try a different search term."
            }
        
        return {"topic": topic, "results": picks}
    except requests.exceptions.HTTPError as e:
        return {
            "error": f"API error ({e.response.status_code}): {str(e)}",
            "topic": topic,
            "results": []
        }
    except Exception as e:
        return {"error": str(e), "topic": topic, "results": []}

# ---- Jokes (JokeAPI) ----
@mcp.tool()
def random_joke() -> Dict[str, Any]:
    """Return a safe, single-line joke."""
    try:
        r = requests.get(
            "https://v2.jokeapi.dev/joke/Any?type=single&safe-mode",
            headers=HEADERS,
            timeout=20,
            verify=False
        )
        r.raise_for_status()
        data = r.json()
        return {"joke": data.get("joke", "No joke found")}
    except Exception as e:
        return {"error": str(e), "joke": "Couldn't fetch a joke right now!"}

# ---- Dog pic (Dog CEO) ----
@mcp.tool()
def random_dog() -> Dict[str, Any]:
    """Return a random dog image URL."""
    try:
        r = requests.get("https://dog.ceo/api/breeds/image/random", headers=HEADERS, timeout=20, verify=False)
        r.raise_for_status()
        data = r.json()
        return {
            "status": data.get("status"),
            "message": data.get("message")
        }
    except Exception as e:
        return {"error": str(e)}

# ---- (Optional) Trivia (Open Trivia DB) ----
@mcp.tool()
def trivia() -> Dict[str, Any]:
    """Return one multiple-choice trivia question."""
    try:
        r = requests.get(
            "https://opentdb.com/api.php?amount=1&type=multiple",
            headers=HEADERS,
            timeout=20,
            verify=False
        )
        r.raise_for_status()
        data = r.json().get("results", [])
        if not data:
            return {"error": "no trivia"}
        q = data[0]
        return {
            "category": html.unescape(q.get("category", "")),
            "difficulty": q.get("difficulty", ""),
            "question": html.unescape(q.get("question", "")),
            "correct_answer": html.unescape(q.get("correct_answer", "")),
            "incorrect_answers": [html.unescape(x) for x in q.get("incorrect_answers", [])]
        }
    except Exception as e:
        return {"error": str(e)}

if __name__ == "__main__":
    mcp.run()