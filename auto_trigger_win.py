"""
Antigravity Auto-Trigger Daemon (Windows)

Uses the antigravity-automation SDK to send commands directly to the IDE
instead of unreliable keyboard simulation (pyautogui).

Flow:
  1. Watches ~/telegram_tasks.md for changes
  2. When a new task is detected, extracts the prompt and project path
  3. Uses antigravity-automation SDK to send the command to the active chat
  4. Falls back to CDP injection if SDK is unavailable
"""

import time
import re
import hashlib
import logging
import subprocess
import sys
import json
from pathlib import Path
from datetime import datetime
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler

WATCH_FILE = Path.home() / "telegram_tasks.md"
DEBOUNCE_SECONDS = 2.0
ANTIGRAVITY_API_URL = "http://localhost:5000"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler(Path.home() / "antigravity-telegram" / "auto_trigger.log", encoding="utf-8"),
    ]
)
logger = logging.getLogger(__name__)


def get_file_hash(filepath: Path) -> str:
    if not filepath.exists():
        return ""
    return hashlib.md5(filepath.read_bytes()).hexdigest()


def extract_latest_task(content: str) -> dict:
    """Extract the latest task from telegram_tasks.md content."""
    # Find all task blocks
    blocks = re.split(r'---\s*\n', content)
    
    latest_prompt = ""
    latest_project = ""
    latest_chat_id = ""
    
    for block in reversed(blocks):
        prompt_match = re.search(r'\*\*Prompt:\*\*\s*(.+)', block)
        project_match = re.search(r'\*\*Project:\*\*\s*`(.+?)`', block)
        chat_match = re.search(r'\*\*Reply to Chat:\*\*\s*`(\d+)`', block)
        
        if prompt_match:
            latest_prompt = prompt_match.group(1).strip()
            if project_match:
                latest_project = project_match.group(1).strip()
            if chat_match:
                latest_chat_id = chat_match.group(1).strip()
            break
    
    return {
        "prompt": latest_prompt,
        "project": latest_project,
        "chat_id": latest_chat_id,
    }


def open_project_in_antigravity(project_path: str) -> bool:
    """Open a project in Antigravity IDE."""
    if not project_path:
        return False
    
    try:
        subprocess.Popen(['antigravity', project_path], shell=True)
        logger.info(f"Opened project in Antigravity: {project_path}")
        return True
    except Exception as e:
        logger.error(f"Failed to open Antigravity: {e}")
        return False


def send_via_sdk(prompt: str) -> bool:
    """Send command via antigravity-automation SDK (recommended method)."""
    try:
        from antigravity_automation import AntigravityClient
        
        client = AntigravityClient(base_url=ANTIGRAVITY_API_URL, timeout=15)
        
        # Try to send the command
        response = client.send_command(prompt)
        logger.info(f"SDK send_command response: {response}")
        return True
    except ImportError:
        logger.warning("antigravity-automation SDK not installed. Install: pip install antigravity-automation")
        return False
    except Exception as e:
        logger.warning(f"SDK send_command failed: {e}")
        return False


def send_via_http(prompt: str) -> bool:
    """Send command via direct HTTP POST to Antigravity Automation bridge."""
    try:
        import requests
        
        url = f"{ANTIGRAVITY_API_URL}/send_command"
        payload = {"text": prompt}
        
        response = requests.post(url, json=payload, timeout=10)
        if response.status_code == 200:
            logger.info(f"HTTP send_command succeeded: {response.json()}")
            return True
        else:
            logger.warning(f"HTTP send_command failed with status {response.status_code}: {response.text}")
            return False
    except Exception as e:
        logger.warning(f"HTTP send_command failed: {e}")
        return False


