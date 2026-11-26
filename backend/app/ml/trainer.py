"""Model trainer — executes training and writes checkpoints."""
from __future__ import annotations

import json
import time
import uuid
from datetime import datetime
from pathlib import Path
from typing import Callable, Dict, List, Optional

import numpy as np
import torch
import torch.nn as nn
from torch.utils.data import DataLoader
from sklearn.metrics import f1_score, confusion_matrix, classification_report

from app.ml.temporal_model import GestureGRU, save_model
from app.ml.baseline import BaselineClassifier
from app.ml.dataset import GestureDataset, build_training_dataset, load_recording_data
from app.computer_vision.feature_extractor import compute_temporal_statistics, TEMPORAL_FEATURE_DIM


class TrainingProgress:
    """Mutable training progress container passed to progress callback."""
    def __init__(self):
        self.current_epoch = 0
        self.total_epochs = 0
        self.training_loss = 0.0
        self.val_loss = 0.0
        self.val_accuracy = 0.0
        self.f1_score = 0.0
        self.progress_pct = 0
        self.early_stopped = False
        self.cancelled = False


def train_gru_model(
    recordings_by_gesture: Dict[str, List[str]],
    output_path: Path,
    num_epochs: int = 50,
    batch_size: int = 32,
    learning_rate: float = 0.001,
    hidden_dim: int = 128,
    dropout: float = 0.2,
    patience: int = 10,
    target_frames: int = 30,
    device_str: str = "cpu",
    progress_callback: Optional[Callable[[TrainingProgress], None]] = None,
    cancel_check: Optional[Callable[[], bool]] = None,
    seed: int = 42,
) -> dict:
    """
    Train a GRU gesture classifier.
    Returns evaluation metrics dict.
    """
    torch.manual_seed(seed)
    np.random.seed(seed)

    device = torch.device(device_str if torch.cuda.is_available() or device_str == "cpu" else "cpu")

    # Build datasets
    train_ds, val_ds, idx_to_class, class_to_idx, warnings = build_training_dataset(
        recordings_by_gesture, target_frames=target_frames, seed=seed
    )

    num_classes = len(idx_to_class)
    input_dim = TEMPORAL_FEATURE_DIM

    # Class weighting
    train_labels = [s[2] for s in train_ds.samples]
    class_counts = np.bincount(train_labels, minlength=num_classes).astype(float)
    class_weights = 1.0 / np.maximum(class_counts, 1.0)
    class_weights = class_weights / class_weights.sum() * num_classes
    weight_tensor = torch.tensor(class_weights, dtype=torch.float32).to(device)

    # DataLoaders
    train_loader = DataLoader(train_ds, batch_size=min(batch_size, len(train_ds)), shuffle=True, drop_last=False)
    val_loader = DataLoader(val_ds, batch_size=min(batch_size, len(val_ds)), shuffle=False)

    # Model
    model = GestureGRU(
        input_dim=input_dim,
        num_classes=num_classes,
        hidden_dim=hidden_dim,
        dropout=dropout,
    ).to(device)

    optimizer = torch.optim.AdamW(model.parameters(), lr=learning_rate, weight_decay=1e-4)
    scheduler = torch.optim.lr_scheduler.ReduceLROnPlateau(optimizer, mode="min", patience=5, factor=0.5)
    criterion = nn.CrossEntropyLoss(weight=weight_tensor)

    progress = TrainingProgress()
    progress.total_epochs = num_epochs

    best_val_loss = float("inf")
    best_model_state = None
    patience_counter = 0
    history = []

    for epoch in range(num_epochs):
        if cancel_check and cancel_check():
            progress.cancelled = True
            break

        # Training
        model.train()
        train_losses = []
        for features, masks, labels in train_loader:
            features = features.to(device)
            masks = masks.to(device)
            labels = labels.to(device)
            optimizer.zero_grad()
            logits = model(features, masks)
            loss = criterion(logits, labels)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), max_norm=1.0)
            optimizer.step()
            train_losses.append(loss.item())

        avg_train_loss = np.mean(train_losses) if train_losses else 0.0

        # Validation
        model.eval()
        val_losses = []
        all_preds = []
        all_labels = []
        with torch.no_grad():
            for features, masks, labels in val_loader:
                features = features.to(device)
                masks = masks.to(device)
                labels = labels.to(device)
                logits = model(features, masks)
                loss = criterion(logits, labels)
                val_losses.append(loss.item())
                preds = torch.argmax(logits, dim=1)
                all_preds.extend(preds.cpu().numpy().tolist())
                all_labels.extend(labels.cpu().numpy().tolist())

        avg_val_loss = np.mean(val_losses) if val_losses else 0.0
        val_acc = np.mean([p == l for p, l in zip(all_preds, all_labels)]) if all_preds else 0.0
        f1 = f1_score(all_labels, all_preds, average="weighted", zero_division=0) if all_preds else 0.0

        scheduler.step(avg_val_loss)

        # Early stopping
        if avg_val_loss < best_val_loss:
            best_val_loss = avg_val_loss
            best_model_state = {k: v.clone() for k, v in model.state_dict().items()}
            patience_counter = 0
        else:
            patience_counter += 1

        progress.current_epoch = epoch + 1
        progress.training_loss = float(avg_train_loss)
        progress.val_loss = float(avg_val_loss)
        progress.val_accuracy = float(val_acc)
        progress.f1_score = float(f1)
        progress.progress_pct = int((epoch + 1) / num_epochs * 100)

        history.append({
            "epoch": epoch + 1,
            "train_loss": float(avg_train_loss),
            "val_loss": float(avg_val_loss),
            "val_accuracy": float(val_acc),
            "f1": float(f1),
        })

        if progress_callback:
            progress_callback(progress)

        if patience_counter >= patience:
            progress.early_stopped = True
            break

    # Load best model
    if best_model_state:
        model.load_state_dict(best_model_state)

    # Final evaluation on validation set
    model.eval()
    final_preds = []
    final_labels = []
    final_probs = []
    with torch.no_grad():
        for features, masks, labels in val_loader:
            features = features.to(device)
            masks = masks.to(device)
            probs = torch.softmax(model(features, masks), dim=-1)
            preds = torch.argmax(probs, dim=-1)
            final_preds.extend(preds.cpu().numpy().tolist())
            final_labels.extend(labels.cpu().numpy().tolist())
            final_probs.extend(probs.cpu().numpy().tolist())

    class_names = [idx_to_class[i] for i in range(num_classes)]
    all_class_indices = list(range(num_classes))
    conf_matrix = (
        confusion_matrix(final_labels, final_preds, labels=all_class_indices).tolist()
        if final_labels
        else []
    )
    class_report = (
        classification_report(
            final_labels,
            final_preds,
            labels=all_class_indices,
            target_names=class_names,
            output_dict=True,
            zero_division=0,
        )
        if final_labels
        else {}
    )

    final_f1 = f1_score(final_labels, final_preds, average="weighted", zero_division=0) if final_labels else 0.0
    final_acc = np.mean([p == l for p, l in zip(final_preds, final_labels)]) if final_labels else 0.0

    preprocessing_config = {
        "target_frames": target_frames,
        "input_dim": input_dim,
        "num_classes": num_classes,
        "architecture": "gru",
    }

    evaluation_metrics = {
        "val_accuracy": float(final_acc),
        "val_f1_weighted": float(final_f1),
        "val_loss": float(best_val_loss),
        "num_train_samples": len(train_ds),
        "num_val_samples": len(val_ds),
        "confusion_matrix": conf_matrix,
        "class_report": class_report,
        "training_history": history[-20:],  # last 20 epochs
        "early_stopped": progress.early_stopped,
        "total_epochs_run": progress.current_epoch,
        "warnings": warnings,
        "timestamp": datetime.utcnow().isoformat(),
    }

    # Save model
    save_model(model, output_path, idx_to_class, preprocessing_config, evaluation_metrics)

    return evaluation_metrics


