FROM nginx:1.29-alpine

# All the page files (*.html, *.js, *.css), so a new page is included automatically.
# The Dockerfile and write-config.sh are not copied into the website.
COPY *.html *.js *.css /usr/share/nginx/html/
COPY --chmod=755 write-config.sh /docker-entrypoint.d/40-write-config.sh