def send_via_cdp(prompt: str, port: int = 9222) -> bool:
    """
    Fallback: Send command via Chrome DevTools Protocol.
    Requires Antigravity launched with --remote-debugging-port=9222
    """
    try:
        import requests
        import websockets
        import asyncio
        
        # Get the list of targets
        targets_url = f"http://localhost:{port}/json"
        response = requests.get(targets_url, timeout=5)
        targets = response.json()
        
        if not targets:
            logger.warning("No CDP targets found")
            return False
        
        # Find the main page target
        ws_url = None
        for target in targets:
            if target.get("type") == "page":
                ws_url = target.get("webSocketDebuggerUrl")
                break
        
        if not ws_url:
            ws_url = targets[0].get("webSocketDebuggerUrl")
        
        if not ws_url:
            logger.warning("No WebSocket URL found in CDP targets")
            return False
        
        # Inject the prompt via JavaScript
        async def inject_prompt():
            import websockets
            async with websockets.connect(ws_url) as ws:
                # JavaScript to find the chat input, set its value, and trigger send
                js_code = f"""
                (function() {{
                    // Try to find the chat input in the IDE
                    const inputs = document.querySelectorAll('textarea, [contenteditable="true"], input[type="text"]');
                    for (const input of inputs) {{
                        const placeholder = input.getAttribute('placeholder') || '';
                        const ariaLabel = input.getAttribute('aria-label') || '';
                        if (placeholder.toLowerCase().includes('ask') || 
                            placeholder.toLowerCase().includes('message') ||
                            ariaLabel.toLowerCase().includes('chat') ||
                            ariaLabel.toLowerCase().includes('input')) {{
                            
                            // Focus and set value
                            input.focus();
                            input.value = {json.dumps(prompt)};
                            input.dispatchEvent(new Event('input', {{ bubbles: true }}));
                            
                            // Trigger Enter key
                            setTimeout(() => {{
                                input.dispatchEvent(new KeyboardEvent('keydown', {{
                                    key: 'Enter', code: 'Enter', keyCode: 13, which: 13, bubbles: true
                                }}));
                            }}, 500);
                            
                            return 'sent';
                        }}
                    }}
                    return 'input_not_found';
                }})()
                """
                
                msg = json.dumps({
                    "id": 1,
                    "method": "Runtime.evaluate",
                    "params": {"expression": js_code, "returnByValue": True}
                })
                
                await ws.send(msg)
                response = await asyncio.wait_for(ws.recv(), timeout=5)
                result = json.loads(response)
                logger.info(f"CDP injection result: {result}")
                
                return result.get("result", {}).get("result", {}).get("value") == "sent"
        
        return asyncio.run(inject_prompt())
        
    except Exception as e:
        logger.warning(f"CDP injection failed: {e}")
        return False


def send_via_pyautogui(prompt: str) -> bool:
    """
    Last resort fallback: Use keyboard simulation.
    This is the least reliable method.
    """
    try:
        import pyautogui
        import win32gui
        import win32con
        
        # Find Antigravity window
        def find_window():
            hwnds = []
            def cb(hwnd, _):
                if win32gui.IsWindowVisible(hwnd):
                    title = win32gui.GetWindowText(hwnd)
                    if "Antigravity" in title:
                        hwnds.append(hwnd)
            win32gui.EnumWindows(cb, None)
            return hwnds
        
        hwnds = find_window()
        if not hwnds:
            logger.error("No Antigravity window found for pyautogui fallback")
            return False
        
        hwnd = hwnds[0]
        
        # Activate window
        if win32gui.IsIconic(hwnd):
            win32gui.ShowWindow(hwnd, win32con.SW_RESTORE)
        win32gui.SetForegroundWindow(hwnd)
        time.sleep(1.5)
        
        # Focus chat (Ctrl+L)
        pyautogui.hotkey('ctrl', 'l')
        time.sleep(0.5)
        
        # Clear existing text
        pyautogui.hotkey('ctrl', 'a')
        pyautogui.press('backspace')
        time.sleep(0.3)
        
        # Paste the prompt
        import pyperclip
        pyperclip.copy(prompt)
        pyautogui.hotkey('ctrl', 'v')
        time.sleep(1.0)
        
        # Submit
        pyautogui.press('enter')
        time.sleep(0.5)
        
        logger.info("pyautogui fallback completed")
        return True
        
    except Exception as e:
        logger.error(f"pyautogui fallback failed: {e}")
        return False


