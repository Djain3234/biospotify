#!/bin/bash
# 🌱 Plant Health Monitor - Quick Start Script

echo "======================================================================"
echo "  🌱 PLANT HEALTH MONITORING SYSTEM - QUICK START"
echo "======================================================================"
echo ""

# Check Python
if ! command -v python3 &> /dev/null; then
    echo "❌ Python 3 not found! Please install Python 3.8+"
    exit 1
fi

echo "✅ Python found: $(python3 --version)"

# Check if requirements installed
echo ""
echo "📦 Checking dependencies..."
python3 -c "import websockets, librosa, tensorflow" 2>/dev/null
if [ $? -ne 0 ]; then
    echo "⚠️  Dependencies not installed. Installing now..."
    pip install -r requirements.txt
    if [ $? -ne 0 ]; then
        echo "❌ Installation failed. Please run: pip install -r requirements.txt"
        exit 1
    fi
    echo "✅ Dependencies installed successfully"
else
    echo "✅ All dependencies found"
fi

# Check Arduino connection
echo ""
echo "🔌 Checking Arduino connection..."
if ls /dev/tty* 2>/dev/null | grep -q "USB\|ACM"; then
    echo "✅ Arduino likely connected"
else
    echo "⚠️  Arduino not detected. Please connect Arduino and restart."
fi

# Check if model exists
echo ""
echo "🧠 Checking ML model..."
if [ -f "models/plant_health_cnn.h5" ]; then
    echo "✅ Trained ML model found - will use ML predictions"
else
    echo "⚠️  No trained model - will use heuristic mode"
    echo "   (This is fine! System works great without training)"
    echo "   To train a model, collect data with: python data_collector.py"
fi

# Check training data
echo ""
echo "📊 Training data status:"
healthy_count=$(ls training_data/healthy/*.wav 2>/dev/null | wc -l)
water_count=$(ls training_data/needs_water/*.wav 2>/dev/null | wc -l)
critical_count=$(ls training_data/critically_unhealthy/*.wav 2>/dev/null | wc -l)

echo "   Healthy samples: $healthy_count"
echo "   Needs water samples: $water_count"
echo "   Critical samples: $critical_count"

total=$((healthy_count + water_count + critical_count))
if [ $total -ge 9 ]; then
    echo "   ✅ Ready to train! Run: python train_model.py"
elif [ $total -gt 0 ]; then
    echo "   ⚠️  Need more samples (at least 3 per category)"
else
    echo "   ℹ️  No training data yet (optional)"
fi

echo ""
echo "======================================================================"
echo "  🚀 STARTING PLANT HEALTH MONITOR"
echo "======================================================================"
echo ""
echo "Starting WebSocket server..."
echo "Then open: health_dashboard.html in your browser"
echo ""
echo "Press Ctrl+C to stop"
echo ""

# Start the server
python3 websocket_server.py