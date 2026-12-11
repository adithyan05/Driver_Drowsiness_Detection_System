"""Recreate the notebook's MobileNetV2 drowsiness model reproducibly."""
from __future__ import annotations
import os
from pathlib import Path
import kagglehub
import tensorflow as tf
from tensorflow.keras.applications import MobileNetV2
from tensorflow.keras.callbacks import EarlyStopping, ModelCheckpoint
from tensorflow.keras.layers import Dense, Dropout, GlobalAveragePooling2D
from tensorflow.keras.models import Sequential
from tensorflow.keras.preprocessing.image import ImageDataGenerator

ROOT = Path(__file__).resolve().parent
MODEL_PATH = ROOT / "model" / "best_drowsiness_model.h5"
IMG_SIZE = (224, 224)
BATCH_SIZE = int(os.getenv("BATCH_SIZE", "32"))
EPOCHS = int(os.getenv("EPOCHS", "10"))
EXPECTED_MAPPING = {"Drowsy": 0, "Non Drowsy": 1}


def find_dataset_root(download_path: str) -> str:
    for root, directories, _ in os.walk(download_path):
        names = set(directories)
        if set(EXPECTED_MAPPING).issubset(names):
            return root
    raise RuntimeError("Could not locate Drowsy and Non Drowsy class directories.")


def main() -> None:
    tf.keras.utils.set_random_seed(42)
    download_path = kagglehub.dataset_download("ismailnasri20/driver-drowsiness-dataset-ddd")
    dataset_path = find_dataset_root(download_path)
    datagen = ImageDataGenerator(rescale=1.0 / 255, validation_split=0.2)
    train = datagen.flow_from_directory(dataset_path, target_size=IMG_SIZE, batch_size=BATCH_SIZE, class_mode="binary", subset="training", shuffle=True, seed=42)
    validation = datagen.flow_from_directory(dataset_path, target_size=IMG_SIZE, batch_size=BATCH_SIZE, class_mode="binary", subset="validation", shuffle=False)
    if train.class_indices != EXPECTED_MAPPING:
        raise RuntimeError(f"Unexpected class mapping: {train.class_indices}. Expected: {EXPECTED_MAPPING}")
    backbone_weights = ROOT / "model" / "mobilenet_v2_1.0_224_no_top.h5"
    if not backbone_weights.exists():
        raise FileNotFoundError(f"Missing MobileNetV2 backbone weights: {backbone_weights}")
    base = MobileNetV2(weights=str(backbone_weights), include_top=False, input_shape=(224, 224, 3))
    base.trainable = False
    model = Sequential([base, GlobalAveragePooling2D(), Dropout(0.3), Dense(128, activation="relu"), Dropout(0.3), Dense(1, activation="sigmoid")])
    model.compile(optimizer="adam", loss="binary_crossentropy", metrics=["accuracy"])
    MODEL_PATH.parent.mkdir(exist_ok=True)
    callbacks = [EarlyStopping(monitor="val_loss", patience=3, restore_best_weights=True), ModelCheckpoint(MODEL_PATH, monitor="val_loss", save_best_only=True)]
    model.fit(train, validation_data=validation, epochs=EPOCHS, callbacks=callbacks)
    print(f"Saved model: {MODEL_PATH}")

if __name__ == "__main__":
    main()


