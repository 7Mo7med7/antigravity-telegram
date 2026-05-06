# 🚀 Antigravity Telegram Bridge

**Control your Antigravity IDE from Telegram — send tasks, get screenshots, manage projects remotely.**

A complete Telegram-to-IDE bridge that lets you control [Antigravity IDE](https://antigravity.codes) from your phone. Send coding tasks via Telegram, and the AI agent executes them automatically.

---

## ✨ Features

- **📱 Remote Task Execution** — Send any coding task from Telegram and it gets executed in Antigravity
- **📂 Project Management** — Browse, select, and switch between projects via Telegram buttons
- **📸 Screenshot & Artifacts** — Receive screenshots and file artifacts directly in Telegram
- **✅ Approval Workflow** — Approve or reject plans and code changes from your phone
- **🔄 Auto-Trigger** — Tasks are automatically sent to Antigravity using the SDK (no manual paste needed!)
- **🛡️ MCP Server** — Full Model Context Protocol integration for Antigravity tools

---

## 🏗️ Architecture

```
Telegram Bot ← → Task File (telegram_tasks.md) ← → Auto-Trigger Daemon → Antigravity IDE
                                                      (uses antigravity-automation SDK)
      ↕                                                         ↕
MCP Server (telegram-bridge)  ←  →  Antigravity Agent (reads/writes via MCP tools)
```

### Components

| Component | Description |
|-----------|-------------|
| **Telegram Bot** | Receives messages, manages projects, sends confirmations |
| **Auto-Trigger Daemon** | Watches task file, sends commands to Antigravity via SDK |
| **MCP Server** | Provides tools for Antigravity agent to communicate back |
| **Task File** | `~/telegram_tasks.md` — shared state between bot and trigger |

---

## 📦 Installation

### Prerequisites
- Python 3.10+
- [Antigravity IDE](https://antigravity.codes) installed
- A Telegram Bot Token (from [@BotFather](https://t.me/BotFather))

### Steps

1. **Clone the repository:**
   ```bash
   git clone https://github.com/YOUR_USERNAME/antigravity-telegram.git
   cd antigravity-telegram
   ```

2. **Install dependencies:**
   ```bash
   pip install -e .
   # For Windows GUI automation fallback:
   pip install -e ".[win32]"
   ```

3. **Configure environment:**
   ```bash
   cp .env.example .env
   # Edit .env with your settings
   ```

4. **Install Antigravity Automation extension:**
   - Open Antigravity IDE
   - Go to Extensions (`Ctrl+Shift+X`)
   - Search for "Antigravity Automation"
   - Install and reload
   - Run "Start Antigravity Bridge" from Command Palette

---

## ⚙️ Configuration

### `.env` file

```env
TELEGRAM_BOT_TOKEN=your_bot_token_here
AUTHORIZED_CHAT_IDS=your_chat_id
ARTIFACTS_PATH=~/.gemini/antigravity/artifacts
TASK_WATCH_PATH=C:\Users\YourName\antigravity-telegram
```

### MCP Config (`~/.gemini/antigravity/mcp_config.json`)

Add the telegram-bridge server to your MCP config:

```json
{
  "mcpServers": {
    "telegram-bridge": {
      "command": "python",
      "args": ["-m", "src.main", "--mode", "mcp"],
      "cwd": "C:\\Users\\YourName\\antigravity-telegram",
      "env": {
        "TELEGRAM_BOT_TOKEN": "your_bot_token",
        "AUTHORIZED_CHAT_IDS": "your_chat_id",
        "ARTIFACTS_PATH": "~/.gemini/antigravity/artifacts"
      }
    }
  }
}
```

---

## 🚀 Usage

### Starting the Bridge

**Windows (PowerShell):**
```powershell
.\start_bridge.ps1
```

**Manual start:**
```bash
# Start bot
python -m src.main --mode bot

# In another terminal, start auto-trigger
python auto_trigger_win.py
```

### Telegram Commands

| Command | Alias | Description |
|---------|-------|-------------|
| `/start` | — | Show welcome message |
| `/prompt <task>` | `/p` | Send a coding task |
| `/status` | `/s` | Check current status |
| `/cancel` | `/x` | Cancel current task |
| `/screenshot` | `/ss` | Request a screenshot |
| `/setproject <path>` | `/dir` | Set project directory |
| `/projects` | — | Browse available projects |

**Or just type any message** — it's treated as a task automatically!

### MCP Tools (for Antigravity Agent)

| Tool | Description |
|------|-------------|
| `send_telegram_message` | Send status updates to Telegram |
| `request_plan_approval` | Request user approval for plans |
| `send_artifact` | Send screenshots/files to Telegram |
| `update_status` | Update progress ticker |
| `notify_error` | Report errors to user |
| `get_pending_prompts` | Check for queued tasks |
| `read_project_file` | Read files from project |
| `write_project_file` | Write files to project |
| `run_terminal_command` | Execute terminal commands |
| `get_project_context` | Get project info |

---

## 🔧 How It Works

### Task Flow
1. **User sends message** in Telegram
2. **Bot receives message**, writes to `~/telegram_tasks.md`, opens project in Antigravity
3. **Auto-Trigger daemon** detects file change
4. **Sends command** to Antigravity via SDK → HTTP → CDP → PyAutoGUI (fallback chain)
5. **Antigravity agent** executes the task
6. **Agent uses MCP tools** to send results back to Telegram

### Auto-Trigger Methods (Priority Order)

| # | Method | Reliability | Requirement |
|---|--------|-------------|-------------|
| 1 | **SDK** | ⭐⭐⭐⭐⭐ | `antigravity-automation` extension installed |
| 2 | **HTTP** | ⭐⭐⭐⭐ | Extension bridge running on port 5000 |
| 3 | **CDP** | ⭐⭐⭐ | IDE launched with `--remote-debugging-port` |
| 4 | **PyAutoGUI** | ⭐⭐ | Windows only, window must be visible |

---

## 📁 Project Structure

```
antigravity-telegram/
├── src/
│   ├── main.py              # Application entry point
│   ├── config.py            # Configuration management
│   ├── bot/
│   │   ├── handlers.py      # Telegram command handlers
│   │   ├── keyboards.py     # Inline keyboard builders
│   │   └── message_queue.py # Inter-process message queue
│   ├── mcp_server/
│   │   ├── server.py        # MCP server implementation
│   │   ├── tools.py         # MCP tool definitions
│   │   └── state.py         # State management
│   ├── monitors/
│   │   ├── tasks.py         # Task file watcher
│   │   ├── artifacts.py     # Artifact watcher
│   │   └── terminal.py      # Terminal monitor
│   └── utils/
│       ├── task_file.py     # Task file read/write
│       ├── project_manager.py # Project registry
│       ├── formatting.py    # Message formatting
│       └── paths.py         # Path utilities
├── auto_trigger_win.py      # Windows auto-trigger daemon
├── start_bridge.ps1         # Windows startup script
├── pyproject.toml           # Project config
├── .env                     # Environment variables (not in git)
└── .gitignore
```

---

## 🛠️ Troubleshooting

### Bot not executing tasks?
1. **Install Antigravity Automation extension** in the IDE
2. Run "Start Antigravity Bridge" from the Command Palette
3. Verify the bridge is running: `curl http://localhost:5000/get_command`

### MCP server not connecting?
1. Check `mcp_config.json` is valid JSON
2. Verify the `cwd` path is correct
3. Ensure `.env` file has correct `TELEGRAM_BOT_TOKEN`

### Auto-trigger not working?
1. Check `auto_trigger.log` for errors
2. Ensure the task file exists: `~/telegram_tasks.md`
3. Try running `python auto_trigger_win.py` manually to see output

---

## 📄 License

MIT License — see [LICENSE](LICENSE) for details.

---

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Submit a pull request

---

*Built with ❤️ for remote development with Antigravity IDE*
