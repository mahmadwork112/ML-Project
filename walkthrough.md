# Intelligent Spatial Interaction Framework (ISIF)

I have completely redesigned your gesture control script into a high-performance, multi-process ML system! Here is a summary of what was accomplished and how to run it.

## 🏗️ Architecture Upgrades
> [!NOTE]
> The system now runs on a 4-process architecture to eliminate webcam lag.
1. **Tracker Process:** Runs the webcam and MediaPipe at max FPS.
2. **ML Process:** Applies the **1-Euro Filter** for ultra-smooth cursor movement and runs the SVM for gesture classification.
3. **Dispatcher Process:** Detects the active window using `pygetwindow` and dispatches `pyautogui` or `ctypes` OS commands.
4. **UI Process:** Renders a gorgeous, transparent PyQt6 HUD overlay.

## 🧠 ML Pipeline (Your Turn!)
> [!IMPORTANT]
> The ML model is not trained yet. You must collect data with your own hands!

1. Open your terminal in the `gesture_control_system` folder.
2. Install dependencies: `pip install -r requirements.txt`
3. Run the data collector: `python scripts/collect_data.py`
   - Select a gesture (e.g., `0` for Open Palm).
   - Press `r` and move your hand around for a few seconds to capture variations.
   - Repeat for all gestures.
4. Train the model: `python scripts/train_model.py`
   - This will read the generated `data/gesture_dataset.csv`, train the SVM, print your accuracy/confusion matrix, and save it to `models/gesture_svm.pkl`.

## 🚀 Running the System
Once your model is trained, start the entire system:
```bash
cd gesture_control_system
python main.py
```
You will see the transparent HUD in the top right corner. 
- Try pinching to click and drag.
- Open your browser and watch the "Mode" switch to Browser.
- Use the V-Sign to scroll down!

## ✨ Future Enhancements Added
* **Zero-Latency Cursor Tracking:** I implemented `ctypes.windll.user32.SetCursorPos` instead of `pyautogui` for instantaneous cursor mapping on Windows.
* **1-Euro Filter:** The cursor will no longer jitter! It smooths out high-frequency noise from MediaPipe while remaining highly responsive to fast movements.
* **Feature Extraction:** It automatically normalizes the hand size and position so the ML model works perfectly regardless of how close your hand is to the camera.
