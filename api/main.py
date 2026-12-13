from contextlib import asynccontextmanager
from typing import Literal

from fastapi import FastAPI, HTTPException, Path, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

import services

# DTO de entrada
class ConsultaSimilares(BaseModel):
    texto: str = Field(
        ...,
        description="Texto de la noticia a comparar (título o contenido, según el endpoint).",
        examples=["El banco central anunció un ajuste en la tasa de interés"],
    )
    n: int = Field(
        5, ge=1, le=50,
        description="Número de noticias a recuperar (entre 1 y 50).",
    )
    metrica: Literal["coseno", "euclidiana"] = Field(
        "coseno",
        description="Métrica de similitud. `coseno` (por defecto) o `euclidiana`.",
    )

    model_config = {
        "json_schema_extra": {
            "examples": [
                {"texto": "El banco central anunció un ajuste en la tasa de interés",
                 "n": 5, "metrica": "coseno"}
            ]
        }
    }

# Metadatos de los grupos de endpoints (se ven en Swagger)
tags_metadata = [
    {"name": "Sistema", "description": "Estado de la API y datos de apoyo."},
    {"name": "6.1 Términos", "description": "Términos más representativos de una categoría (TF-IDF)."},
    {"name": "6.2 Nube de palabras", "description": "Nube de palabras de una categoría, como imagen PNG."},
    {"name": "6.3 Similares por título", "description": "Noticias más parecidas según el título."},
    {"name": "6.4 Similares por contenido", "description": "Noticias más parecidas según el contenido."},
    {"name": "6.5 Vector de palabra", "description": "Vector (embedding) Word2Vec de una palabra."},
    {"name": "6.6 Palabras similares", "description": "Palabras más similares según Word2Vec."},
    {"name": "6.7 K-means", "description": "Grupos de K-means con coordenadas PCA."},
    {"name": "6.8 Jerárquico", "description": "Grupos del clustering jerárquico con coordenadas PCA."},
]


@asynccontextmanager
async def lifespan(app: FastAPI):
    services.cargar_recursos()
    yield
    services.limpiar()


app = FastAPI(
    title="API — Análisis de noticias en español",
    description=(
        "Proyecto Ordinario (sección 6). Consulta y análisis de noticias en español "
        "usando TF-IDF, Word2Vec y Sentence Transformers.\n\n"
        "Los modelos se cargan una sola vez al arrancar desde `storage/models`."
    ),
    version="1.0.0",
    openapi_tags=tags_metadata,
    lifespan=lifespan,
)

# Valores reutilizables para documentar parámetros
CategoriaPath = Path(
    ...,
    description="Categoría de noticias. Consulta las disponibles en `GET /categorias`.",
    examples=["macroeconomia"],
)
PalabraPath = Path(
    ...,
    description="Palabra a consultar. Debe existir en el vocabulario de Word2Vec.",
    examples=["empresa"],
)

# Sistema
@app.get("/health", tags=["Sistema"], summary="Estado de la API")
def health():
    """Devuelve el estado de la API, cuántas noticias hay cargadas y qué modelo
    de Sentence Transformers está en uso."""
    return services.estado()


@app.get("/categorias", tags=["Sistema"], summary="Lista de categorías disponibles")
def categorias():
    """Lista las categorías presentes en el conjunto de noticias. Útil para los
    endpoints que reciben una categoría como parámetro (6.1 y 6.2)."""
    return services.listar_categorias()

# 6.1 Términos representativos por categoría
@app.get("/terminos/{categoria}", tags=["6.1 Términos"],
         summary="Términos representativos de una categoría",
         response_description="Lista de términos con su importancia (TF-IDF medio).")
def terminos(
    categoria: str = CategoriaPath,
    n: int = Query(15, ge=1, le=100, description="Cantidad de términos a devolver (1 a 100)."),
):
    """Devuelve los **n** términos más representativos de la categoría, calculados
    como el TF-IDF medio de las noticias de esa categoría. Cada término trae su
    valor de importancia."""
    try:
        return services.terminos_representativos(categoria, n)
    except ValueError as e:
        raise HTTPException(404, str(e))

# 6.2 Nube de palabras por categoría (imagen PNG)
@app.get("/nube/{categoria}", tags=["6.2 Nube de palabras"],
         summary="Nube de palabras de una categoría (PNG)",
         response_description="Imagen PNG de la nube de palabras.",
         responses={200: {"content": {"image/png": {}},
                          "description": "Nube de palabras como imagen PNG."}})
