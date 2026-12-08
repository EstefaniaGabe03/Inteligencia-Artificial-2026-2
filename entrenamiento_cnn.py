#Clasificación experimental de radiografias de tórax
#Modelo: Red Neuronal Convolucional (CNN)
#Clases: Normal (0) y PNeumonia (1)
#Librerias principales: TensorFlow / Keras

from pathlib import Path
import json

import numpy as np
import tensorflow as tf
import matplotlib.pyplot as plt

from sklearn.metrics import (
    classification_report,
    confusion_matrix,
    ConfusionMatrixDisplay
)

#DESARROLLO DEL PROYECTO
BASE_DIR = Path(__file__).resolve().parent

#RUTA IMAGENES
DATA_DIR = BASE_DIR / "data" / "chest_xray"

#CARPETAS RESULTADOS_MODELOS
RESULTS_DIR = BASE_DIR / "resultados"
MODEL_DIR = BASE_DIR / "modelos"

RESULTS_DIR.mkdir(exist_ok=True)
MODEL_DIR.mkdir(exist_ok=True)

#PARAMETROS DEL ENTRENAMIENTO
IMG_SIZE = (180, 180)
BATCH_SIZE = 32
EPOCHS = 10
SEED = 42

#El orden de las clases se fija para que las etiquetas tengan siempre 
#el mismo significado.
CLASS_NAMES = ["NORMAL", "PNEUMONIA"]

print("TensorFlow:", tf.__version__)
print("Carpeta del dataset:", DATA_DIR)

#ESTRUCTURA DEL DATASET

SPLITS = ["train", "val", "test"]

for split in SPLITS:
    for class_name in CLASS_NAMES:
        folder = DATA_DIR / split / class_name

        if not folder.is_dir():
            raise FileNotFoundError(
                f"No se encontró la carpeta: {folder}\n"
                "Comprueba la estructura del dataset."
            )

        #COMPROBACIÓN DE EXISTENCIA DE IMAGENES EN CADA CARPETA
        image_files = [
            p for p in folder.iterdir()
            if p.is_file()
            and p.suffix.lower() in [".jpg", ".jpeg", ".png"]
        ]

        if not image_files:
            raise ValueError(
                f"No se encontraron imágenes en: {folder}"
            )

        print(f"{split}/{class_name}: {len(image_files)} imágenes")

#CARGAR IMAGENES

#Las imagenes se redimensionan y se conviertes y se convierten a escala de grises
#Las etiquetas se codifican como 0 y 1.

train_ds = tf.keras.utils.image_dataset_from_directory(
    DATA_DIR / "train",
    class_names=CLASS_NAMES,
    image_size=IMG_SIZE,
    color_mode="grayscale",
    batch_size=BATCH_SIZE,
    label_mode="binary",
    shuffle=True,
    seed=SEED
)
val_ds = tf.keras.utils.image_dataset_from_directory(
    DATA_DIR / "val",
    class_names=CLASS_NAMES,
    image_size=IMG_SIZE,
    color_mode="grayscale",
    batch_size=BATCH_SIZE,
    label_mode="binary",
    shuffle=False
)

test_ds = tf.keras.utils.image_dataset_from_directory(
    DATA_DIR / "test",
    class_names=CLASS_NAMES,
    image_size=IMG_SIZE,
    color_mode="grayscale",
    batch_size=BATCH_SIZE,
    label_mode="binary",
    shuffle=False
)

print("Etiquetas:", CLASS_NAMES)

#Prefetch permite preparar el siguiente lote de imágenes
#mientras TensorFlow procesa el lote actual.

AUTOTUNE = tf.data.AUTOTUNE

train_ds = train_ds.prefetch(AUTOTUNE)
val_ds = val_ds.prefetch(AUTOTUNE)
test_ds = test_ds.prefetch(AUTOTUNE)

#CONSTRUCCION DE LA RED NEURONAL CONVOLUCIONAL (CNN)

model = tf.keras.Sequential([
    #Entrada: imagen 180 x 180 con una escala de grises
    tf.keras.layers.Input(shape=(180, 180, 1)),

    #Convierte los píxeles de 0-255 a valores de 0-1
    tf.keras.layers.Rescaling(1.0 / 255),

    #Primer bloque convolucional
    tf.keras.layers.Conv2D(
        32, (3, 3), activation="relu", padding="same"
    ),
    tf.keras.layers.MaxPooling2D((2, 2)),

    #Segundo bloque convolucional
    tf.keras.layers.Conv2D(
        64, (3, 3), activation="relu", padding="same"
    ),
    tf.keras.layers.MaxPooling2D((2, 2)),

    #Tercer bloque convolucional
    tf.keras.layers.Conv2D(
        128, (3, 3), activation="relu", padding="same"
    ),
    tf.keras.layers.MaxPooling2D((2, 2)),

    #RESUME LOS MAPAS
    tf.keras.layers.GlobalAveragePooling2D(),

    #Capa densa para aprender combinaciones de caracteristicas
    tf.keras.layers.Dense(64, activation="relu"),

    #Reduce el riesgo de sobreajuste
    tf.keras.layers.Dropout(0.4),

    #Salida binaria: probabilidad de la clase de NEUMONIA
    tf.keras.layers.Dense(1, activation="sigmoid")
])

