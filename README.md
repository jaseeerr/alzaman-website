# Al Zaman International Trading

Nginx serves the website directly from this checkout. The complete domain configuration, including the timed launch, is in `deploy/alzaman.conf`.

## First deployment on Ubuntu

1. Pull `main` as the `website` user. In the repository directory, install the one config as root or with sudo:

   ```sh
   sudo install -m 0644 deploy/alzaman.conf /etc/nginx/conf.d/alzaman.conf
   ```

   The config assumes the checkout is at `/home/website/alzaman-website`. If `pwd -P` shows a different path, change the `set $alzaman_checkout` line in the installed file. Nginx workers need to be able to traverse the parent directories and read `holding.html` and `dist/`.

2. The supplied hostnames are `exampl.com` and `www.example.com`. If these are placeholders, edit `server_name` in the installed file and use your real hostnames in the Certbot command. Both names must point to the VPS and accept HTTP on port 80. Use one active Nginx site for these hostnames. If a previous site block already manages these names and their certificates, preserve that TLS configuration when migrating.

3. Test, reload, then let Certbot configure HTTPS:

   ```sh
   sudo nginx -t && sudo systemctl reload nginx
   sudo certbot --nginx -d exampl.com -d www.example.com
   ```

For later website updates, `git pull` as `website`. Nginx reads the updated files in place. Certbot's SSL settings live in the installed copy of the config.

## Launch behavior

The site opens on **1 December 2026 at 10:22 PM Dubai time (18:22 UTC)**. Nginx checks the VPS clock on incoming requests. Before launch, the homepage and direct website asset URLs return the checklist with HTTP 503 and `Cache-Control: no-store`. Open tabs recheck every five seconds. At the cutoff, Nginx serves the homepage with its animated logo, and the assets are available directly. No Node process, cron job, or manual reload is needed for launch.

## Optional local checks

With Python 3 and Nginx installed, `python3 test/nginx_launch.py` checks the configuration on both sides of the cutoff. A separate local preview is available with Node 18+ using `npm start`; `npm test` tests that preview server.