def nube(categoria: str = CategoriaPath):
    """Genera la nube de palabras de la categoría a partir de sus términos más
    representativos (TF-IDF) y la devuelve como imagen **PNG**."""
    try:
        buf = services.nube_png(categoria)
    except ValueError as e:
        raise HTTPException(404, str(e))
    return StreamingResponse(buf, media_type="image/png")

# 6.3 Noticias similares por TÍTULO
@app.post("/similares/titulo", tags=["6.3 Similares por título"],
          summary="Noticias similares por título",
          response_description="Las n noticias más similares, ordenadas de mayor a menor similitud.")
def similares_titulo(consulta: ConsultaSimilares):
    """Genera el embedding del **título** recibido (Sentence Transformers) y lo
    compara contra los títulos almacenados.

    Parámetros del cuerpo:
    - **texto**: título de la noticia a comparar.
    - **n**: número de noticias a recuperar (1-50, por defecto 5).
    - **metrica**: `coseno` (por defecto) o `euclidiana`.

    Cada resultado incluye id, título, contenido (recortado), fuente, fecha,
    categoría y el valor de similitud."""
    return services.recuperar_similares(consulta.texto, "titulo", consulta.n, consulta.metrica)

# 6.4 Noticias similares por CONTENIDO
@app.post("/similares/contenido", tags=["6.4 Similares por contenido"],
          summary="Noticias similares por contenido",
          response_description="Las n noticias más similares, ordenadas de mayor a menor similitud.")
def similares_contenido(consulta: ConsultaSimilares):
    """Genera el embedding del **contenido** recibido (Sentence Transformers) y lo
    compara contra los contenidos almacenados.

    Parámetros del cuerpo:
    - **texto**: contenido de la noticia a comparar (se usan los primeros 2000 caracteres).
    - **n**: número de noticias a recuperar (1-50, por defecto 5).
    - **metrica**: `coseno` (por defecto) o `euclidiana`.

    Cada resultado incluye id, título, contenido (recortado), fuente, fecha,
    categoría y el valor de similitud."""
    return services.recuperar_similares(consulta.texto, "contenido", consulta.n, consulta.metrica)

# 6.5 Vector (embedding) de una palabra
@app.get("/palabra/vector/{palabra}", tags=["6.5 Vector de palabra"],
         summary="Vector (embedding) de una palabra",
         response_description="Palabra, dimensión y vector de Word2Vec.")
def palabra_vector(palabra: str = PalabraPath):
    """Devuelve el vector Word2Vec de la palabra. Responde **404** si la palabra
    no está en el vocabulario."""
    try:
        return services.vector_palabra(palabra)
    except ValueError as e:
        raise HTTPException(404, str(e))

# 6.6 Palabras similares
@app.get("/palabra/similares/{palabra}", tags=["6.6 Palabras similares"],
         summary="Palabras más similares",
         response_description="Lista de palabras similares con su similitud.")
def palabra_similares(
    palabra: str = PalabraPath,
    n: int = Query(10, ge=1, le=50, description="Cantidad de palabras similares a devolver (1 a 50)."),
):
    """Devuelve las **n** palabras más similares según Word2Vec. Responde **404**
    si la palabra no está en el vocabulario."""
    try:
        return services.palabras_similares(palabra, n)
    except ValueError as e:
        raise HTTPException(404, str(e))

# 6.7 / 6.8 Agrupamiento
@app.get("/clustering/kmeans", tags=["6.7 K-means"],
         summary="Agrupamiento K-means",
         response_description="Grupo asignado y coordenadas PCA (x, y) de cada noticia.")
def clustering_kmeans():
    """Devuelve, para cada noticia, el grupo asignado por **K-means** y sus
    coordenadas bidimensionales (PCA), listas para graficar."""
    return services.agrupamiento("cluster_kmeans")


@app.get("/clustering/jerarquico", tags=["6.8 Jerárquico"],
         summary="Agrupamiento jerárquico aglomerativo",
         response_description="Grupo asignado y coordenadas PCA (x, y) de cada noticia.")
def clustering_jerarquico():
    """Devuelve, para cada noticia, el grupo asignado por el **clustering
    jerárquico aglomerativo** y sus coordenadas bidimensionales (PCA)."""
    return services.agrupamiento("cluster_jerarquico")
