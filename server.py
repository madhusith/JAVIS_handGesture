import asyncio
import logging
import os
import threading
import time
import webbrowser
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles
import psutil

# Import native mac controls
from modules import mac_control as mac

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("JarvisServer")

app = FastAPI(title="Jarvis Gesture Control Server")

# WebSocket active connections
active_connections = set()


async def telemetry_sender():
    """Background task to periodically broadcast system metrics to connected Web UIs."""
    while True:
        if active_connections:
            try:
                # Read hardware metrics
                cpu = psutil.cpu_percent(interval=None)
                ram = psutil.virtual_memory().percent
                disk = psutil.disk_usage("/").percent

                data = {
                    "type": "telemetry",
                    "cpu": cpu,
                    "ram": ram,
                    "disk": disk,
                }
                # Broadcast
                for websocket in list(active_connections):
                    try:
                        await websocket.send_json(data)
                    except Exception:
                        active_connections.remove(websocket)
            except Exception as e:
                logger.error(f"Error in telemetry sender: {e}")
        await asyncio.sleep(1.0)


@app.on_event("startup")
async def startup_event():
    # Start the telemetry broadcaster background task
    asyncio.create_task(telemetry_sender())
    
    # Auto-open browser after a short delay
    def open_browser():
        time.sleep(1.5)
        logger.info("Opening Jarvis Web Dashboard in browser...")
        webbrowser.open("http://localhost:8000")

    threading.Thread(target=open_browser, daemon=True).start()


@app.websocket("/ws/gestures")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    active_connections.add(websocket)
    logger.info("Web client connected to gestures websocket.")

    # Send initial log
    await websocket.send_json({
        "type": "log",
        "message": "Connected to macOS Backend server.",
    })
    
    try:
        while True:
            # Wait for gesture/cursor events from browser
            data = await websocket.receive_json()
            msg_type = data.get("type")

            if msg_type == "cursor":
                x = data.get("x")
                y = data.get("y")
                if x is not None and y is not None:
                    mac.move_cursor(x, y)

            elif msg_type == "click":
                mac.mouse_click()
                await websocket.send_json({
                    "type": "log",
                    "message": "Executed Left Click.",
                })

            elif msg_type == "mouse_down":
                mac.mouse_down()
                await websocket.send_json({
                    "type": "log",
                    "message": "Mouse Down / Drag Initiated.",
                })

            elif msg_type == "mouse_up":
                mac.mouse_up()
                await websocket.send_json({
                    "type": "log",
                    "message": "Mouse Up / Drag Released.",
                })

            elif msg_type == "right_click":
                import pyautogui
                pyautogui.rightClick()
                await websocket.send_json({
                    "type": "log",
                    "message": "Executed Right Click.",
                })

            elif msg_type == "scroll":
                import pyautogui
                delta = data.get("delta", 0)
                pyautogui.scroll(int(delta))
                await websocket.send_json({
                    "type": "log",
                    "message": f"Scrolled {'Up' if delta > 0 else 'Down'}.",
                })

            elif msg_type == "volume_adjust":
                delta = data.get("delta", 0)
                new_vol = mac.adjust_volume(int(delta))
                await websocket.send_json({
                    "type": "log",
                    "message": f"Adjusted System Volume to {new_vol}%.",
                })
                # Send volume update
                await websocket.send_json({
                    "type": "volume_update",
                    "volume": new_vol,
                    "muted": mac.is_muted()
                })

            elif msg_type == "mute_toggle":
                muted = mac.toggle_mute()
                new_vol = mac.get_volume()
                await websocket.send_json({
                    "type": "log",
                    "message": f"Mute toggled: {'MUTED' if muted else 'UNMUTED'}.",
                })
                await websocket.send_json({
                    "type": "volume_update",
                    "volume": new_vol,
                    "muted": muted
                })

            elif msg_type == "media":
                action = data.get("action")
                if action == "next":
                    mac.media_next()
                    await websocket.send_json({"type": "log", "message": "Media Track Skipped (Next)."})
                elif action == "prev":
                    mac.media_prev()
                    await websocket.send_json({"type": "log", "message": "Media Track Skipped (Previous)."})
                elif action == "play_pause":
                    mac.media_play_pause()
                    await websocket.send_json({"type": "log", "message": "Media Play/Pause toggled."})

            elif msg_type == "key":
                char = data.get("char", "").upper()
                if char:
                    # Execute keystrokes
                    import pyautogui
                    if char == "BACK":
                        pyautogui.press("backspace")
                        log_msg = "Pressed BACKSPACE"
                    elif char == "SPACE":
                        pyautogui.press("space")
                        log_msg = "Pressed SPACE"
                    elif char == "CLOSE" or char == "CLEAR" or char == "SHOW_KEYBOARD":
                        # Handled in UI state, no OS keystroke
                        log_msg = f"Virtual Keyboard Command: {char}"
                    else:
                        pyautogui.write(char.lower())
                        log_msg = f"Typed Character: {char.lower()}"

                    await websocket.send_json({
                        "type": "log",
                        "message": log_msg,
                    })

    except WebSocketDisconnect:
        logger.info("Web client disconnected.")
        if websocket in active_connections:
            active_connections.remove(websocket)
        mac.release_mouse()
    except Exception as e:
        logger.error(f"Error handling WebSocket message: {e}")
        if websocket in active_connections:
            active_connections.remove(websocket)


# Mount Web UI static directory (creates it if not exists, but we will write it soon)
os.makedirs("web_ui", exist_ok=True)
app.mount("/", StaticFiles(directory="web_ui", html=True), name="static")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("server:app", host="127.0.0.1", port=8000, reload=True)
