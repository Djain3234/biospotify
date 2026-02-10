import numpy as np
import librosa
import os
import glob
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import LabelEncoder
import tensorflow as tf
from tensorflow import keras

layers = tf.keras.layers

import matplotlib.pyplot as plt
from health_predictor import PlantHealthPredictor
import json

class PlantHealthModelTrainer:
    """
    Train CNN model for plant health classification
    """
    
    def __init__(self, data_dir="training_data"):
        self.data_dir = data_dir
        self.predictor = PlantHealthPredictor()
        
        self.categories = ["healthy", "needs_water", "critically_unhealthy"]
        self.label_encoder = LabelEncoder()
        self.label_encoder.fit(self.categories)
    
    def load_audio_file(self, filepath):
        """Load audio file and extract features"""
        try:
            # Load audio
            audio, sr = librosa.load(filepath, sr=self.predictor.sample_rate)
            
            # Extract features
            features = self.predictor.extract_features(audio)
            
            return features
        except Exception as e:
            print(f"Error loading {filepath}: {e}")
            return None
    
    def augment_audio(self, audio, sr):
        """
        Apply data augmentation to audio
        """
        augmented = []
        
        # Original
        augmented.append(audio)
        
        # Time stretch
        stretched = librosa.effects.time_stretch(audio, rate=1.1)
        augmented.append(stretched)
        
        # Pitch shift
        pitched = librosa.effects.pitch_shift(audio, sr=sr, n_steps=2)
        augmented.append(pitched)
        
        # Add noise
        noise = np.random.randn(len(audio)) * 0.005
        noisy = audio + noise
        augmented.append(noisy)
        
        # Time shift
        shift = np.random.randint(sr // 4)
        shifted = np.roll(audio, shift)
        augmented.append(shifted)
        
        return augmented
    
    def load_dataset(self, augment=True):
        """
        Load all audio files and extract features
        """
        print("\n" + "="*70)
        print("  📚 LOADING TRAINING DATA")
        print("="*70 + "\n")
        
        X = []  # Features
        y = []  # Labels
        
        for category in self.categories:
            category_dir = os.path.join(self.data_dir, category)
            audio_files = glob.glob(os.path.join(category_dir, "*.wav"))
            
            print(f"📂 {category}: Found {len(audio_files)} samples")
            
            for filepath in audio_files:
                # Load audio
                try:
                    audio, sr = librosa.load(filepath, sr=self.predictor.sample_rate)
                    
                    if augment:
                        # Apply augmentation
                        augmented_audios = self.augment_audio(audio, sr)
                        
                        for aug_audio in augmented_audios:
                            features = self.predictor.extract_features(aug_audio)
                            if features is not None:
                                X.append(features)
                                y.append(category)
                    else:
                        # No augmentation
                        features = self.predictor.extract_features(audio)
                        if features is not None:
                            X.append(features)
                            y.append(category)
                
                except Exception as e:
                    print(f"  ⚠️  Error loading {filepath}: {e}")
            
            print(f"  ✅ Loaded {len([label for label in y if label == category])} samples (with augmentation)")
        
        # Convert to numpy arrays
        X = np.array(X)
        y = np.array(y)
        
        # Encode labels
        y_encoded = self.label_encoder.transform(y)
        
        print(f"\n📊 Total dataset: {len(X)} samples")
        print(f"   Feature shape: {X[0].shape}")
        print(f"   Class distribution:")
        for category in self.categories:
            count = np.sum(y == category)
            percentage = count / len(y) * 100
            print(f"     - {category}: {count} ({percentage:.1f}%)")
        
        return X, y_encoded
    
    def prepare_data_for_training(self, X, y):
        """
        Prepare data for CNN training
        """
        # Find max time dimension
        max_time = max(x.shape[1] for x in X)
        
        # Pad all features to same time dimension
        X_padded = []
        for features in X:
            if features.shape[1] < max_time:
                # Pad with zeros
                pad_width = max_time - features.shape[1]
                padded = np.pad(features, ((0, 0), (0, pad_width)), mode='constant')
            else:
                padded = features[:, :max_time]
            
            X_padded.append(padded)
        
        X_padded = np.array(X_padded)
        
        # Add channel dimension
        X_padded = X_padded[..., np.newaxis]
        
        return X_padded, y
    
    def train_model(self, epochs=50, batch_size=16, validation_split=0.2):
        """
        Train the plant health classification model
        """
        print("\n" + "="*70)
        print("  🧠 TRAINING PLANT HEALTH MODEL")
        print("="*70 + "\n")
        
        # Load dataset
        X, y = self.load_dataset(augment=True)
        
        if len(X) < 10:
            print("❌ Not enough training samples!")
            print("   Collect at least 10 samples (3-5 per category)")
            print("   Run: python data_collector.py")
            return None
        
        # Prepare data
        X, y = self.prepare_data_for_training(X, y)
        
        # Split into train and validation sets
        X_train, X_val, y_train, y_val = train_test_split(
            X, y, test_size=validation_split, random_state=42, stratify=y
        )
        
        print(f"📊 Data split:")
        print(f"   Training samples: {len(X_train)}")
        print(f"   Validation samples: {len(X_val)}")
        print(f"   Input shape: {X_train[0].shape}")
        
        # Build model with correct input shape
        print(f"\n🏗️  Building model...")
        input_shape = X_train[0].shape
        self.predictor.model = self.predictor.build_model()
        
        # We need to rebuild with correct shape
        model = keras.Sequential([
            layers.Input(shape=input_shape),
            layers.Conv2D(32, (3, 3), activation='relu', padding='same'),
            layers.BatchNormalization(),
            layers.MaxPooling2D((2, 2)),
            layers.Dropout(0.2),
            
            layers.Conv2D(64, (3, 3), activation='relu', padding='same'),
            layers.BatchNormalization(),
            layers.MaxPooling2D((2, 2)),
            layers.Dropout(0.25),
            
            layers.Conv2D(128, (3, 3), activation='relu', padding='same'),
            layers.BatchNormalization(),
            layers.GlobalAveragePooling2D(),
            
            layers.Dense(256, activation='relu'),
            layers.BatchNormalization(),
            layers.Dropout(0.5),
            layers.Dense(128, activation='relu'),
            layers.Dropout(0.4),
            
            layers.Dense(3, activation='softmax')
        ])
        
        model.compile(
            optimizer=keras.optimizers.Adam(learning_rate=0.001),
            loss='sparse_categorical_crossentropy',
            metrics=['accuracy']
        )
        
        self.predictor.model = model
        
        print(model.summary())
        
        # Callbacks
        callbacks = [
            keras.callbacks.EarlyStopping(
                monitor='val_loss',
                patience=10,
                restore_best_weights=True
            ),
            keras.callbacks.ReduceLROnPlateau(
                monitor='val_loss',
                factor=0.5,
                patience=5,
                min_lr=1e-6
            ),
            keras.callbacks.ModelCheckpoint(
                'models/plant_health_best.h5',
                monitor='val_accuracy',
                save_best_only=True
            )
        ]
        
        # Train
        print(f"\n🚀 Starting training for {epochs} epochs...")
        history = model.fit(
            X_train, y_train,
            validation_data=(X_val, y_val),
            epochs=epochs,
            batch_size=batch_size,
            callbacks=callbacks,
            verbose=1
        )
        
        # Evaluate
        print("\n📈 Evaluating model...")
        train_loss, train_acc = model.evaluate(X_train, y_train, verbose=0)
        val_loss, val_acc = model.evaluate(X_val, y_val, verbose=0)
        
        print(f"\n✅ Training complete!")
        print(f"   Training accuracy: {train_acc*100:.2f}%")
        print(f"   Validation accuracy: {val_acc*100:.2f}%")
        
        # Save model
        self.predictor.save_model()
        
        # Plot training history
        self.plot_training_history(history)
        
        return history
    
    def plot_training_history(self, history):
        """Plot training metrics"""
        fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 5))
        
        # Accuracy
        ax1.plot(history.history['accuracy'], label='Train')
        ax1.plot(history.history['val_accuracy'], label='Validation')
        ax1.set_title('Model Accuracy')
        ax1.set_xlabel('Epoch')
        ax1.set_ylabel('Accuracy')
        ax1.legend()
        ax1.grid(True)
        
        # Loss
        ax2.plot(history.history['loss'], label='Train')
        ax2.plot(history.history['val_loss'], label='Validation')
        ax2.set_title('Model Loss')
        ax2.set_xlabel('Epoch')
        ax2.set_ylabel('Loss')
        ax2.legend()
        ax2.grid(True)
        
        plt.tight_layout()
        plt.savefig('models/training_history.png', dpi=150)
        print(f"\n📊 Training plot saved to: models/training_history.png")
        plt.close()

