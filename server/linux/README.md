# Xbox LIVE server with Docker (Linux)

Runs [Xenia Web Services](https://github.com/AdrianCassar/Xenia-WebServices), the server 007: Quantum of Solace's
multiplayer signs in to for Xbox LIVE, with Docker on Linux, a NAS, or WSL 2 with mirrored networking. Not with Docker
Desktop on Windows: it hides players' addresses from the server (use the Windows setup). **Not tested yet.**

1. In this folder: `docker compose up -d`. The first start downloads the server at the tested version and the archive
   of the game's original Xbox LIVE files, then builds it (a few minutes); it keeps everything in `./data`.
2. Allow TCP port 36000 through the machine's firewall if it has one.
3. Every player puts `<this machine's address>:36000` in the launcher's Multiplayer tab, under **Xbox LIVE server**.

Check it: `http://<address>:36000/xstorage/title/415607FF/playlists.info` should show the game's playlists.
`docs/xbox-live-server.md` has the full guide, including letting players outside your home join.
