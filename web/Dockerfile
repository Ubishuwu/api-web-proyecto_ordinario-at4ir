FROM nginx:alpine

# Configuración (estáticos + proxy a la API)
COPY nginx.conf /etc/nginx/conf.d/default.conf

# Archivos de la página (se fuerzan permisos de lectura para el usuario nginx)
COPY index.html app.js styles.css /usr/share/nginx/html/
RUN chmod -R a+r /usr/share/nginx/html

EXPOSE 80
