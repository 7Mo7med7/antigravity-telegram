
import sys
import os
from pathlib import Path

print(f"Python version: {sys.version}")
print(f"cwd: {os.getcwd()}")
print(f"PYTHONPATH: {os.environ.get('PYTHONPATH')}")
print(f"sys.path: {sys.path}")

try:
    import mcp
    print("mcp module found")
except ImportError:
    print("mcp module NOT found")

try:
    from src.main import AntigravityMobileCommand
    print("src.main found")
except ImportError as e:
    print(f"src.main NOT found: {e}")
