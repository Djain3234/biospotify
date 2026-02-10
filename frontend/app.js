// WebSocket connection
let ws = null;
let reconnectAttempts = 0;
const maxReconnectAttempts = 5;

// Signal visualization
const canvas = document.getElementById('signalCanvas');
const ctx = canvas.getContext('2d');
const signalData = [];
const maxDataPoints = 100;

// Initialize canvas
function initCanvas() {
    canvas.width = canvas.offsetWidth;
    canvas.height = canvas.offsetHeight;
}

// Connect to WebSocket
function connect() {
    ws = new WebSocket('ws://127.0.0.1:8765');
    
    ws.onopen = () => {
        console.log('✅ Connected to server');
        reconnectAttempts = 0;
        updateConnectionStatus(true);
    };
    
    ws.onmessage = (event) => {
        const message = JSON.parse(event.data);
        
        if (message.type === 'plant_data') {
            handlePlantData(message.data);
        } else if (message.type === 'health_update') {
            handleHealthUpdate(message.data);
        } else if (message.type === 'analytics_update') {
            handleAnalyticsUpdate(message.data);
        }
    };
    
    ws.onerror = (error) => {
        console.error('❌ WebSocket error:', error);
    };
    
    ws.onclose = () => {
        console.log('👋 Disconnected from server');
        updateConnectionStatus(false);
        
        // Attempt reconnection
        if (reconnectAttempts < maxReconnectAttempts) {
            reconnectAttempts++;
            console.log(`🔄 Reconnecting... (${reconnectAttempts}/${maxReconnectAttempts})`);
            setTimeout(connect, 2000 * reconnectAttempts);
        } else {
            document.getElementById('connectionStatus').textContent = '❌ Connection Failed';
            document.getElementById('connectionStatus').className = 'status-badge status-disconnected';
        }
    };
}

// Update connection status UI
function updateConnectionStatus(connected) {
    const statusElement = document.getElementById('connectionStatus');
    if (connected) {
        statusElement.textContent = '✅ Connected';
        statusElement.className = 'status-badge status-connected';
    } else {
        statusElement.innerHTML = '<span class="loading"></span> Reconnecting...';
        statusElement.className = 'status-badge status-disconnected';
    }
}

// Handle plant sensor data
function handlePlantData(data) {
    const { signal, touch, status } = data;
    
    // Update metrics
    document.getElementById('signalValue').textContent = signal;
    document.getElementById('touchValue').textContent = `${touch}/10`;
    
    // Update sensor status
    const sensorStatusEl = document.getElementById('sensorStatus');
    if (status === 'connected') {
        sensorStatusEl.textContent = '✅ OK';
        sensorStatusEl.style.color = 'var(--accent-green)';
    } else if (status === 'electrodes_disconnected') {
        sensorStatusEl.textContent = '⚠️ Electrodes';
        sensorStatusEl.style.color = 'var(--accent-yellow)';
    } else if (status === 'module_disconnected') {
        sensorStatusEl.textContent = '❌ Module';
        sensorStatusEl.style.color = 'var(--accent-red)';
    } else {
        sensorStatusEl.textContent = '🔄 Init';
        sensorStatusEl.style.color = 'var(--text-secondary)';
    }
    
    // Add to signal visualization
    signalData.push(signal);
    if (signalData.length > maxDataPoints) {
        signalData.shift();
    }
    
    // Draw signal
    drawSignal();
}

// Handle health prediction update
function handleHealthUpdate(data) {
    const { status, confidence, recommendation, action, icon, color, probabilities, method, features } = data;
    
    // Update main health display
    const healthIcon = document.getElementById('healthIcon');
    const healthLabel = document.getElementById('healthLabel');
    const confidenceFill = document.getElementById('confidenceFill');
    const confidenceText = document.getElementById('confidenceText');
    const recommendationEl = document.getElementById('recommendation');
    const methodBadge = document.getElementById('methodBadge');
    
    healthIcon.textContent = icon || '🌿';
    healthLabel.textContent = status.replace('_', ' ').toUpperCase();
    healthLabel.style.color = color || 'var(--text-primary)';
    
    const confidencePercent = Math.round(confidence * 100);
    confidenceFill.style.width = `${confidencePercent}%`;
    confidenceText.textContent = `${confidencePercent}% Confident`;
    
    if (confidencePercent > 70) {
        confidenceFill.style.background = 'linear-gradient(90deg, #10b981, #059669)';
    } else if (confidencePercent > 40) {
        confidenceFill.style.background = 'linear-gradient(90deg, #f59e0b, #d97706)';
    } else {
        confidenceFill.style.background = 'linear-gradient(90deg, #ef4444, #dc2626)';
    }
    
    recommendationEl.textContent = action || recommendation || 'No recommendation available';
    
    // Update method badge
    if (method) {
        if (method === 'ml_model') {
            methodBadge.innerHTML = '<span class="method-badge method-ml">🧠 ML Model</span>';
        } else if (method === 'heuristic_rules') {
            methodBadge.innerHTML = '<span class="method-badge method-heuristic">📊 Heuristic</span>';
        }
    }
    
    // Update probabilities
    if (probabilities) {
        updateProbability('probHealthy', 'probHealthyText', probabilities.healthy || 0);
        updateProbability('probWater', 'probWaterText', probabilities.needs_water || 0);
        updateProbability('probCritical', 'probCriticalText', probabilities.critically_unhealthy || 0);
    }
    
    // Update stability score if available
    if (features && features.stability_score !== undefined) {
        const stabilityScore = (100 - Math.min(features.stability_score, 100)).toFixed(1);
        document.getElementById('stabilityScore').textContent = stabilityScore;
    }
}

