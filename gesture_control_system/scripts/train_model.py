import pandas as pd
import numpy as np
import os
import joblib
from sklearn.svm import SVC
from sklearn.model_selection import train_test_split
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix

def main():
    data_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data")
    csv_file = os.path.join(data_dir, "gesture_dataset.csv")
    model_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "models")
    os.makedirs(model_dir, exist_ok=True)
    
    if not os.path.exists(csv_file):
        print(f"Dataset not found at {csv_file}")
        print("Please run scripts/collect_data.py first to generate training data.")
        return
        
    print(f"Loading dataset from {csv_file}...")
    df = pd.read_csv(csv_file)
    
    X = df.drop('label', axis=1).values
    y = df['label'].values
    
    print(f"Total samples: {len(X)}")
    print(f"Features per sample: {X.shape[1]}")
    
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42, stratify=y)
    
    print("Training Support Vector Machine (SVM) Classifier...")
    # RBF kernel handles non-linear spatial data well. probability=True enables confidence scores.
    clf = SVC(kernel='rbf', probability=True, C=10.0, gamma='scale')
    clf.fit(X_train, y_train)
    
    print("Evaluating Model...")
    y_pred = clf.predict(X_test)
    acc = accuracy_score(y_test, y_pred)
    print(f"\nTest Accuracy: {acc * 100:.2f}%")
    print("\nClassification Report:")
    print(classification_report(y_test, y_pred))
    
    print("\nConfusion Matrix:")
    print(confusion_matrix(y_test, y_pred))
    
    model_path = os.path.join(model_dir, "gesture_svm.pkl")
    joblib.dump(clf, model_path)
    print(f"\nModel saved successfully to {model_path}")

if __name__ == '__main__':
    main()
