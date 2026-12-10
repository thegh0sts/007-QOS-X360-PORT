# Xbox LIVE server (Xenia Web Services)

With a server address set, multiplayer signs in to Xbox LIVE through
[Xenia Web Services](https://github.com/AdrianCassar/Xenia-WebServices), the server written for Xenia Canary
Netplay, and downloads the game's original Xbox LIVE files (playlists, message of the day) from it. Find Game
matches players into public matches, and private matches are joined from **Party Invite**: it lists the games other
players on the server are hosting; pick the host's. There's no friends list (everyone on the server sees every
joinable game) and the host can't send invites.

Most playlists need at least 4 players (Teamwork 6) before a Find Game match starts. Private matches have no minimum.

**Tested so far:** the TrueNAS setup below and the Windows scripts. Docker on Linux hasn't been tested yet.

The server only introduces players to each other. The matches themselves go directly between the players' PCs.

## What the server needs

- **Docker** on Linux (a NAS, a home server, a Linux PC). On Windows, Docker Desktop hides each player's real address
  from the server, which matching depends on: there, install Node.js and MongoDB directly instead.
- **The server** (Node.js) and **MongoDB** (its database).
- **Title storage**: the archive of the games' original Xbox LIVE files
  ([TitleManagedStorageArchiveXbox360](https://github.com/AdrianCassar/TitleManagedStorageArchiveXbox360)) in the
  server's `src/xstorage/title`, and `xstorage` on. Quantum of Solace's multiplayer asks for its playlists as soon as
  it is signed in.

## Setup files

The [server](../server) folder has ready-made setup files, also downloadable on their own from the releases page (the
`-server` releases): `windows/` (`setup.bat`, then `start.bat`) for Windows without Docker, `truenas/` (`xenia-ws.yaml`,
the app below) and `linux/` (`compose.yaml`) for Docker on Linux, WSL 2 with mirrored networking or another NAS. They
download the server at the version this port is tested with; the server itself isn't part of this project. The TrueNAS
setup and the Windows scripts have been tested; Docker on Linux hasn't yet.

## Setting it up on TrueNAS (25.10)

There's no ready-made image of the server: the app below starts a stock Node.js container that downloads the server
and the title storage archive and builds the server the first time it starts (a few minutes; later starts take about a
minute).

1. **Datasets**: under the pool for apps, add two datasets with the **Apps** preset, for example `xenia-ws/app` (the
   server's code and build) and `xenia-ws/mongo` (the database).
2. **The app**: Apps > Discover Apps > ⋮ > **Install via YAML**, named `xenia-ws`, with the YAML below (also
   `server/truenas/xenia-ws.yaml`). Replace `<pool>` with the pool's name (the Datasets page shows each dataset's full
   path):

```yaml
services:
  database:
    image: mongo:8
    restart: unless-stopped
    volumes:
      - /mnt/<pool>/xenia-ws/mongo:/data/db

  backend:
    image: node:24
    restart: unless-stopped
    working_dir: /app
    command:
      - sh
      - -c
      - >-
        if [ ! -d /app/src/.git ]; then git clone https://github.com/AdrianCassar/Xenia-WebServices /app/src; fi &&
        cd /app/src && git fetch -q origin && git checkout -q f256139 &&
        if [ ! -d src/xstorage/title/.git ]; then git clone --depth 1 https://github.com/AdrianCassar/TitleManagedStorageArchiveXbox360 src/xstorage/title; fi &&
        npm ci && npm run build && node dist/main
    environment:
      API_PORT: "36000"
      MONGO_URI: "mongodb://database:27017/"
      SWAGGER_API: "true"
      nginx: "false"
      xstorage: "true"
    ports:
      - "36000:36000"
    volumes:
      - /mnt/<pool>/xenia-ws/app:/app
    depends_on:
      - database
```

   - The server is pinned to a known version (commit f256139, 6 Dec 2026).
   - `nginx: "false"`: the server reads each player's address from the connection itself. Set it to `"true"` only
     behind a proxy or tunnel (below), so it reads the forwarded address instead.
   - `SWAGGER_API: "true"` shows the API page at `/api` (handy for checking registered players). Turn it off before
     opening the server to the internet.
   - MongoDB needs a processor with AVX (any desktop processor from the last decade).
3. **Check it**: once the app is Running and the backend container's log ends with Nest's start-up message, open
   `http://<server address>:36000/`. `http://<server address>:36000/xstorage/title/415607FF/playlists.info` should
   show Quantum of Solace's playlists.
4. **The game**: in the launcher's Multiplayer tab, put `<server address>:36000` in **Xbox LIVE server (optional)**.
   `game_mp.log` then has `xlive: online as <gamertag> ... from <your address>`.

Pasting YAML into TrueNAS can lose its indentation ("Invalid YAML provided"): paste the whole file, not parts.

## Letting other players use it

1. **Tailscale, for friends only (easiest, nothing public).** Run Tailscale on the server (TrueNAS has a Tailscale
   app). Friends install Tailscale and you invite them to your tailnet, or share just the server with them. Everyone
   then uses the server at its Tailscale address, `100.x.x.x:36000`. Game traffic between players also goes over
   Tailscale, so nobody needs to open router ports. The best choice for testing with a few people; nothing is
   exposed to the internet.

2. **A public web address through a tunnel (no router changes).**
   - Options: **Cloudflare Tunnel** (the `cloudflared` app on TrueNAS, with a domain on Cloudflare), or **Tailscale
     Funnel**.
   - What you get: a public `https://` address pointing at port 36000. Your home address stays hidden, and HTTPS is
     handled for you. The game accepts `https://` addresses.
   - The catch: the server identifies each player by the address it sees. Behind a tunnel, that's the tunnel's
     address unless the server reads the forwarded header: set `nginx: "true"` in the YAML, so it trusts
     `X-Forwarded-For`. Cloudflare sends that header; check that Funnel does before relying on it.

3. **Port forward and a reverse proxy.** A proxy app on the server (Nginx Proxy Manager, Caddy) with a DNS name
   (DuckDNS, for example) and a Let's Encrypt certificate, and port 443 forwarded to it on the router. The most
   control, but your home address is public. Set `nginx: "true"` here too.

Before opening the server to the internet, whichever way:

- `SWAGGER_API: "false"` (no public API page).
- Only port 36000 goes through the proxy or tunnel. MongoDB isn't published in the YAML above: keep it that way.
- Rate limits at the proxy or tunnel. The server has no logins, so anyone can register players or create sessions.
- Back up the database dataset (a snapshot task).

Hosting matches for players outside your network will also need the host's game ports reachable (UPnP, not done yet),
unless everyone is on Tailscale.
