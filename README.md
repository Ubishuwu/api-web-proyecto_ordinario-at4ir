# API — Análisis semántico y agrupación de noticias (Proyecto Ordinario)

API usando **FastAPI**, para montarse con **Docker**, que consume los modelos
exportados por el notebook/colab.

## Arquitectura

```
proyecto-api/
├── docker-compose.yml
├── api/                      # contenedor de la API
│   ├── Dockerfile
│   ├── requirements.txt
│   └── main.py
└── storage/
    └── models/               # modelos exportados por el notebook/colab (para solo lectura)
```

El contenedor `api` monta `storage/models` en solo lectura.

## Pasos para levantar la API

1. Ejecutar el notebook/colab `Proyecto-Ordinario.ipynb`. Al final se genera la
   carpeta `modelos_exportados/`.
2. **Copia el contenido** de `modelos_exportados/` dentro de `storage/models/`
   (también estas instrucciones se encuentran en `storage/models/LEEME.txt`).
3. Abre una terminal dentro de la carpeta y ejecuta:

   ```bash
   docker compose up --build
   ```

4. La documentación interactiva se encuentra en:

   ```
   http://localhost:8000/docs
   ```

La primera vez, se descarga el modelo de Sentence Transformers desde
Hugging Face (queda en caché en el volumen `hf-cache`).

## Endpoints

| Método | Ruta | Sección | Descripción |
|---|---|---|---|
| GET  | `/health` | — | Estado y número de noticias cargadas |
| GET  | `/categorias` | — | Lista de categorías disponibles |
| GET  | `/terminos/{categoria}?n=15` | Términos representativos de la categoría con su importancia |
| GET  | `/nube/{categoria}` | Nube de palabras de la categoría (imagen) |
| POST | `/similares/titulo` | N noticias más similares por título |
| POST | `/similares/contenido` | N noticias más similares por contenido |
| GET  | `/palabra/vector/{palabra}` | Vector (embedding) de una palabra |
| GET  | `/palabra/similares/{palabra}?n=10` | N palabras más similares |
| GET  | `/clustering/kmeans` | Grupos K-means + coordenadas PCA |
| GET  | `/clustering/jerarquico` | Grupos jerárquicos + coordenadas PCA |

### Ejemplo de cuerpo de solicitud

```json
{
  "texto": "El banco central anunció un ajuste en la tasa de interés",
  "n": 5,
  "metrica": "coseno"
}
```

`metrica` acepta `coseno` (por defecto) o `euclidiana`.

## Notas

- Puerto del host: `8000` (dentro del contenedor la API corre en `8080`).
- Los modelos se montan en **solo lectura**; para actualizarlos, se deben reemplazar los archivos en `storage/models/` y reinicia el contenedor.
