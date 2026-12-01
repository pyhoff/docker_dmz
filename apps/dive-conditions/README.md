# Dive Conditions deployment

Build the upstream Dockerfile from the selected Dive Conditions source revision. Use its declared base image. Build and scan on the trusted side, then verify the approved image archive's checksum and image ID before loading it into rootless Docker.

Set `DIVE_CONDITIONS_IMAGE` to the locally loaded image tag and run `docker compose up -d --no-build --pull never` from this directory. The immutable release should use a tag containing the full source commit. The container publishes no host port. A connector on `dmz-dive-conditions-origin` can reach the service at `http://dive-conditions:8080`. The app's separate egress network carries outbound forecast requests.

Allow the app outbound TCP 443 to the following destinations through the reviewed DMZ gateway and host rules.

- `forecast.weather.gov`
- `api.tidesandcurrents.noaa.gov`
- `www.ndbc.noaa.gov`
- `api.open-meteo.com`
- `marine-api.open-meteo.com`

Camera embeds load in the visitor's browser. After starting the container, verify its image ID, Docker health status, and the app's `/`, `/boat`, `/cameras`, and `/api/conditions` endpoints from the origin network. For `/api/conditions`, verify that reports refresh and that forecast responses contain data. A passing `/health` endpoint verifies only that the web process responds.
