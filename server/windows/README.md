# Xbox LIVE server on Windows

Runs [Xenia Web Services](https://github.com/AdrianCassar/Xenia-WebServices), the server 007: Quantum of Solace's
multiplayer signs in to for Xbox LIVE, on a Windows PC without Docker (Docker Desktop hides players' addresses from the
server). Tested.

1. Open an **administrator** Command Prompt in this folder and run `setup.bat`. It installs Node.js, MongoDB (as a
   background service) and Git with winget, downloads the server at the tested version and the archive of the game's
   original Xbox LIVE files into a `xenia-ws` folder here, builds it, and opens TCP port 36000 in Windows Firewall.
   Run it again if it says Node.js or Git isn't on PATH yet.
2. Run `start.bat` and leave its window open while people play; close it to stop the server.
3. Every player puts `<this PC's address>:36000` in the launcher's Multiplayer tab, under **Xbox LIVE server**.

`docs/xbox-live-server.md` has the full guide, including letting players outside your home join.
