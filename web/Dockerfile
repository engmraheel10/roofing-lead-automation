FROM nginx:1.27-alpine

COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY index.html privacy.html terms.html app.js /usr/share/nginx/html/

EXPOSE 3200
