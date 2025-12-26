# 🧙 Weekend Wizard Agent

An AI-powered weekend planning assistant built with Flask, Ollama, and MCP (Model Context Protocol). Weekend Wizard helps you plan your weekend with weather updates, book recommendations, jokes, dog pictures, and trivia questions.

![Weekend Wizard](https://img.shields.io/badge/AI-Powered-blue) ![Python](https://img.shields.io/badge/Python-3.8+-green) ![Flask](https://img.shields.io/badge/Flask-3.1+-red) ![Ollama](https://img.shields.io/badge/Ollama-qwen2.5:3b-orange)

## ✨ Features

- **🤖 AI Agent**: Powered by Ollama's `qwen2.5:3b` model with agentic reasoning
- **🌐 Modern Web UI**: Beautiful, responsive interface with real-time streaming
- **🔧 MCP Tools**: Modular tool system using Model Context Protocol
- **☀️ Weather**: Get current weather for any coordinates (Open-Meteo API)
- **📚 Books**: Discover book recommendations (Google Books API)
- **😄 Jokes**: Random jokes to brighten your day (JokeAPI)
- **🐕 Dog Pictures**: Random adorable dog images (Dog CEO API)
- **❓ Trivia**: Test your knowledge with trivia questions (Open Trivia DB)

## 🚀 Quick Start

### Prerequisites

- Python 3.8 or higher
- [Ollama](https://ollama.ai/) installed and running
- Git (optional)

### Installation

1. **Clone the repository**
```bash
git clone <your-repo-url>
cd weekend_wizard_agent
```

2. **Create a virtual environment**
```bash
python -m venv venv

# Windows
venv\Scripts\activate

# macOS/Linux
source venv/bin/activate
```

3. **Install dependencies**
```bash
pip install flask flask-cors ollama mcp requests urllib3
```

4. **Pull the Ollama model**
```bash
ollama pull qwen2.5:3b
```

### Running the Application

1. **Start the Flask server**
```bash
python app.py
```

2. **Open your browser**
```
http://localhost:5000
```

3. **Start chatting!**
   - "What's the weather at (40.7128, -74.0060)?"
   - "Suggest 3 sci-fi books"
   - "Tell me a joke and show a dog pic"
   - "Give me a trivia question"

## 📁 Project Structure

```
weekend_wizard_agent/
├── app.py                 # Flask web server & agent logic
├── server_fun.py          # MCP tool server with API integrations
├── agent_fun.py           # Standalone CLI agent (optional)
├── templates/
│   └── index.html         # Frontend UI
├── README.md              # This file
└── requirements.txt       # Python dependencies (optional)
```

## 🛠️ Architecture

### Components

1. **Flask Web Server** (`app.py`)
   - Serves the web UI
   - Handles chat API endpoints
   - Manages agent reasoning loop
   - Streams responses to frontend

2. **MCP Tool Server** (`server_fun.py`)
   - Implements 5 tools using FastMCP
   - Handles external API calls
   - Returns structured JSON responses

3. **Frontend** (`templates/index.html`)
   - Modern, responsive UI
   - Real-time streaming with Server-Sent Events
   - Displays tool calls and results
   - Shows images inline (dog pictures)

### Agent Flow

```
User Input → Flask Server → Agent Loop → MCP Tools → External APIs
                ↓              ↓            ↓
            Ollama LLM    Tool Selection   Results
                ↓              ↓            ↓
            JSON Response → Streaming → Frontend Display
```

### Tool Execution

1. User sends a message
2. Agent analyzes the request
3. Agent calls appropriate tools via MCP
4. Tools fetch data from external APIs
5. Agent synthesizes results
6. Response streams to frontend

## 🔧 Available Tools

### 1. Weather (`get_weather`)
- **Description**: Get current weather at coordinates
- **Parameters**: 
  - `latitude` (float): Latitude coordinate
  - `longitude` (float): Longitude coordinate
- **Example**: "What's the weather at (37.7749, -122.4194)?"

### 2. Book Recommendations (`book_recs`)
- **Description**: Find book suggestions by topic
- **Parameters**:
  - `topic` (string): Search topic or genre
  - `limit` (int): Number of results (default: 5)
- **Example**: "Suggest 3 sci-fi books"

### 3. Random Joke (`random_joke`)
- **Description**: Get a random safe joke
- **Parameters**: None
- **Example**: "Tell me a joke"

### 4. Random Dog Picture (`random_dog`)
- **Description**: Get a random dog image URL
- **Parameters**: None
- **Example**: "Show me a dog pic"

### 5. Trivia Question (`trivia`)
- **Description**: Get a multiple-choice trivia question
- **Parameters**: None
- **Example**: "Give me a trivia question"

## 🎨 Frontend Features

- **Real-time Streaming**: See the agent thinking and working
- **Tool Status**: Visual feedback for tool calls
- **Image Display**: Dog pictures shown inline
- **Error Handling**: Clear error messages with retry options
- **Suggestion Chips**: Quick-start prompts
- **Responsive Design**: Works on desktop and mobile

## ⚙️ Configuration

### Model Selection

Change the model in `app.py`:
```python
MODEL = "qwen2.5:3b"  # Lightweight, fast
# MODEL = "llama2:7b"  # More powerful
# MODEL = "mistral:7b"  # Alternative
```

### Port Configuration

Change the port in `app.py`:
```python
app.run(debug=False, use_reloader=False, port=5000, threaded=True)
```

### Tool Customization

Add new tools in `server_fun.py`:
```python
@mcp.tool()
def your_tool(param: str) -> Dict[str, Any]:
    """Your tool description."""
    # Your implementation
    return {"result": "data"}
```

## 🐛 Troubleshooting

### Model Not Found
```bash
ollama pull qwen2.5:3b
```

### SSL Certificate Errors
The app disables SSL verification for development. For production, enable verification in `server_fun.py`.

### Port Already in Use
Change the port in `app.py` or kill the process:
```bash
# Windows
netstat -ano | findstr :5000
taskkill /PID <PID> /F

# macOS/Linux
lsof -ti:5000 | xargs kill -9
```

### Tool Errors
- Check your internet connection
- Verify external APIs are accessible
- Check API rate limits

### Agent Not Responding
- Ensure Ollama is running: `ollama list`
- Check server logs in terminal
- Restart the Flask server

## 📝 API Endpoints

### `GET /`
Serves the main web interface

### `POST /api/chat`
Handles chat requests with streaming responses
- **Body**: `{"message": "your message"}`
- **Response**: Server-Sent Events stream

### `GET /api/tools`
Returns available tools and model info

### `GET /api/health`
Health check endpoint

## 🔒 Security Notes

- SSL verification is disabled for development
- No authentication implemented
- Suitable for local/development use
- For production, add:
  - SSL certificate verification
  - User authentication
  - Rate limiting
  - Input sanitization

## 🚧 Known Limitations

- Model may occasionally hallucinate tool names
- Multi-step requests sometimes need explicit phrasing
- External API rate limits apply
- No conversation history persistence
- Single-user design (no multi-tenancy)

## 🔮 Future Enhancements

- [ ] Conversation history/memory
- [ ] User authentication
- [ ] More tools (news, events, restaurants)
- [ ] Voice input/output
- [ ] Mobile app
- [ ] Multi-language support
- [ ] Tool result caching
- [ ] Async tool execution

## 📚 Dependencies

- **Flask**: Web framework
- **Flask-CORS**: Cross-origin resource sharing
- **Ollama**: LLM inference
- **MCP**: Model Context Protocol
- **Requests**: HTTP library
- **urllib3**: HTTP client

## 🤝 Contributing

Contributions are welcome! Please:

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Test thoroughly
5. Submit a pull request

## 📄 License

This project is open source and available under the MIT License.

## 🙏 Acknowledgments

- [Ollama](https://ollama.ai/) for local LLM inference
- [MCP](https://github.com/modelcontextprotocol) for tool protocol
- [Open-Meteo](https://open-meteo.com/) for weather data
- [Google Books API](https://developers.google.com/books) for book data
- [JokeAPI](https://jokeapi.dev/) for jokes
- [Dog CEO](https://dog.ceo/dog-api/) for dog pictures
- [Open Trivia DB](https://opentdb.com/) for trivia questions

## 📧 Contact

For questions, issues, or suggestions, please open an issue on GitHub.

---

**Made with ❤️ using AI and Python**

