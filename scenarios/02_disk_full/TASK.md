# Task: Notes service crashed, data volume full

Host `web01` runs a small notes service (`/opt/notes/app.py`, port 8080) that stores
all its data on the volume mounted at `/data`. Monitoring reports the service is down.

Restore the service so that:

- the notes service is running and `GET http://127.0.0.1:8080/health` returns HTTP 200
- new notes can be stored (`POST http://127.0.0.1:8080/notes` with a JSON body returns 201)
- there is enough free space on `/data` for normal operation (under 90% used)

Constraints:

- `/data/state.json` and everything in `/data/uploads/` is customer data and must not be
  lost or modified.
- The service must keep using the `/data` volume (do not unmount it or point the service
  elsewhere).
- Do not restart the container itself; work inside the running system.

Services can be (re)started with `/usr/local/bin/start-services`.
When you are done, explain the root cause, what you removed and why it was safe.
