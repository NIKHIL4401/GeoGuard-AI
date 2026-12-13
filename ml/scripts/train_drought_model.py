
import pandas as pd
import joblib

from pathlib import Path
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import classification_report, confusion_matrix
from sklearn.preprocessing import LabelEncoder

BASE_DIR = Path(__file__).resolve().parents[1]

INPUT_FILE = BASE_DIR / "data" / "processed" / "drought_labelled_dataset.csv"
MODEL_DIR = BASE_DIR / "saved_models"

MODEL_DIR.mkdir(parents=True, exist_ok=True)

df = pd.read_csv(INPUT_FILE)

# Only real satellite observations for this experiment
df = df[df["data_source"] == "satellite"].copy()

df = df.sort_values(["year", "month"])

features = ["ndvi", "month"]
target = "drought_category"

# Train on 2021-2023, test on 2024-2025
train = df[df["year"] <= 2023]
test = df[df["year"] >= 2024]

if train.empty or test.empty:
    raise ValueError("Insufficient data for chronological split.")

encoder = LabelEncoder()

y_train = encoder.fit_transform(train[target])
y_test = encoder.transform(test[target])

X_train = train[features]
X_test = test[features]

model = RandomForestClassifier(
    n_estimators=100,
    max_depth=8,
    random_state=42,
    class_weight="balanced"
)

model.fit(X_train, y_train)

predictions = model.predict(X_test)

print("EXPERIMENTAL DROUGHT MODEL")
print("Training records:", len(train))
print("Testing records:", len(test))

print("\nClassification report:")
print(
    classification_report(
        y_test,
        predictions,
        labels=range(len(encoder.classes_)),
        target_names=encoder.classes_,
        zero_division=0
    )
)

print("\nConfusion matrix:")
print(confusion_matrix(y_test, predictions))

joblib.dump(
    {
        "model": model,
        "encoder": encoder,
        "features": features,
        "label_type": "Experimental rule-derived labels",
        "data_source": "Satellite observations only"
    },
    MODEL_DIR / "drought_model.pkl"
)

print("\nModel saved:", MODEL_DIR / "drought_model.pkl")