// Update probability bar
function updateProbability(barId, textId, value) {
    const percent = Math.round(value * 100);
    document.getElementById(barId).style.width = `${percent}%`;
    document.getElementById(textId).textContent = `${percent}%`;
}

// Handle analytics update
function handleAnalyticsUpdate(data) {
    const { total_predictions, average_confidence, trend, current_status, status_distribution } = data;
    
    // Update analytics display
    document.getElementById('totalPredictions').textContent = total_predictions || 0;
    
    const avgConfPercent = Math.round((average_confidence || 0) * 100);
    document.getElementById('avgConfidence').textContent = `${avgConfPercent}%`;
    
    // Update trend with emoji
    const trendEl = document.getElementById('healthTrend');
    if (trend === 'improving') {
        trendEl.textContent = '📈';
        trendEl.title = 'Improving';
    } else if (trend === 'declining') {
        trendEl.textContent = '📉';
        trendEl.title = 'Declining';
    } else if (trend === 'stable') {
        trendEl.textContent = '➡️';
        trendEl.title = 'Stable';
    } else {
        trendEl.textContent = '⏳';
        trendEl.title = 'Insufficient data';
    }
    
    // Update current state
    const stateEl = document.getElementById('currentState');
    if (current_status === 'healthy') {
        stateEl.textContent = '✅';
        stateEl.title = 'Healthy';
    } else if (current_status === 'needs_water') {
        stateEl.textContent = '💧';
        stateEl.title = 'Needs water';
    } else if (current_status === 'critically_unhealthy') {
        stateEl.textContent = '🚨';
        stateEl.title = 'Critical';
    } else {
        stateEl.textContent = '❓';
        stateEl.title = 'Unknown';
    }
}

// Draw signal visualization
function drawSignal() {
    const width = canvas.width;
    const height = canvas.height;
    
    // Clear canvas
    ctx.fillStyle = 'rgba(0, 0, 0, 0.3)';
    ctx.fillRect(0, 0, width, height);
    
    if (signalData.length < 2) return;
    
    // Draw grid
    ctx.strokeStyle = 'rgba(255, 255, 255, 0.1)';
    ctx.lineWidth = 1;
    for (let i = 0; i < 5; i++) {
        const y = (height / 5) * i;
        ctx.beginPath();
        ctx.moveTo(0, y);
        ctx.lineTo(width, y);
        ctx.stroke();
    }
    
    // Draw signal line
    const step = width / maxDataPoints;
    const scaleY = height / 1024; // Arduino ADC is 0-1023
    
    ctx.strokeStyle = '#10b981';
    ctx.lineWidth = 2;
    ctx.beginPath();
    
    for (let i = 0; i < signalData.length; i++) {
        const x = i * step;
        const y = height - (signalData[i] * scaleY);
        
        if (i === 0) {
            ctx.moveTo(x, y);
        } else {
            ctx.lineTo(x, y);
        }
    }
    
    ctx.stroke();
    
    // Draw glow effect
    ctx.shadowBlur = 10;
    ctx.shadowColor = '#10b981';
    ctx.stroke();
    ctx.shadowBlur = 0;
    
    // Draw current value indicator
    if (signalData.length > 0) {
        const lastValue = signalData[signalData.length - 1];
        const lastX = (signalData.length - 1) * step;
        const lastY = height - (lastValue * scaleY);
        
        ctx.fillStyle = '#10b981';
        ctx.beginPath();
        ctx.arc(lastX, lastY, 4, 0, Math.PI * 2);
        ctx.fill();
    }
}

// Request manual health check
function requestHealthCheck() {
    if (ws && ws.readyState === WebSocket.OPEN) {
        ws.send(JSON.stringify({ type: 'request_health_check' }));
        console.log('🔄 Manual health check requested');
    }
}

// Request analytics
function requestAnalytics() {
    if (ws && ws.readyState === WebSocket.OPEN) {
        ws.send(JSON.stringify({ type: 'request_analytics' }));
    }
}

// Create animated background leaves
function createBackgroundAnimation() {
    const bg = document.getElementById('bgAnimation');
    const leafCount = 10;
    
    for (let i = 0; i < leafCount; i++) {
        const leaf = document.createElement('div');
        leaf.className = 'leaf';
        leaf.textContent = '🌿';
        leaf.style.left = `${Math.random() * 100}%`;
        leaf.style.top = `${Math.random() * 100}%`;
        leaf.style.animationDelay = `${Math.random() * 20}s`;
        leaf.style.animationDuration = `${15 + Math.random() * 10}s`;
        bg.appendChild(leaf);
    }
}

// Initialize
window.addEventListener('load', () => {
    initCanvas();
    createBackgroundAnimation();
    connect();
    
    // Request analytics periodically
    setInterval(requestAnalytics, 10000); // Every 10 seconds
});

// Handle window resize
window.addEventListener('resize', () => {
    initCanvas();
    drawSignal();
});