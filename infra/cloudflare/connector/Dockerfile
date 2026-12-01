FROM gcr.io/distroless/static-debian13:nonroot@sha256:8ce6dd87e9823c5b48dcfb2c8604714ccb351ce59607327bcc4957448da279b5
COPY --chmod=0755 cloudflared /usr/local/bin/cloudflared
USER 65532:65532
ENV NO_AUTOUPDATE=true
ENTRYPOINT ["/usr/local/bin/cloudflared"]
