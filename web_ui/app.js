// ================= WEB SOCKET CONNECTION =================
let socket = null;
const serverUrl = `ws://${window.location.host}/ws/gestures`;
let isConnected = false;

function connectBackend() {
    socket = new WebSocket(serverUrl);
    
    socket.onopen = () => {
        isConnected = true;
        addLog("Connected to J.A.R.V.I.S. backend.");
        updateTaskStatus("Active", "Hand gestures control online");
    };
    
    socket.onclose = () => {
        isConnected = false;
        addLog("Connection lost. Reconnecting...");
        updateTaskStatus("Offline", "Check server.py status");
        setTimeout(connectBackend, 2000);
    };
    
    socket.onerror = (err) => {
        logger("WebSocket error: " + err);
    };
    
    socket.onmessage = (event) => {
        try {
            const data = JSON.parse(event.data);
            if (data.type === "telemetry") {
                updateGauges(data.cpu, data.ram, data.disk);
            } else if (data.type === "log") {
                addLog(data.message);
            } else if (data.type === "volume_update") {
                updateVolumeUI(data.volume, data.muted);
            }
        } catch (e) {
            console.error("Error reading socket message", e);
        }
    };
}

// Send control packet to Python
function sendControl(payload) {
    if (isConnected && socket && socket.readyState === WebSocket.OPEN) {
        socket.send(JSON.stringify(payload));
    }
}

// ================= LOG CONSOLE =================
const logConsole = document.getElementById("log-console");

function addLog(message) {
    const now = new Date();
    const timeStr = now.toTimeString().split(" ")[0];
    
    const entry = document.createElement("div");
    entry.className = "log-entry";
    entry.innerHTML = `<span class="log-time">[${timeStr}]</span><span class="log-msg">${message}</span>`;
    
    logConsole.appendChild(entry);
    logConsole.scrollTop = logConsole.scrollHeight;
    
    // Limit log lines to 20
    while (logConsole.childElementCount > 20) {
        logConsole.removeChild(logConsole.firstChild);
    }
}