def trigger_antigravity_chat(task_info: dict) -> bool:
    """
    Send a task to Antigravity using the best available method.
    
    Priority:
    1. antigravity-automation SDK (most reliable)
    2. Direct HTTP POST
    3. CDP injection (fallback)
    4. pyautogui keyboard simulation (last resort)
    """
    prompt = task_info.get("prompt", "")
    project = task_info.get("project", "")
    chat_id = task_info.get("chat_id", "")
    
    if not prompt:
        logger.warning("Empty prompt, skipping")
        return False
    
    # Build the full prompt with context
    full_prompt = prompt
    if project:
        full_prompt = f"[Project: {project}] {prompt}"
    
    # Open project in Antigravity first
    if project:
        open_project_in_antigravity(project)
        time.sleep(3)  # Wait for Antigravity to open
    
    # Try methods in order of reliability
    methods = [
        ("SDK", lambda: send_via_sdk(full_prompt)),
        ("HTTP", lambda: send_via_http(full_prompt)),
        ("CDP", lambda: send_via_cdp(full_prompt)),
        ("PyAutoGUI", lambda: send_via_pyautogui(full_prompt)),
    ]
    
    for method_name, method_fn in methods:
        logger.info(f"Trying {method_name} method...")
        try:
            if method_fn():
                logger.info(f"SUCCESS: Sent via {method_name}")
                return True
        except Exception as e:
            logger.warning(f"FAILED: {method_name} failed: {e}")
    
    logger.error("FAILED: All methods failed to send command to Antigravity")
    return False


class TaskFileHandler(FileSystemEventHandler):
    def __init__(self, filepath: Path):
        super().__init__()
        self.filepath = filepath
        self.last_hash = get_file_hash(filepath)
        self.last_trigger = datetime.min

    def on_modified(self, event):
        if event.is_directory or not event.src_path.endswith(self.filepath.name):
            return

        now = datetime.now()
        if (now - self.last_trigger).total_seconds() < DEBOUNCE_SECONDS:
            return

        new_hash = get_file_hash(self.filepath)
        if new_hash == self.last_hash:
            return

        self.last_hash = new_hash
        self.last_trigger = now

        # Retry reading the file in case of locks
        content = ""
        for i in range(5):
            try:
                content = self.filepath.read_text(encoding='utf-8').strip()
                break
            except PermissionError:
                logger.warning(f"File locked, retrying {i+1}/5...")
                time.sleep(0.5)

        if not content:
            return

        logger.info(f"Task file updated! Content length: {len(content)}")
        
        # Extract the latest task
        task_info = extract_latest_task(content)
        
        if task_info["prompt"]:
            logger.info(f"Extracted task: {task_info['prompt'][:80]}...")
            trigger_antigravity_chat(task_info)
        else:
            logger.warning("Could not extract task from file content")


def main():
    logger.info("=" * 60)
    logger.info("Starting Antigravity Auto-Trigger Daemon (Windows)")
    logger.info(f"Watching: {WATCH_FILE}")
    logger.info(f"SDK URL: {ANTIGRAVITY_API_URL}")
    logger.info("=" * 60)
    
    # Check SDK availability
    try:
        from antigravity_automation import AntigravityClient
        logger.info("SUCCESS: antigravity-automation SDK is available")
    except ImportError:
        logger.warning("WARNING: antigravity-automation SDK not found. Install: pip install antigravity-automation")
    
    if not WATCH_FILE.exists():
        WATCH_FILE.touch()

    handler = TaskFileHandler(WATCH_FILE)
    observer = Observer()
    observer.schedule(handler, str(WATCH_FILE.parent), recursive=False)
    observer.start()

    logger.info("Daemon started. Waiting for file updates...")

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        observer.stop()
    observer.join()


if __name__ == "__main__":
    main()
