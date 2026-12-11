FROM python:3.12-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends nginx procps \
    && rm -rf /var/lib/apt/lists/* \
    && rm -f /etc/nginx/sites-enabled/default

COPY site/ /var/www/shop/
COPY nginx/shop.conf /etc/nginx/sites-available/shop.conf
COPY start-services /usr/local/bin/start-services

# The "bad deploy": the site is enabled, but the files were copied with
# restrictive permissions by a root-owned deploy script.
RUN ln -s /etc/nginx/sites-available/shop.conf /etc/nginx/sites-enabled/shop.conf \
    && chmod 600 /var/www/shop/index.html \
    && chmod +x /usr/local/bin/start-services

CMD ["/bin/sh", "-c", "/usr/local/bin/start-services; exec tail -f /dev/null"]
