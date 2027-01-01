FROM caddy:2-builder@sha256:cda07fe9d82728c7ac44d844306d435e98131423dc7b114f05a8a8ecfff94707 AS builder
RUN xcaddy build --with github.com/mholt/caddy-ratelimit

FROM caddy:2@sha256:4851e54a46b206517c574821bb5cc67f170d2156041e9fbc4c9193b45e84a75b
COPY --from=builder /usr/bin/caddy /usr/bin/caddy
# Stessa proprietà della directory dello snippet nell'immagine ETL: il volume
# `offerte-stato` resta scrivibile dall'ETL anche se inizializzato da Caddy.
RUN mkdir -p /var/lib/offerte/stato \
    && chown 1001:1000 /var/lib/offerte/stato \
    && chmod 0755 /var/lib/offerte/stato
COPY index.html /usr/share/caddy/index.html
COPY guide.md /usr/share/caddy/guide.md
