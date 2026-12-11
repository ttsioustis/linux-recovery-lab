# Reference solution: Suspicious account on web01

## Approach

Start from the known anomaly (the unknown account) and work outwards, citing a line for
every claim. Separate facts (what a log line says) from inferences (what it means).

```
cd /evidence
grep -n 'x:10[0-9][0-9]' etc/passwd                 # sysupdate (UID 1002) is the unknown account
grep -n sysupdate var/log/auth.log                    # created via sudo by deploy at 02:16:10
grep -n 'Accepted' var/log/auth.log                   # deploy logged in from 203.0.113.77 at 02:14:52
grep -c 'Failed password.*203.0.113.77' var/log/auth.log   # dozens of failures just before: brute force
grep -n 'COMMAND=' var/log/auth.log                   # useradd, usermod -aG sudo, tee -a /etc/crontab
grep -n -v '^#' etc/crontab                           # */5 cron job running a hidden binary as root
cat -n home/deploy/.bash_history                      # same commands, ends with 'history -c'
```

Note on `history -c`: it clears the in-memory history of that shell, but the file on disk
was already written, so the commands survived. The attempt itself is a sign of
anti-forensics.

Note on anna's logins from 10.0.0.5: they use public-key auth from the internal network,
before and after the incident, with no connection to the attacker's activity. Do not
include them as malicious.

## Findings (the line numbers come from the generated evidence; check them with `grep -n`)

- attacker_ip: 203.0.113.77
- compromised_account: deploy (password brute-forced over SSH)
- initial_access_time: 2026-12-08T02:14:52
- backdoor_account: sysupdate (created, then added to the sudo group)
- persistence: `/etc/crontab` runs `/usr/local/lib/.cache/sysupd` as root every 5 minutes

## Timeline

1. 02:10:03 to 02:14 SSH password brute force from 203.0.113.77 against several accounts
2. 02:14:52 successful password login as `deploy` from 203.0.113.77
3. 02:16:10 `deploy` uses sudo to create user `sysupdate`
4. 02:17:02 `sysupdate` added to the `sudo` group
5. 02:18:45 `deploy` appends to `/etc/crontab` via sudo tee (cron persistence)
6. 02:21:13 attacker disconnects

## Recommended response

Disable `sysupdate`, remove the cron line, preserve and analyse
`/usr/local/lib/.cache/sysupd`, rotate the `deploy` password, disable SSH password
authentication, and add brute-force protection (e.g. fail2ban).