def main():
    print("\n" + "="*70)
    print("  🌱 PLANT HEALTH MODEL TRAINER")
    print("="*70)
    
    # Check if training data exists
    if not os.path.exists("training_data"):
        print("\n❌ No training data found!")
        print("   Run: python data_collector.py")
        print("   to collect labeled samples first")
        return
    
    # Count samples
    categories = ["healthy", "needs_water", "critically_unhealthy"]
    total_samples = 0
    for cat in categories:
        cat_dir = f"training_data/{cat}"
        if os.path.exists(cat_dir):
            count = len(glob.glob(f"{cat_dir}/*.wav"))
            total_samples += count
            print(f"   {cat}: {count} samples")
    
    if total_samples < 9:  # At least 3 per category
        print("\n⚠️  Not enough samples for training!")
        print("   Collect at least 3-5 samples per category")
        print("   Run: python data_collector.py")
        return
    
    print(f"\n   Total samples: {total_samples}")
    
    # Get training parameters
    print("\nTraining parameters:")
    epochs = input("  Epochs (default 50): ").strip() or "50"
    batch_size = input("  Batch size (default 16): ").strip() or "16"
    
    try:
        epochs = int(epochs)
        batch_size = int(batch_size)
    except:
        epochs = 50
        batch_size = 16
    
    # Train
    trainer = PlantHealthModelTrainer()
    history = trainer.train_model(epochs=epochs, batch_size=batch_size)
    
    if history:
        print("\n✅ Model training complete!")
        print("   Model saved to: models/plant_health_cnn.h5")
        print("   Now run: python websocket_server.py")
        print("   to use the trained model for real-time predictions!")

if __name__ == "__main__":
    main()
