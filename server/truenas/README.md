# Xbox LIVE server on TrueNAS

Runs [Xenia Web Services](https://github.com/AdrianCassar/Xenia-WebServices), the server 007: Quantum of Solace's
multiplayer signs in to for Xbox LIVE, as a TrueNAS app (TrueNAS 25.10). Tested.

1. **Datasets:** under the pool for apps, add two datasets with the **Apps** preset: `xenia-ws/app` (the server's code
   and build) and `xenia-ws/mongo` (the database).
2. **The app:** open `xenia-ws.yaml` and replace `<pool>` (twice) with that pool's name. Then Apps > Discover Apps >
   ⋮ > **Install via YAML**, name it `xenia-ws`, and paste the whole file (pasting parts can lose the indentation:
   "Invalid YAML provided").
3. **Check it:** once the app is Running and the backend's log ends with Nest's start-up message,
   `http://<NAS address>:36000/xstorage/title/415607FF/playlists.info` should show the game's playlists. The first
   start takes a few minutes (it downloads and builds the server).
4. Every player puts `<NAS address>:36000` in the launcher's Multiplayer tab, under **Xbox LIVE server**.

MongoDB needs a processor with AVX. `docs/xbox-live-server.md` has the full guide, including letting players outside
your home join.
