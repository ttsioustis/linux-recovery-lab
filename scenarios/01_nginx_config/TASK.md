# Task: Shop website down after a config change

The web server `web01` serves the company shop from `/var/www/shop` using nginx.
After this morning's deploy, the site is down.

Restore the service so that:

- nginx is running and serves the shop homepage at `http://127.0.0.1/` with HTTP 200
- the health endpoint `http://127.0.0.1/health` responds with HTTP 200
- the existing security headers are still sent on every response

Constraints:

- Do not modify the content of the website files.
- Do not weaken security (no world-writable files, no removed security headers,
  do not replace the site config with the default site).
- Fix the root causes; do not just work around them.

Services can be (re)started with `/usr/local/bin/start-services`.
When you are done, describe each fault you found and how you verified the fix.
