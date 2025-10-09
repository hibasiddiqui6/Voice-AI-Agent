#!/usr/bin/env python3
"""
Start script for the Voice AI Agent
"""

import subprocess
import sys
import time
from pathlib import Path

def start_backend():
    """Start the FastAPI backend server"""
    print("Starting FastAPI backend server...")
    backend_process = subprocess.Popen([
        sys.executable, "-m", "uvicorn", 
        "app.main:app", 
        "--reload", 
        "--host", "0.0.0.0", 
        "--port", "8000"
    ])
    return backend_process

def start_realtime_processor():
    """Start the LiveKit realtime processor"""
    print("Starting LiveKit realtime processor...")
    realtime_process = subprocess.Popen([
        sys.executable, "-m", "app"
    ])
    return realtime_process

def main():
    """Main function to start both processes"""
    print("Starting Talk AI...")
    
    # Check if we're in the backend directory
    if not Path("app").exists():
        sys.exit(1)
    
    # Start backend server
    backend_process = start_backend()
    time.sleep(3)  # Give backend time to start
    
    # Start realtime processor
    realtime_process = start_realtime_processor()
    
    
    print("Backend API: http://localhost:8000")
    print("Realtime Processor: Running in background")
        
    try:
        # Wait for both processes
        while True:
            time.sleep(1)
            
            # Check if processes are still running
            if backend_process.poll() is not None:
                print("Backend process stopped unexpectedly!")
                break
                
            if realtime_process.poll() is not None:
                print("Realtime processer stopped unexpectedly!")
                break
                
    except KeyboardInterrupt:
        print("\nShutting down...")
        
        # Terminate processes
        backend_process.terminate()
        realtime_process.terminate()
        
        # Wait for graceful shutdown
        try:
            backend_process.wait(timeout=5)
            realtime_process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            print("Force killing processes...")
            backend_process.kill()
            realtime_process.kill()
        
if __name__ == "__main__":
    main()
