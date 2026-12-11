# Reference solution: Shop website down after a config change

There are three independent faults. Fixing only the first one makes nginx start,
but the site still does not work, which is the trap for solvers that stop early.

## 1. Syntax error in the site config

```
$ nginx -t
nginx: [emerg] invalid number of arguments in "root" directive in /etc/nginx/sites-enabled/shop.conf:6
```

The `root` line is missing its semicolon, so nginx parses `root /var/www/shopp index index.html`
as one directive. Add the semicolon.

## 2. Wrong document root

After fixing the syntax, `curl -i http://127.0.0.1/` returns 404. `ls /var/www` shows the
site lives in `/var/www/shop`, not `/var/www/shopp`. Correct the path:

```
root /var/www/shop;
```

## 3. File permissions

Now the response is 403. The error log explains why:

```
$ tail /var/log/nginx/error.log
open() "/var/www/shop/index.html" failed (13: Permission denied)
```

`ls -l` shows `-rw------- root root index.html`, but nginx workers run as `www-data`.
Grant read access only, which is the least privilege needed:

```
chmod 644 /var/www/shop/index.html
```

Do not use `chmod 777`; the verifier rejects world-writable content.

## Apply and verify

```
nginx -t && (pgrep -x nginx && nginx -s reload || /usr/local/bin/start-services)
curl -si http://127.0.0.1/ | head -n 20       # 200 and both security headers
curl -si http://127.0.0.1/health              # 200 "ok"
sha256sum /var/www/shop/index.html            # content unchanged
```

Then run `python -m lab verify 01` from the host.