def train_baseline_model(
    recordings_by_gesture: Dict[str, List[str]],
    output_path: Path,
    progress_callback: Optional[Callable[[TrainingProgress], None]] = None,
    seed: int = 42,
) -> dict:
    """Train scikit-learn baseline classifier."""
    from app.computer_vision.feature_extractor import compute_temporal_statistics

    X_all, y_all = [], []
    warnings = []

    for gesture_name, file_paths in recordings_by_gesture.items():
        for fp in file_paths:
            data = load_recording_data(fp)
            if data is None:
                continue
            landmark_sequence = data.get("landmark_sequence", [])
            if not landmark_sequence:
                continue
            features = compute_temporal_statistics(landmark_sequence)
            X_all.append(features)
            y_all.append(gesture_name)

    if len(X_all) == 0:
        raise ValueError("No valid samples for baseline training")

    X = np.stack(X_all)
    clf = BaselineClassifier(random_state=seed)
    train_info = clf.fit(X, y_all)
    clf.save(output_path)

    return {
        "train_accuracy": train_info.get("train_accuracy", 0.0),
        "n_classes": train_info.get("n_classes", 0),
        "architecture": "random_forest",
        "num_samples": len(X_all),
        "warnings": warnings,
        "timestamp": datetime.utcnow().isoformat(),
    }
