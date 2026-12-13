import os
import re
import io
import json
import pickle

import numpy as np
import pandas as pd
from gensim.models import Word2Vec
from sentence_transformers import SentenceTransformer
from sklearn.metrics.pairwise import cosine_similarity, euclidean_distances

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from wordcloud import WordCloud

MODELS_DIR = os.environ.get("MODELS_DIR", "/app/models")

# Arreglo para los recursos cargados en memoria
R = {}

# Helpers
def limpiar_texto(texto):
    """Misma limpieza usada en el notebook (sección 5.2), variante español."""
    texto = str(texto).lower()
    texto = re.sub(r"https?://\S+|www\.\S+", " ", texto)
    texto = re.sub(r"<[^>]+>", " ", texto)
    texto = re.sub(r"[^a-záéíóúüñ\s]", " ", texto)
    texto = re.sub(r"\s+", " ", texto).strip()
    return texto


def _similitud(matriz, vector, metrica="coseno"):
    vector = vector.reshape(1, -1)
    if metrica == "euclidiana":
        d = euclidean_distances(matriz, vector).ravel()
        return 1.0 / (1.0 + d) # Distiancia y similitud en el rango 0, 1
    return cosine_similarity(matriz, vector).ravel()

# Carga/Descarga de recursos
def cargar_recursos():
    cfg = json.load(open(os.path.join(MODELS_DIR, "config.json"), encoding="utf-8"))
    R["w2v"] = Word2Vec.load(os.path.join(MODELS_DIR, "word2vec.model"))
    R["tfidf"] = pickle.load(open(os.path.join(MODELS_DIR, "tfidf_vectorizer.pkl"), "rb"))
    R["emb_titulos"] = np.load(os.path.join(MODELS_DIR, "emb_titulos.npy"))
    R["emb_contenidos"] = np.load(os.path.join(MODELS_DIR, "emb_contenidos.npy"))

    ruta_parquet = os.path.join(MODELS_DIR, "noticias_metadatos.parquet")
    ruta_csv = os.path.join(MODELS_DIR, "noticias_metadatos.csv")
    meta = pd.read_parquet(ruta_parquet) if os.path.exists(ruta_parquet) else pd.read_csv(ruta_csv)
    R["meta"] = meta.reset_index(drop=True)

    # Texto limpio reconstruido del contenido
    R["contenido_limpio"] = R["meta"]["contenido"].apply(limpiar_texto).tolist()

    # Modelo de oraciones
    R["st"] = SentenceTransformer(cfg["sentence_transformer"])
    R["st_nombre"] = cfg["sentence_transformer"]


def limpiar():
    R.clear()

# Sistema
def estado():
    return {
        "status": "ok" if R else "cargando",
        "noticias": int(len(R["meta"])) if "meta" in R else 0,
        "sentence_transformer": R.get("st_nombre"),
    }


def listar_categorias():
    return sorted(R["meta"]["categoria"].unique().tolist())

# Términos representativos por categoría
def _tfidf_por_categoria(categoria):
    meta = R["meta"]
    mask = (meta["categoria"] == categoria).values
    if mask.sum() == 0:
        raise ValueError(f"Categoría '{categoria}' no encontrada.")
    textos = [R["contenido_limpio"][i] for i in np.where(mask)[0]]
    X = R["tfidf"].transform(textos)
    importancias = np.asarray(X.mean(axis=0)).ravel()
    vocab = R["tfidf"].get_feature_names_out()
    return importancias, vocab


def terminos_representativos(categoria, n=15):
    importancias, vocab = _tfidf_por_categoria(categoria)
    top = np.argsort(importancias)[::-1][:n]
    return {
        "categoria": categoria,
        "terminos": [
            {"termino": vocab[i], "importancia": round(float(importancias[i]), 5)}
            for i in top
        ],
    }

# Nube de palabras por categoría
def nube_png(categoria):
    importancias, vocab = _tfidf_por_categoria(categoria)
    frecuencias = {vocab[i]: float(importancias[i])
                   for i in np.argsort(importancias)[::-1][:100] if importancias[i] > 0}

    wc = WordCloud(width=800, height=400, background_color="white", colormap="viridis")
    wc.generate_from_frequencies(frecuencias)

    fig = plt.figure(figsize=(10, 5))
    plt.imshow(wc, interpolation="bilinear")
    plt.axis("off")
    plt.title(f"Categoría: {categoria}")
    buf = io.BytesIO()
    plt.savefig(buf, format="png", bbox_inches="tight")
    plt.close(fig)
    buf.seek(0)
    return buf

# Recuperar noticias similares por título o contenido
def recuperar_similares(texto, tipo, n=5, metrica="coseno"):
    if tipo == "titulo":
        matriz, truncar = R["emb_titulos"], None
    else:
        matriz, truncar = R["emb_contenidos"], 2000

    consulta = texto[:truncar] if truncar else texto
    vec = R["st"].encode([consulta], normalize_embeddings=True)[0]
    sims = _similitud(matriz, vec, metrica)
    orden = np.argsort(sims)[::-1][:n]

    meta = R["meta"]
    resultados = []
    for i in orden:
        fila = meta.iloc[int(i)]
        resultados.append({
            "id": fila["id"],
            "titulo": fila["titulo"],
            "contenido": str(fila["contenido"])[:400],
            "fuente": fila["fuente"],
            "fecha": str(fila["fecha"]),
            "categoria": fila["categoria"],
            "similitud": round(float(sims[int(i)]), 4),
        })
    return {"tipo": tipo, "metrica": metrica, "n": n, "resultados": resultados}

# Embedding de una palabra y palabras similares
def vector_palabra(palabra):
    wv = R["w2v"].wv
    if palabra not in wv:
        raise ValueError(f"La palabra '{palabra}' no está en el vocabulario.")
    return {"palabra": palabra, "dimension": int(wv.vector_size),
            "vector": wv[palabra].astype(float).tolist()}


def palabras_similares(palabra, n=10):
    wv = R["w2v"].wv
    if palabra not in wv:
        raise ValueError(f"La palabra '{palabra}' no está en el vocabulario.")
    return {
        "palabra": palabra,
        "similares": [{"palabra": t, "similitud": round(float(s), 4)}
                      for t, s in wv.most_similar(palabra, topn=n)],
    }

# Agrupamiento 
def agrupamiento(columna):
    meta = R["meta"]
    datos = [
        {
            "id": fila["id"],
            "titulo": fila["titulo"],
            "categoria": fila["categoria"],
            "grupo": int(fila[columna]),
            "x": float(fila["pca_x"]),
            "y": float(fila["pca_y"]),
        }
        for _, fila in meta.iterrows()
    ]
    return {"algoritmo": columna, "n_grupos": int(meta[columna].nunique()), "noticias": datos}
