import numpy as np
import librosa
import tensorflow as tf
from tensorflow import keras
import os
import json

from typing import Dict, List, Tuple
from collections import deque
from datetime import datetime

layers = tf.keras.layers


class PlantHealthPredictor:
    """
    Real-time plant health prediction using audio signal analysis
    Analyzes stability, crackling, and frequency patterns from ECG sensor
    """
    
    def __init__(self, model_path: str = "models/plant_health_cnn.h5"):
        self.model_path = model_path
        self.model = None
        
        # Audio processing parameters
        self.sample_rate = 22050
        self.buffer_duration = 2.0  # 2 seconds of signal
        self.buffer_size = int(self.sample_rate * self.buffer_duration)
        
        # Feature extraction parameters
        self.n_mels = 64
        self.n_fft = 1024
        self.hop_length = 256
        
        # Signal buffer for real-time analysis
        self.signal_buffer = deque(maxlen=self.buffer_size)
        
        # Health classifications
        self.health_classes = {
            0: "healthy",
            1: "needs_water", 
            2: "critically_unhealthy"
        }
        
        self.health_recommendations = {
            "healthy": {
                "status": "Plant is healthy",
                "action": "Continue normal care routine",
                "icon": "✅",
                "color": "#10b981"
            },
            "needs_water": {
                "status": "Plant needs attention",
                "action": "Water the plant soon",
                "icon": "💧",
                "color": "#f59e0b"
            },
            "critically_unhealthy": {
                "status": "Critical condition",
                "action": "Water immediately or consider replacing",
                "icon": "🚨",
                "color": "#ef4444"
            }
        }
        
        # Load or create model
        self.load_or_create_model()
        
        # Analytics tracking
        self.prediction_history = deque(maxlen=100)
        
    def load_or_create_model(self):
        """Load existing model or create new architecture"""
        if os.path.exists(self.model_path):
            try:
                self.model = keras.models.load_model(self.model_path)
                print(f"✅ Loaded model from {self.model_path}")
            except Exception as e:
                print(f"⚠️  Error loading model: {e}")
                print("Creating new model...")
                self.model = self.build_model()
        else:
            print("📝 No existing model found. Creating new architecture...")
            self.model = self.build_model()
            os.makedirs(os.path.dirname(self.model_path) if os.path.dirname(self.model_path) else "models", exist_ok=True)
    
    def build_model(self) -> keras.Model:
        """
        Build CNN architecture for audio-based health classification
        """
        model = keras.Sequential([
            # Input: Mel-spectrogram features
            layers.Input(shape=(self.n_mels, None, 1)),
            
            # Conv Block 1: Low-level audio patterns
            layers.Conv2D(32, (3, 3), activation='relu', padding='same'),
            layers.BatchNormalization(),
            layers.MaxPooling2D((2, 2)),
            layers.Dropout(0.2),
            
            # Conv Block 2: Mid-level patterns (crackling detection)
            layers.Conv2D(64, (3, 3), activation='relu', padding='same'),
            layers.BatchNormalization(),
            layers.MaxPooling2D((2, 2)),
            layers.Dropout(0.25),
            
            # Conv Block 3: High-level patterns
            layers.Conv2D(128, (3, 3), activation='relu', padding='same'),
            layers.BatchNormalization(),
            layers.MaxPooling2D((2, 2)),
            layers.Dropout(0.3),
            
            # Global pooling to handle variable time dimensions
            layers.GlobalAveragePooling2D(),
            
            # Dense layers for classification
            layers.Dense(256, activation='relu'),
            layers.BatchNormalization(),
            layers.Dropout(0.5),
            layers.Dense(128, activation='relu'),
            layers.Dropout(0.4),
            
            # Output: 3 health classes
            layers.Dense(3, activation='softmax')
        ])
        
        model.compile(
            optimizer=keras.optimizers.Adam(learning_rate=0.001),
            loss='sparse_categorical_crossentropy',
            metrics=['accuracy']
        )
        
        return model
    
    def extract_features(self, signal_data: np.ndarray) -> np.ndarray:
        """
        Extract comprehensive audio features for health prediction
        """
        # Ensure signal is float32
        signal_data = signal_data.astype(np.float32)
        
        # Normalize signal
        if np.std(signal_data) > 0:
            signal_data = (signal_data - np.mean(signal_data)) / np.std(signal_data)
        
        # 1. Mel-spectrogram (primary feature)
        mel_spec = librosa.feature.melspectrogram(
            y=signal_data,
            sr=self.sample_rate,
            n_mels=self.n_mels,
            n_fft=self.n_fft,
            hop_length=self.hop_length,
            fmin=20,
            fmax=8000
        )
        
        # Convert to dB scale
        mel_spec_db = librosa.power_to_db(mel_spec, ref=np.max)
        
        return mel_spec_db
    
    def extract_statistical_features(self, signal_data: np.ndarray) -> Dict:
        """
        Extract statistical features for crackling/stability detection
        """
        features = {}
        
        # Time domain features
        features['mean'] = float(np.mean(signal_data))
        features['std'] = float(np.std(signal_data))
        features['variance'] = float(np.var(signal_data))
        features['rms'] = float(np.sqrt(np.mean(signal_data**2)))
        
        # Crackling indicators
        diff = np.diff(signal_data)
        features['sudden_changes'] = float(np.sum(np.abs(diff) > 2 * np.std(diff)))
        features['zero_crossings'] = float(np.sum(np.diff(np.sign(signal_data)) != 0))
        
        # Frequency domain
        fft = np.fft.rfft(signal_data)
        fft_magnitude = np.abs(fft)
        features['spectral_centroid'] = float(np.sum(np.arange(len(fft_magnitude)) * fft_magnitude) / np.sum(fft_magnitude))
        
        # Stability metric (lower is more stable)
        rolling_std = np.array([np.std(signal_data[i:i+100]) for i in range(0, len(signal_data)-100, 100)])
        features['stability_score'] = float(np.std(rolling_std))
        
        return features
    
    def add_signal_point(self, signal_value: float):
        """Add new signal point to buffer"""
        self.signal_buffer.append(signal_value)
    
    def predict_health(self, use_heuristics: bool = True) -> Dict:
        """
        Predict plant health from current signal buffer
        
        Args:
            use_heuristics: If True and model not trained, use rule-based approach
        
        Returns:
            Dictionary with prediction, confidence, and recommendations
        """
        if len(self.signal_buffer) < 1000:  # Need at least 1 second
            return {
                "status": "initializing",
                "confidence": 0.0,
                "recommendation": "Collecting data...",
                "features": {}
            }
        
        # Convert buffer to numpy array
        signal_array = np.array(list(self.signal_buffer))
        
        # Extract statistical features (always useful)
        stat_features = self.extract_statistical_features(signal_array)
        
        # Try ML prediction first
        prediction_result = None
        if self.model is not None:
            try:
                # Extract mel-spectrogram features
                mel_features = self.extract_features(signal_array)
                
                # Reshape for model input
                mel_features = mel_features[..., np.newaxis]
                mel_features = np.expand_dims(mel_features, axis=0)
                
                # Get prediction
                predictions = self.model.predict(mel_features, verbose=0)
                predicted_class = int(np.argmax(predictions[0]))
                confidence = float(predictions[0][predicted_class])
                
                health_status = self.health_classes[predicted_class]
                
                prediction_result = {
                    "status": health_status,
                    "confidence": confidence,
                    "probabilities": {
                        "healthy": float(predictions[0][0]),
                        "needs_water": float(predictions[0][1]),
                        "critically_unhealthy": float(predictions[0][2])
                    },
                    "method": "ml_model"
                }
                
            except Exception as e:
                print(f"ML prediction error: {e}")
                prediction_result = None
        
        # Fall back to heuristic approach if ML fails or not available
        if prediction_result is None and use_heuristics:
            prediction_result = self.heuristic_prediction(stat_features)
        
        # Add recommendations and features
        if prediction_result:
            status = prediction_result["status"]
            if status in self.health_recommendations:
                prediction_result.update(self.health_recommendations[status])
            prediction_result["features"] = stat_features
            prediction_result["timestamp"] = datetime.now().isoformat()
            
            # Track prediction history
            self.prediction_history.append(prediction_result)
        
        return prediction_result or {
            "status": "error",
            "confidence": 0.0,
            "recommendation": "Unable to analyze signal"
        }
    
    def heuristic_prediction(self, stat_features: Dict) -> Dict:
        """
        Rule-based health prediction when ML model is not available/trained
        Based on signal stability and crackling patterns
        """
        stability = stat_features.get('stability_score', 0)
        sudden_changes = stat_features.get('sudden_changes', 0)
        std = stat_features.get('std', 0)
        
        # Normalize metrics (these thresholds tuned for ECG sensor 0-1023 range)
        stability_normalized = min(stability / 100, 1.0)
        sudden_changes_normalized = min(sudden_changes / 1000, 1.0)
        std_normalized = min(std / 200, 1.0)
        
        # Calculate health score (0-1, higher is healthier)
        health_score = 1.0 - (
            0.4 * stability_normalized + 
            0.4 * sudden_changes_normalized + 
            0.2 * std_normalized
        )
        
        # Classify based on health score
        if health_score > 0.65:
            status = "healthy"
            confidence = health_score
        elif health_score > 0.35:
            status = "needs_water"
            confidence = 0.5 + (0.65 - health_score) / 0.3 * 0.3
        else:
            status = "critically_unhealthy"
            confidence = 0.5 + (0.35 - health_score) / 0.35 * 0.4
        
        return {
            "status": status,
            "confidence": float(min(confidence, 0.95)),
            "health_score": float(health_score),
            "method": "heuristic_rules",
            "probabilities": {
                "healthy": float(max(0, min(1, health_score))),
                "needs_water": float(max(0, min(1, 1 - abs(health_score - 0.5) * 2))),
                "critically_unhealthy": float(max(0, min(1, 1 - health_score)))
            }
        }
    
    def get_analytics(self) -> Dict:
        """Get analytics from prediction history"""
        if not self.prediction_history:
            return {}
        
        recent_predictions = list(self.prediction_history)[-20:]
        
        # Count predictions by status
        status_counts = {}
        for pred in recent_predictions:
            status = pred.get("status", "unknown")
            status_counts[status] = status_counts.get(status, 0) + 1
        
        # Calculate average confidence
        confidences = [p.get("confidence", 0) for p in recent_predictions]
        avg_confidence = np.mean(confidences) if confidences else 0
        
        # Trend detection (improving, stable, declining)
        if len(recent_predictions) >= 5:
            recent_scores = []
            for pred in recent_predictions[-5:]:
                if pred.get("status") == "healthy":
                    recent_scores.append(1.0)
                elif pred.get("status") == "needs_water":
                    recent_scores.append(0.5)
                else:
                    recent_scores.append(0.0)
            
            if len(recent_scores) > 1:
                trend_slope = np.polyfit(range(len(recent_scores)), recent_scores, 1)[0]
                if trend_slope > 0.05:
                    trend = "improving"
                elif trend_slope < -0.05:
                    trend = "declining"
                else:
                    trend = "stable"
            else:
                trend = "stable"
        else:
            trend = "insufficient_data"
        
        return {
            "total_predictions": len(recent_predictions),
            "status_distribution": status_counts,
            "average_confidence": float(avg_confidence),
            "trend": trend,
            "current_status": recent_predictions[-1].get("status") if recent_predictions else "unknown"
        }
    
    def save_model(self, path: str = None):
        """Save trained model"""
        save_path = path or self.model_path
        if self.model:
            os.makedirs(os.path.dirname(save_path) if os.path.dirname(save_path) else "models", exist_ok=True)
            self.model.save(save_path)
            print(f"✅ Model saved to {save_path}")