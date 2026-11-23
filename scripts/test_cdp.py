import subprocess
import tempfile
import time
import json
import urllib.request
import asyncio
import sys

# Check if websockets is installed or use standard socket / urllib
try:
    import websockets
except ImportError:
    websockets = None

print("websockets available:", websockets is not None)