#COMPILACIÓN DEL MODELO

model.compile(
    optimizer="adam",
    loss="binary_crossentropy",
    metrics=[
        "accuracy",
        tf.keras.metrics.Precision(name="precision"),
        tf.keras.metrics.Recall(name="recall")
    ]
)

#MUESTRA LAS CAPAS Y LOS PARAMETROS DE LA CNN
model.summary()

#CONFIGURACIÓN DEL ENTRENAMIENTO

callbacks = [
    #Detiene el entrenamiento si la validación deja de mejorar.
    tf.keras.callbacks.EarlyStopping(
        monitor="val_loss",
        patience=3,
        restore_best_weights=True
    ),

    #Guarda la mejor versión según la pérdida de validación
    tf.keras.callbacks.ModelCheckpoint(
        filepath=str(MODEL_DIR / "mejor_cnn.keras"),
        monitor="val_loss",
        save_best_only=True
    )
]

#ENTRENAMIENTO DE LA CNN

history = model.fit(
    test_ds,
    validation_data=val_ds,
    epochs=EPOCHS,
    callbacks=callbacks
)

#GUARDA EL HISTORIAL PARA ANALIZAR LOS RESULTADOS
history_data = {
    key:[float(value) for value in values]
    for key, values in history.history.items()
}

with open(
    RESULTS_DIR / "historial_entrenamiento.json",
    "w",
    encoding="utf-8"
) as file:
    json.dump(history_data, file, indent=2)

#EVALUAR CON EL CONJUNTO DE PRUEBA

#El conjunto test no se utiliza para ajustar los pesos.
test_metrics = model.evaluate(test_ds, return_dict=True)

print("\nMÉTRICAS DEL CONJUNTO DE PRUEBA")

for metric, value in test_metrics.items():
    print(f"{metric}: {value:.4f}")

with open(
    RESULTS_DIR / "metricas_prueba.json",
    "w",
    encoding="utf-8"
) as file:
    json.dump(
        {key: float(value) for key, value in test_metrics.items()},
        file,
        indent=2
    )

#PREDICCIONES Y MATRIZ DE CONFUSIÓN

y_true = []
y_prob = []

for images, labels in test_ds:
    probabilities = model.predict(images, verbose=0).ravel()

    y_prob.extend(probabilities.tolist())
    y_true.extend(
        labels.numpy().astype(int).ravel().tolist()
    )

#UMBRAL DE 0.5 PARA LA CLASIFICACIÓN EXPERIMENTAL
y_pred = (np.array(y_prob) >= 0.5).astype(int)

print("\nREPORTE DE CLASIFICAIÓN")

report = classification_report(
    y_true,
    y_pred,
    labels=[0, 1],
    target_names=CLASS_NAMES,
    zero_division=0,
    output_dict=True
)

print(
    classification_report(
        y_true,
        y_pred,
        labels=[0, 1],
        target_names=CLASS_NAMES,
        zero_division=0
    )
)
with open(
    RESULTS_DIR / "reporte_clasificacion.json",
    "w",
    encoding="utf-8"
) as file:
    json.dump(report, file, indent=2)

#MATRIZ DE CONFUSION
cm = confusion_matrix(y_true, y_pred, labels=[0, 1])

display = ConfusionMatrixDisplay(
    confusion_matrix=cm,
    display_labels=CLASS_NAMES
)

display.plot()
plt.title("Matriz de confusión - CNN")
plt.tight_layout()
plt.savefig(
    RESULTS_DIR / "matriz_confusion.png",
    dpi=150
)
plt.close()

#GRAFICACION

#Grafica de exactitud
plt.figure()
plt.plot(
    history.history["accuracy"],
    label="Entrenamiento"
)
plt.plot(
    history.history["val_accuracy"],
    label="Validación"
)
plt.xlabel("Época")
plt.ylabel("Exactitud")
plt.title("Exactitud durante el entrenamiento")
plt.legend()
plt.tight_layout()
plt.savefig(RESULTS_DIR / "exactitud.png", dpi=150)
plt.close()

#Grafica de pérdida
plt.figure()
plt.plot(
    history.history["loss"],
    label="Entrenamiento"
)
plt.plot(
    history.history["val_loss"],
    label="Validación"
)
plt.xlabel("Época")
plt.ylabel("Pérdida")
plt.title("Pérdida durante el entrenamiento")
plt.legend()
plt.tight_layout()
plt.savefig(RESULTS_DIR / "perdida.png", dpi=150)
plt.close()

#GUARDAR MODELO FINAL

model.save(MODEL_DIR / "cnn_radiografias_final.keras")

print("\nProceso terminado.")
print("Modelo guardado en:", MODEL_DIR)
print("Resultados guardados en:", RESULTS_DIR)
print("Los resultados son experimentales, no diagnósticos médicos.")
