"""Scikit-learn Random Forest baseline classifier."""
from __future__ import annotations

import pickle
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.preprocessing import LabelEncoder


class BaselineClassifier:
    """
    Random Forest classifier trained on temporal statistics of gesture sequences.
    Uses aggregated (mean, std, range) features — no temporal modeling.
    """

    def __init__(self, n_estimators: int = 200, max_depth: Optional[int] = None, random_state: int = 42):
        self.clf = RandomForestClassifier(
            n_estimators=n_estimators,
            max_depth=max_depth,
            random_state=random_state,
            class_weight="balanced",
            n_jobs=-1,
        )
        self.label_encoder = LabelEncoder()
        self.class_mapping: Dict[int, str] = {}
        self.is_fitted = False

    def fit(self, X: np.ndarray, y: List[str]) -> dict:
        """Train on aggregated feature vectors."""
        y_enc = self.label_encoder.fit_transform(y)
        self.class_mapping = {int(i): str(c) for i, c in enumerate(self.label_encoder.classes_)}
        self.clf.fit(X, y_enc)
        self.is_fitted = True

        # Return basic training info
        train_preds = self.clf.predict(X)
        train_acc = float(np.mean(train_preds == y_enc))
        return {"train_accuracy": train_acc, "n_classes": len(self.class_mapping)}

    def predict_proba(self, X: np.ndarray) -> np.ndarray:
        """Return probability array (n_samples, n_classes)."""
        if not self.is_fitted:
            raise RuntimeError("Classifier not fitted")
        return self.clf.predict_proba(X)

    def predict(self, X: np.ndarray) -> List[str]:
        proba = self.predict_proba(X)
        idx = np.argmax(proba, axis=1)
        return [self.class_mapping[i] for i in idx]

    def save(self, path: str | Path) -> None:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "wb") as f:
            pickle.dump({
                "clf": self.clf,
                "label_encoder": self.label_encoder,
                "class_mapping": self.class_mapping,
            }, f)

    @classmethod
    def load(cls, path: str | Path) -> "BaselineClassifier":
        with open(path, "rb") as f:
            data = pickle.load(f)
        instance = cls()
        instance.clf = data["clf"]
        instance.label_encoder = data["label_encoder"]
        instance.class_mapping = data["class_mapping"]
        instance.is_fitted = True
        return instance
