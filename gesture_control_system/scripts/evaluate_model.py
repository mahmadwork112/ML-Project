import os
import sys
import subprocess
import time

# Automatically install matplotlib and seaborn if not present
try:
    import matplotlib.pyplot as plt
    import seaborn as sns
except ImportError:
    print("[Evaluator] Required plotting libraries missing. Installing matplotlib and seaborn...")
    try:
        subprocess.run([sys.executable, "-m", "pip", "install", "matplotlib", "seaborn"], check=True)
        import matplotlib.pyplot as plt
        import seaborn as sns
        print("[Evaluator] Installation successful!")
    except Exception as e:
        print(f"[Evaluator] Failed to install plotting libraries: {e}")
        sys.exit(1)

import pandas as pd
import numpy as np
import joblib
from sklearn.svm import SVC
from sklearn.model_selection import train_test_split
from sklearn.metrics import accuracy_score, confusion_matrix, roc_curve, auc
from sklearn.preprocessing import label_binarize

def main():
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    root_dir = os.path.dirname(base_dir)
    data_dir = os.path.join(base_dir, "data")
    csv_file = os.path.join(data_dir, "gesture_dataset.csv")
    model_dir = os.path.join(base_dir, "models")
    
    if not os.path.exists(csv_file):
        print(f"[Evaluator] Error: Dataset not found at {csv_file}")
        print("Please collect gesture data first using 'python scripts/collect_data.py'")
        return

    print(f"[Evaluator] Loading dataset from {csv_file}...")
    df = pd.read_csv(csv_file)
    
    X = df.drop('label', axis=1).values
    y = df['label'].values
    
    classes = sorted(list(np.unique(y)))
    n_classes = len(classes)
    print(f"[Evaluator] Found classes: {classes}")
    print(f"[Evaluator] Total samples: {len(X)}")
    
    # 80/20 Stratified Split
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42, stratify=y)
    
    # Check if a model is already trained, or train a fresh one to compute probabilities
    model_path = os.path.join(model_dir, "gesture_svm.pkl")
    clf = None
    
    if os.path.exists(model_path):
        try:
            print(f"[Evaluator] Loading pre-trained model from {model_path}...")
            clf = joblib.load(model_path)
            # Ensure probability is enabled
            if not getattr(clf, "probability", False):
                print("[Evaluator] Pre-trained model does not have probability enabled. Training fresh model...")
                clf = None
        except Exception as e:
            print(f"[Evaluator] Failed to load pre-trained model ({e}). Training fresh model...")
            clf = None
            
    if clf is None:
        print("[Evaluator] Training Support Vector Machine (SVM) with RBF kernel and probability estimations...")
        clf = SVC(kernel='rbf', probability=True, C=10.0, gamma='scale', random_state=42)
        start_time = time.time()
        clf.fit(X_train, y_train)
        print(f"[Evaluator] Training completed in {time.time() - start_time:.2f} seconds.")
        
        # Save this high-quality model
        os.makedirs(model_dir, exist_ok=True)
        joblib.dump(clf, model_path)
        print(f"[Evaluator] Model saved to {model_path}")
        
    print("[Evaluator] Running predictions on test set...")
    y_pred = clf.predict(X_test)
    y_prob = clf.predict_proba(X_test)
    
    acc = accuracy_score(y_test, y_pred)
    print(f"[Evaluator] Test Accuracy: {acc * 100:.2f}%")
    
    # -------------------------------------------------------------
    # 1. GENERATE CONFUSION MATRIX
    # -------------------------------------------------------------
    print("[Evaluator] Generating Confusion Matrix...")
    cm = confusion_matrix(y_test, y_pred, labels=classes)
    
    # Setup premium dark styling
    plt.figure(figsize=(10, 8))
    plt.rcParams['figure.facecolor'] = '#141419'
    plt.rcParams['axes.facecolor'] = '#1e1e24'
    plt.rcParams['text.color'] = '#ffffff'
    plt.rcParams['xtick.color'] = '#ffffff'
    plt.rcParams['ytick.color'] = '#ffffff'
    
    # Draw heatmap
    sns.heatmap(
        cm, 
        annot=True, 
        fmt='d', 
        cmap='Blues', 
        xticklabels=classes, 
        yticklabels=classes,
        cbar=True,
        annot_kws={"size": 12, "weight": "bold", "color": "#ffffff"},
        linewidths=1.5,
        linecolor='#141419'
    )
    
    plt.title("ISIF Classifier: Confusion Matrix", fontsize=16, pad=20, weight="bold", color="#00d2ff")
    plt.xlabel("Predicted Gestures", fontsize=12, labelpad=15, color="#ffffff")
    plt.ylabel("Actual Gestures", fontsize=12, labelpad=15, color="#ffffff")
    plt.xticks(rotation=45, ha="right")
    plt.yticks(rotation=0)
    plt.tight_layout()
    
    cm_path = os.path.join(root_dir, "confusion_matrix.png")
    plt.savefig(cm_path, dpi=300, facecolor='#141419')
    plt.close()
    print(f"[Evaluator] Confusion Matrix saved to: {cm_path}")
    
    # -------------------------------------------------------------
    # 2. GENERATE MULTICLASS ROC CURVES (One-vs-Rest)
    # -------------------------------------------------------------
    print("[Evaluator] Generating ROC Curves...")
    # Binarize labels for One-vs-Rest ROC calculation
    y_test_bin = label_binarize(y_test, classes=classes)
    
    plt.figure(figsize=(11, 8.5))
    plt.rcParams['figure.facecolor'] = '#141419'
    plt.rcParams['axes.facecolor'] = '#1e1e24'
    
    # Plot diagonal random line
    plt.plot([0, 1], [0, 1], 'k--', lw=1.5, color=(1.0, 1.0, 1.0, 0.25), label="Random Chance (AUC = 0.50)")
    
    colors = ['#00d2ff', '#ff9500', '#af52de', '#34c759', '#ff3b30', '#ffd700']
    
    # For each class, compute ROC curve and AUC
    for i in range(n_classes):
        fpr, tpr, _ = roc_curve(y_test_bin[:, i], y_prob[:, i])
        roc_auc = auc(fpr, tpr)
        
        # Determine color (cycle if more than 6 classes)
        color = colors[i % len(colors)]
        
        plt.plot(
            fpr, 
            tpr, 
            color=color, 
            lw=2.5, 
            label=f"{classes[i]} (AUC = {roc_auc:.4f})"
        )
        
    # Calculate micro-average ROC curve
    fpr_micro, tpr_micro, _ = roc_curve(y_test_bin.ravel(), y_prob.ravel())
    roc_auc_micro = auc(fpr_micro, tpr_micro)
    
    plt.plot(
        fpr_micro, 
        tpr_micro, 
        label=f"Micro-average (AUC = {roc_auc_micro:.4f})",
        color='#ffffff', 
        linestyle=':', 
        linewidth=3
    )
    
    plt.xlim([-0.02, 1.02])
    plt.ylim([-0.02, 1.02])
    plt.xlabel('False Positive Rate (FPR)', fontsize=12, labelpad=12, color="#ffffff")
    plt.ylabel('True Positive Rate (TPR)', fontsize=12, labelpad=12, color="#ffffff")
    plt.title('ISIF Classifier: Multiclass ROC Curves (One-vs-Rest)', fontsize=16, pad=20, weight="bold", color="#00d2ff")
    
    # Style grid and legend
    plt.grid(True, color=(1.0, 1.0, 1.0, 0.08), linestyle='-', linewidth=0.5)
    
    legend = plt.legend(loc="lower right", frameon=True, fontsize=10)
    frame = legend.get_frame()
    frame.set_facecolor('#141419')
    frame.set_edgecolor((1.0, 1.0, 1.0, 0.15))
    
    plt.tight_layout()
    roc_path = os.path.join(root_dir, "roc_curve.png")
    plt.savefig(roc_path, dpi=300, facecolor='#141419')
    plt.close()
    print(f"[Evaluator] ROC Curve saved to: {roc_path}")
    print("[Evaluator] Evaluation visualization pipeline executed successfully!")

if __name__ == '__main__':
    main()
