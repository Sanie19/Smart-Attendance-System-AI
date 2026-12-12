import numpy as np
from sklearn.ensemble import IsolationForest
from sklearn.svm import OneClassSVM
from sklearn.neighbors import LocalOutlierFactor
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

# Choose the algorithm here: "Isolation Forest", "One-Class SVM" or "Local Outlier Factor"
MODEL_NAME = "Local Outlier Factor"


def make_training_data(n=300, seed=42):
    """Simulated normal attendance: [distance from classroom (m), minutes after class starts].
    Looks like the original 20 examples (about 3-30 m and 1-12 minutes), but with 300 rows."""
    rng = np.random.default_rng(seed)
    distance = np.clip(rng.normal(16, 7, n), 3, 30)
    minutes = np.clip(rng.normal(6, 3, n), 1, 12)
    return np.c_[distance, minutes]


def build_model(name):
    if name == "Isolation Forest":
        return IsolationForest(contamination=0.1, random_state=42)
    if name == "One-Class SVM":
        return make_pipeline(StandardScaler(), OneClassSVM(nu=0.1, gamma="scale"))
    if name == "Local Outlier Factor":
        return make_pipeline(
            StandardScaler(),
            LocalOutlierFactor(n_neighbors=20, novelty=True, contamination=0.1),
        )
    raise ValueError("Unknown model: " + name)


training_data = make_training_data()
MEDIAN_DISTANCE, MEDIAN_MINUTES = np.median(training_data, axis=0)

model = build_model(MODEL_NAME)
model.fit(training_data)


def check_attendance(distance, minutes):
    prediction = model.predict([[distance, minutes]])[0]

    # Only flag attempts that are WORSE than normal (farther or later).
    # A student who is very close and early is unusual, but not suspicious.
    worse_than_normal = distance > MEDIAN_DISTANCE or minutes > MEDIAN_MINUTES

    if prediction == -1 and worse_than_normal:
        return "Suspicious attendance detected!"
    return "Normal attendance"


# Quick test (only runs when this file is run directly)
if __name__ == "__main__":
    print("Model:", MODEL_NAME)
    for d, m in [(10, 5), (95, 5), (200, 5), (0, 0), (10, 25)]:
        print(f"{d} m, {m} min:", check_attendance(d, m))