// ================= CLOCK & DATE =================
function updateTime() {
    const now = new Date();
    
    // Time format: 10:42:05 PM
    let hours = now.getHours();
    const minutes = String(now.getMinutes()).padStart(2, '0');
    const seconds = String(now.getSeconds()).padStart(2, '0');
    const ampm = hours >= 12 ? 'PM' : 'AM';
    hours = hours % 12;
    hours = hours ? hours : 12; // key 12 instead of 0
    document.getElementById("hud-time").innerText = `${hours}:${minutes}:${seconds} ${ampm}`;
    
    // Date format: Sunday, 11 August 2024
    const options = { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' };
    document.getElementById("hud-date").innerText = now.toLocaleDateString('en-US', options);
}
setInterval(updateTime, 1000);
updateTime();

// ================= SYSTEM GAUGES =================
function updateGauges(cpu, ram, disk) {
    document.getElementById("txt-cpu").innerText = `${Math.round(cpu)}%`;
    document.getElementById("txt-ram").innerText = `${Math.round(ram)}%`;
    document.getElementById("txt-disk").innerText = `${Math.round(disk)}%`;
    
    // Circular stroke length = 251.2
    const setOffset = (id, val) => {
        const fill = document.getElementById(id);
        const offset = 251.2 - (251.2 * val) / 100;
        fill.style.strokeDashoffset = offset;
    };
    
    setOffset("gauge-cpu", cpu);
    setOffset("gauge-ram", ram);
    setOffset("gauge-disk", disk);
}

// ================= VOLUME DISPLAY =================
function updateVolumeUI(volume, muted) {
    addLog(`System Volume: ${volume}% ${muted ? '(MUTED)' : ''}`);
}

// ================= TASK STATUS =================
function updateTaskStatus(status, detail) {
    document.getElementById("task-status").innerText = status;
    document.getElementById("task-detail").innerText = detail;
}

// ================= VIRTUAL KEYBOARD =================
const kbdContainer = document.getElementById("virtual-keyboard-container");
let keyboardVisible = false;
let typedText = "";

const keyboardLayout = [
    ["Q", "W", "E", "R", "T", "Y", "U", "I", "O", "P"],
    ["A", "S", "D", "F", "G", "H", "J", "K", "L"],
    ["Z", "X", "C", "V", "B", "N", "M", { label: "BACK", class: "wide" }],
    [{ label: "CLOSE", class: "wide" }, { label: "SPACE", class: "space-key" }, { label: "CLEAR", class: "wide" }]
];

function initVirtualKeyboard() {
    kbdContainer.innerHTML = `
        <div class="kbd-preview">
            <span id="kbd-typed-text">TYPED: </span>
            <span class="kbd-caret"></span>
        </div>
        <div class="kbd-rows"></div>
    `;
    
    const rowsContainer = kbdContainer.querySelector(".kbd-rows");
    
    keyboardLayout.forEach(row => {
        const rowDiv = document.createElement("div");
        rowDiv.className = "kbd-row";
        
        row.forEach(key => {
            const btn = document.createElement("button");
            btn.className = "kbd-key";
            
            let label = "";
            if (typeof key === "string") {
                label = key;
                btn.dataset.key = key;
            } else {
                label = key.label;
                btn.dataset.key = key.label;
                btn.classList.add(key.class);
            }
            
            btn.innerHTML = `${label}<div class="dwell-bar"></div>`;
            rowDiv.appendChild(btn);
        });
        
        rowsContainer.appendChild(rowDiv);
    });
}
initVirtualKeyboard();

function updateKeyboardPreview() {
    document.getElementById("kbd-typed-text").innerText = "TYPED: " + typedText.slice(-35);
}

function handleVirtualKeyTrigger(key) {
    // Flash visual feedback
    const btn = kbdContainer.querySelector(`[data-key="${key}"]`);
    if (btn) {
        btn.classList.add("active-flash");
        setTimeout(() => btn.classList.remove("active-flash"), 150);
    }
    
    // Execute key action
    if (key === "CLOSE") {
        kbdContainer.classList.add("hidden");
        keyboardVisible = false;
        addLog("Virtual Keyboard Closed.");
    } else if (key === "CLEAR") {
        typedText = "";
        updateKeyboardPreview();
    } else if (key === "BACK") {
        typedText = typedText.slice(0, -1);
        updateKeyboardPreview();
        sendControl({ type: "key", char: "BACK" });
    } else if (key === "SPACE") {
        typedText += " ";
        updateKeyboardPreview();
        sendControl({ type: "key", char: "SPACE" });
    } else {
        typedText += key.toLowerCase();
        updateKeyboardPreview();
        sendControl({ type: "key", char: key });
    }
}

// Toggle keyboard visibility from quick access
function toggleKeyboard() {
    keyboardVisible = !keyboardVisible;
    if (keyboardVisible) {
        kbdContainer.classList.remove("hidden");
        addLog("Virtual Keyboard Opened.");
    } else {
        kbdContainer.classList.add("hidden");
        addLog("Virtual Keyboard Closed.");
    }
}

function triggerQuickAccess(app) {
    addLog(`Opening Quick Access: ${app}`);
    if (app === "Settings") {
        toggleKeyboard();
    } else if (app === "Browser") {
        sendControl({ type: "log", message: "Opening web browser..." });
    }
}

// ================= WEBCAM & MEDIAPIPE =================
const video = document.getElementById("webcam");
const canvas = document.getElementById("feed-canvas");
const ctx = canvas.getContext("2d");

let handLandmarker = null;
let runningMode = "VIDEO";

async function initHandTracking() {
    addLog("Loading Hand Landmarker models...");
    updateTaskStatus("Calibrating", "Loading computer vision model...");
    
    try {
        const vision = await FilesetResolver.forVisionTasks(
            "https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@0.10.8/wasm"
        );
        handLandmarker = await HandLandmarker.createFromOptions(vision, {
            baseOptions: {
                modelAssetPath: "https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker_bundle/float16/1/hand_landmarker_bundle.task",
                delegate: "GPU"
            },
            runningMode: runningMode,
            numHands: 1
        });
        
        addLog("Landmarker models loaded successfully.");
        startCamera();
    } catch (err) {
        addLog("Error loading MediaPipe Landmarker: " + err);
        updateTaskStatus("Error", "Model load failed");
    }
}

function startCamera() {
    navigator.mediaDevices.getUserMedia({
        video: { width: 960, height: 540 }
    }).then((stream) => {
        video.srcObject = stream;
        video.addEventListener("loadeddata", () => {
            canvas.width = video.videoWidth;
            canvas.height = video.videoHeight;
            addLog("Camera feed connected. Tracking active.");
            updateTaskStatus("Tracking", "Awaiting hand gesture input");
            requestAnimationFrame(predictLoop);
        });
    }).catch((err) => {
        addLog("Camera access denied: " + err);
        updateTaskStatus("Camera Blocked", "Please allow camera access");
    });
}

// ================= GESTURE ENGINE & EVENT CONTROLLER =================
// Coordinate smoothing
const smoothQueueX = [];
const smoothQueueY = [];
const SMOOTH_MAX = 5;

function getSmoothedCoords(x, y) {
    smoothQueueX.push(x);
    smoothQueueY.push(y);
    if (smoothQueueX.length > SMOOTH_MAX) smoothQueueX.shift();
    if (smoothQueueY.length > SMOOTH_MAX) smoothQueueY.shift();
    
    const avgX = smoothQueueX.reduce((a, b) => a + b, 0) / smoothQueueX.length;
    const avgY = smoothQueueY.reduce((a, b) => a + b, 0) / smoothQueueY.length;
    return { x: avgX, y: avgY };
}

// Particle Trail
const trailPoints = [];
const TRAIL_MAX = 12;

function drawParticleTrail(point) {
    if (point) {
        trailPoints.push({ ...point, age: 0 });
    }
    
    if (trailPoints.length > TRAIL_MAX) {
        trailPoints.shift();
    }
    
    ctx.lineWidth = 2;
    for (let i = 0; i < trailPoints.length; i++) {
        const p = trailPoints[i];
        const ageRatio = i / trailPoints.length;
        ctx.beginPath();
        ctx.arc(p.x, p.y, 6 * ageRatio, 0, 2 * Math.PI);
        ctx.fillStyle = `rgba(0, 229, 255, ${0.6 * ageRatio})`;
        ctx.fill();
    }
}

// Math helpers
function dist(p1, p2) {
    return Math.hypot(p1.x - p2.x, p1.y - p2.y);
}

// Gesture State variables
let currentGesture = "UNKNOWN";
let lastGesture = "UNKNOWN";

let isPinching = false;
let isPinchingMiddle = false;

// Dwell click helpers
let dwellAnchor = null;
let dwellStartTime = 0;
let dwellDuration = 800; // ms to hover to select
let dwellProgress = 0.0;
let currentDwellKey = null;

// Volume adjustment helpers
let volumeStartVal = null;
let volumeStartY = 0;
let lastVolumeTime = 0;

// Fist mute helpers
let fistStartTime = 0;
let fistTriggered = false;

// Swipe track helpers
let swipeStartX = 0;
let swipeStartTime = 0;
let lastSwipeTime = 0;

function classifyGesture(landmarks, handedness) {
    // 0: Wrist, 4: Thumb Tip, 8: Index Tip, 12: Middle Tip, 16: Ring Tip, 20: Pinky Tip
    // Knuckles: 9: Middle MCP
    const wrist = landmarks[0];
    const middleMCP = landmarks[9];
    const handScale = dist(wrist, middleMCP) + 1e-6;
    
    // Calculate fingers up
    const fingers = [0, 0, 0, 0, 0]; // [thumb, index, middle, ring, pinky]
    
    // Thumb: Check x coordinate relative to IP joint
    const thumbTip = landmarks[4];
    const thumbIP = landmarks[3];
    if (handedness === "Right") {
        fingers[0] = thumbTip.x < thumbIP.x ? 1 : 0;
    } else {
        fingers[0] = thumbTip.x > thumbIP.x ? 1 : 0;
    }
    
    // Other fingers: Check if tip is above PIP joint (smaller y coordinate is higher)
    const fingerTips = [8, 12, 16, 20];
    const fingerPIPs = [6, 10, 14, 18];
    for (let i = 0; i < 4; i++) {
        fingers[i + 1] = landmarks[fingerTips[i]].y < landmarks[fingerPIPs[i]].y ? 1 : 0;
    }
    
    // Calculate Pinch (Thumb + Index)
    const indexTip = landmarks[8];
    const normalizedPinch = dist(thumbTip, indexTip) / handScale;
    const pinchIndexActive = normalizedPinch < 0.45;
    
    // Calculate Pinch Middle (Thumb + Middle)
    const middleTip = landmarks[12];
    const normalizedPinchMiddle = dist(thumbTip, middleTip) / handScale;
    const pinchMiddleActive = normalizedPinchMiddle < 0.45;
    
    // Gesture Mapping
    if (pinchIndexActive) return "PINCH";
    if (pinchMiddleActive) return "PINCH_MIDDLE";
    
    const sumFingers = fingers.reduce((a, b) => a + b, 0);
    if (sumFingers === 0) return "FIST";
    if (sumFingers === 5) return "OPEN_PALM";
    
    if (fingers[0] === 0 && fingers[1] === 1 && fingers[2] === 0 && fingers[3] === 0 && fingers[4] === 0) {
        return "POINT";
    }
    if (fingers[0] === 0 && fingers[1] === 1 && fingers[2] === 1 && fingers[3] === 0 && fingers[4] === 0) {
        return "TWO_FINGER";
    }
    if (fingers[0] === 0 && fingers[1] === 1 && fingers[2] === 1 && fingers[3] === 1 && fingers[4] === 0) {
        return "THREE_FINGER";
    }
    
    return "UNKNOWN";
}

function processGestureEvents(gesture, landmarks, handedness) {
    // Keep track of active item highlighted in right column
    updateGestureListHighlight(gesture);
    
    const now = Date.now();
    const wrist = landmarks[0];
    const indexTip = landmarks[8];
    
    // 1. CURSOR CONTROL & DWELL CLICKS (Active during POINT or PINCH)
    if (gesture === "POINT" || gesture === "PINCH" || gesture === "PINCH_MIDDLE") {
        // Smooth coordinates (Note: raw coordinates are 0 to 1)
        const smoothed = getSmoothedCoords(indexTip.x, indexTip.y);
        
        // Convert to client coordinates for hover testing
        const rect = canvas.getBoundingClientRect();
        
        // Flipped horizontally (1 - x) because the webcam video is mirrored in CSS
        const clientX = rect.left + (1 - smoothed.x) * rect.width;
        const clientY = rect.top + smoothed.y * rect.height;
        
        // Track visual reticle position
        drawReticle(1 - smoothed.x, smoothed.y, dwellProgress);
        
        // Draw particle trail on canvas
        const canvasX = (1 - smoothed.x) * canvas.width;
        const canvasY = smoothed.y * canvas.height;
        drawParticleTrail({ x: canvasX, y: canvasY });
        
        // Send cursor move to OS (except if keyboard is open and hovering over it)
        const hoveredElement = document.elementFromPoint(clientX, clientY);
        let inKeyboard = false;
        
        if (hoveredElement) {
            const keyBtn = hoveredElement.closest(".kbd-key");
            
            if (keyBtn) {
                inKeyboard = true;
                const keyLabel = keyBtn.dataset.key;
                
                // Handle keyboard dwell logic
                if (currentDwellKey !== keyLabel) {
                    currentDwellKey = keyLabel;
                    dwellStartTime = now;
                    dwellProgress = 0;
                    // Reset all other key dwell bars
                    document.querySelectorAll(".kbd-key .dwell-bar").forEach(bar => bar.style.width = "0%");
                } else {
                    const elapsed = now - dwellStartTime;
                    dwellProgress = Math.min(1.0, elapsed / dwellDuration);
                    const dwellBar = keyBtn.querySelector(".dwell-bar");
                    if (dwellBar) {
                        dwellBar.style.width = `${dwellProgress * 100}%`;
                    }
                    
                    if (elapsed >= dwellDuration) {
                        handleVirtualKeyTrigger(keyLabel);
                        // Reset
                        currentDwellKey = null;
                        dwellProgress = 0;
                        if (dwellBar) dwellBar.style.width = "0%";
                    }
                }
            }
        }
        
        if (!inKeyboard) {
            // Reset keyboard dwell
            currentDwellKey = null;
            dwellProgress = 0;
            document.querySelectorAll(".kbd-key .dwell-bar").forEach(bar => bar.style.width = "0%");
            
            // Standard OS Cursor Move
            sendControl({ type: "cursor", x: smoothed.x, y: smoothed.y });
            updateTaskStatus("Active", `Cursor navigation: X=${smoothed.x.toFixed(2)}, Y=${smoothed.y.toFixed(2)}`);
        }
    } else {
        // Reset dwell
        currentDwellKey = null;
        dwellProgress = 0;
        document.querySelectorAll(".kbd-key .dwell-bar").forEach(bar => bar.style.width = "0%");
        trailPoints.length = 0;
    }
    
    // 2. PINCH LEFT CLICK EDGE TRIGGERS
    if (gesture === "PINCH") {
        if (!isPinching) {
            isPinching = true;
            sendControl({ type: "mouse_down" });
        }
    } else {
        if (isPinching) {
            isPinching = false;
            sendControl({ type: "mouse_up" });
        }
    }
    
    // 3. PINCH MIDDLE RIGHT CLICK TRIGGERS
    if (gesture === "PINCH_MIDDLE") {
        if (!isPinchingMiddle) {
            isPinchingMiddle = true;
            sendControl({ type: "right_click" });
        }
    } else {
        if (isPinchingMiddle) {
            isPinchingMiddle = false;
        }
    }
    
    // 4. FIST BRIEF HOLD -> MUTE TOGGLE / PLAY PAUSE
    if (gesture === "FIST") {
        if (fistStartTime === 0) {
            fistStartTime = now;
            fistTriggered = false;
        } else if (!fistTriggered && (now - fistStartTime > 350)) {
            fistTriggered = true;
            // Send mute toggle or media play/pause
            sendControl({ type: "mute_toggle" });
        }
    } else {
        fistStartTime = 0;
        fistTriggered = false;
    }
    
    // 5. TWO FINGER -> VOLUME CONTROL (Vertical Y dragging)
    if (gesture === "TWO_FINGER") {
        const y = indexTip.y;
        if (volumeStartY === 0) {
            volumeStartY = y;
            lastVolumeTime = now;
        } else if (now - lastVolumeTime > 100) {
            const dy = volumeStartY - y; // moving up = positive
            if (Math.abs(dy) > 0.02) {
                const delta = Math.round(dy * 250);
                sendControl({ type: "volume_adjust", delta: delta });
                volumeStartY = y;
                lastVolumeTime = now;
            }
        }
    } else {
        volumeStartY = 0;
    }

    // 6. THREE FINGER -> SCROLL (Vertical Y dragging)
    if (gesture === "THREE_FINGER") {
        const y = indexTip.y;
        if (volumeStartY === 0) {
            volumeStartY = y;
            lastVolumeTime = now;
        } else if (now - lastVolumeTime > 100) {
            const dy = volumeStartY - y; // moving up = positive
            if (Math.abs(dy) > 0.02) {
                const delta = dy > 0 ? 3 : -3;
                sendControl({ type: "scroll", delta: delta });
                volumeStartY = y;
                lastVolumeTime = now;
            }
        }
    }
    
    // 7. OPEN PALM SWIPE -> MEDIA PREV / NEXT
    if (gesture === "OPEN_PALM") {
        const x = wrist.x;
        if (swipeStartX === 0) {
            swipeStartX = x;
            swipeStartTime = now;
        } else {
            const elapsed = now - swipeStartTime;
            if (elapsed < 400) {
                const dx = x - swipeStartX;
                // High horizontal displacement and cooldown > 800ms
                if (Math.abs(dx) > 0.22 && now - lastSwipeTime > 800) {
                    // Mirrored: dx < 0 is swipe right (Next track in physical movement)
                    const mediaAction = dx < 0 ? "next" : "prev";
                    sendControl({ type: "media", action: mediaAction });
                    lastSwipeTime = now;
                    swipeStartX = x;
                    swipeStartTime = now;
                }
            } else {
                swipeStartX = x;
                swipeStartTime = now;
            }
        }
    } else {
        swipeStartX = 0;
        swipeStartTime = 0;
    }
}

// Update Active Gesture items in Right list
function updateGestureListHighlight(activeGesture) {
    document.querySelectorAll(".gesture-item").forEach(item => {
        item.classList.remove("active");
    });
    
    // We map PINCH_MIDDLE to RIGHT_CLICK highlight
    let itemId = "gesture-" + activeGesture;
    if (activeGesture === "PINCH_MIDDLE") {
        itemId = "gesture-PINCH_MIDDLE";
    }
    
    const activeItem = document.getElementById(itemId);
    if (activeItem) {
        activeItem.classList.add("active");
    }
}

// Draw Reticle around cursor on canvas overlay
function drawReticle(normX, normY, progress) {
    const x = normX * canvas.width;
    const y = normY * canvas.height;
    const time = Date.now() / 1000;
    
    ctx.strokeStyle = "#00e5ff";
    ctx.lineWidth = 1;
    
    // Outer rotating hex
    ctx.save();
    ctx.translate(x, y);
    ctx.rotate(time * 0.7);
    drawPolygon(0, 0, 32, 6);
    ctx.restore();
    
    // Inner counter-rotating hex
    ctx.save();
    ctx.translate(x, y);
    ctx.rotate(-time * 0.4);
    ctx.strokeStyle = "#ff9d00";
    drawPolygon(0, 0, 42, 6);
    ctx.restore();
    
    // Target ring
    ctx.beginPath();
    ctx.arc(x, y, 52, 0, 2 * Math.PI);
    ctx.strokeStyle = "#00e5ff";
    ctx.stroke();
    
    // Center point
    ctx.beginPath();
    ctx.arc(x, y, 3, 0, 2 * Math.PI);
    ctx.fillStyle = "#ffffff";
    ctx.fill();
    
    // Dashed outer ring
    ctx.beginPath();
    ctx.arc(x, y, 60, 0, 2 * Math.PI);
    ctx.setLineDash([8, 12]);
    ctx.strokeStyle = "rgba(0, 229, 255, 0.6)";
    ctx.stroke();
    ctx.setLineDash([]); // Reset
    
    // Dwell progress circle
    if (progress > 0) {
        ctx.beginPath();
        // Start from top (-Math.PI/2) and draw based on progress
        ctx.arc(x, y, 70, -Math.PI / 2, (-Math.PI / 2) + (2 * Math.PI * progress));
        ctx.strokeStyle = "#ff9d00";
        ctx.lineWidth = 3;
        ctx.stroke();
    }
}

function drawPolygon(x, y, radius, sides) {
    ctx.beginPath();
    for (let i = 0; i < sides; i++) {
        const angle = (i * 2 * Math.PI) / sides;
        const px = x + radius * Math.cos(angle);
        const py = y + radius * Math.sin(angle);
        if (i === 0) ctx.moveTo(px, py);
        else ctx.lineTo(px, py);
    }
    ctx.closePath();
    ctx.stroke();
}

// Draw hand skeleton lines
function drawSkeleton(landmarks) {
    const connections = [
        [0, 1], [1, 2], [2, 3], [3, 4], // thumb
        [0, 5], [5, 6], [6, 7], [7, 8], // index
        [5, 9], [9, 10], [10, 11], [11, 12], // middle
        [9, 13], [13, 14], [14, 15], [15, 16], // ring
        [13, 17], [17, 18], [18, 19], [19, 20], // pinky
        [0, 17]
    ];
    
    ctx.strokeStyle = "rgba(0, 229, 255, 0.75)";
    ctx.lineWidth = 2.5;
    ctx.shadowBlur = 4;
    ctx.shadowColor = "#00e5ff";
    
    connections.forEach(([i, j]) => {
        // Mirrored coordinate drawing (1 - x)
        const x1 = (1 - landmarks[i].x) * canvas.width;
        const y1 = landmarks[i].y * canvas.height;
        const x2 = (1 - landmarks[j].x) * canvas.width;
        const y2 = landmarks[j].y * canvas.height;
        
        ctx.beginPath();
        ctx.moveTo(x1, y1);
        ctx.lineTo(x2, y2);
        ctx.stroke();
    });
    
    // Draw joints
    ctx.shadowBlur = 0; // reset
    landmarks.forEach(lm => {
        ctx.beginPath();
        ctx.arc((1 - lm.x) * canvas.width, lm.y * canvas.height, 4, 0, 2 * Math.PI);
        ctx.fillStyle = "#ffffff";
        ctx.fill();
        ctx.strokeStyle = "#00e5ff";
        ctx.lineWidth = 1;
        ctx.stroke();
    });
}

// Predict Loop triggered on requestAnimationFrame
let lastVideoTime = -1;
async function predictLoop() {
    if (video.currentTime !== lastVideoTime) {
        lastVideoTime = video.currentTime;
        
        // Clear canvas
        ctx.clearRect(0, 0, canvas.width, canvas.height);
        
        // Run detection
        const startTimeMs = performance.now();
        const results = handLandmarker.detectForVideo(video, startTimeMs);
        
        if (results.landmarks && results.landmarks.length > 0) {
            const landmarks = results.landmarks[0];
            const handedness = results.handedness[0][0].categoryName;
            
            // 1. Draw hand skeleton overlay
            drawSkeleton(landmarks);
            
            // 2. Compute gesture
            const gesture = classifyGesture(landmarks, handedness);
            
            // 3. Process events
            processGestureEvents(gesture, landmarks, handedness);
        } else {
            // No hands detected
            updateGestureListHighlight("UNKNOWN");
            updateTaskStatus("Standby", "Awaiting your command");
            trailPoints.length = 0;
        }
    }
    
    requestAnimationFrame(predictLoop);
}

// Shut down button helper
document.getElementById("btn-shutdown").addEventListener("click", () => {
    addLog("System shutdown request sent.");
    sendControl({ type: "shutdown" });
});

document.getElementById("btn-power").addEventListener("click", () => {
    addLog("Closing J.A.R.V.I.S. interface...");
    window.close();
});

// Start everything
connectBackend();
initHandTracking();
