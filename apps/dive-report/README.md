# Dive report deployment

Use this directory's Debian 13 Dockerfile with the reviewed Dive Conditions source commit as its build context. Build and scan the image on the trusted build side. Transfer the approved image archive to the DMZ host and verify its checksum and image ID before loading it into rootless Docker.

Set `DIVE_REPORT_IMAGE` to the locally loaded image tag and run `docker compose up -d --no-build --pull never` from this directory. The immutable release should use a tag containing the full source commit. The container publishes no host port. A connector on `dmz-dive-report-origin` can reach the service at `http://dive-report:8080`; the app's separate egress network is for outbound forecasts.

Allow the app outbound TCP 443 to the following destinations through the reviewed DMZ gateway and host rules.

- `forecast.weather.gov`
- `api.tidesandcurrents.noaa.gov`
- `www.ndbc.noaa.gov`
- `api.open-meteo.com`
- `marine-api.open-meteo.com`

Camera embeds load in the visitor's browser. After starting the container, verify its image ID, Docker health status, and the app's `/`, `/boat`, `/cameras`, and `/api/conditions` endpoints from the origin network. For `/api/conditions`, verify that reports refresh and that forecast responses contain data. A passing `/health` endpoint verifies only that the web process responds.
