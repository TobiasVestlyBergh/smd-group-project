FROM nginx:1.29-alpine

COPY index.html pets.html owners.html appointments.html medications.html /usr/share/nginx/html/
COPY config.js api.js dashboard.js pets.js owners.js appointments.js medications.js /usr/share/nginx/html/
COPY style.css shell.css /usr/share/nginx/html/
COPY --chmod=755 write-config.sh /docker-entrypoint.d/40-write-config.sh