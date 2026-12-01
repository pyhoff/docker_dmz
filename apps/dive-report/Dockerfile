FROM node:24-alpine@sha256:da569d43a16b0fb87cfd57abdbf55e8bf7175a19683ebca4328bbddb68061a4c

RUN apk upgrade --no-cache \
    && apk add --no-cache ca-certificates-bundle \
    && apk del --no-cache apk-tools \
    && test -s /etc/ssl/certs/ca-certificates.crt \
    && test ! -e /usr/lib/libssl.so.3 \
    && test ! -e /usr/lib/libcrypto.so.3
ENV NODE_ENV=production
WORKDIR /app
COPY package.json server.mjs counties.mjs index.html style.css app.js anglins-pier.jpg ./
USER node
EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=5s CMD ["node", "-e", "fetch('http://127.0.0.1:8080/health').then(r=>{if(!r.ok)process.exitCode=1}).catch(()=>{process.exitCode=1})"]
CMD ["node", "server.mjs"]
