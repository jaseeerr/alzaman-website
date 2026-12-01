# Al Zaman International Trading

The website opens at **10:22 PM Dubai time on 1 December 2026** (18:22 UTC). Before then, the Node.js server returns a launch checklist for page and asset requests. Open tabs refresh automatically. At the cutoff, the server starts serving the website and keeps it available. The decision uses the VPS clock.

## Run locally

With Node.js 18 or newer and npm, run the following from the project root. The application uses only Node's standard library.

```sh
npm test
npm start
```

Open `http://127.0.0.1:3080/`. Use the Node server for previews and hosting. Opening `dist/index.html` directly or serving `dist/` with a static web server bypasses the launch gate.

## Deploy on Ubuntu

1. Place the private repository in `/var/www/alzaman-website`. The `www-data` service account needs read access to the application and website files. Verify the clock and Node installation.

   ```sh
   cd /var/www/alzaman-website
   timedatectl status
   command -v node
   node --version
   npm test
   ```

2. Install the systemd unit. It listens on `127.0.0.1:3080`. Its `ExecStart` uses `/usr/bin/node`. If your system-wide Node binary is elsewhere, adjust the installed unit before starting it.

   ```sh
   sudo install -m 0644 deploy/alzaman-website.service /etc/systemd/system/alzaman-website.service
   sudo systemctl daemon-reload
   sudo systemctl enable --now alzaman-website
   sudo systemctl status alzaman-website --no-pager
   ```

3. Add the supplied location to the website's existing Nginx server block. Use the host that serves the website over HTTPS if HTTP redirects to HTTPS.

   ```sh
   sudo install -m 0644 deploy/nginx-location.conf /etc/nginx/snippets/alzaman-website-location.conf
   ```

   Replace the website's existing catch-all location with this line inside that server block. Remove any more-specific locations that serve website files directly, including rules for `/index.html` or `/assets/`. Keep the site's domain and TLS configuration in place.

   ```nginx
   include /etc/nginx/snippets/alzaman-website-location.conf;
   ```

   Validate and reload Nginx.

   ```sh
   sudo nginx -t && sudo systemctl reload nginx
   ```

## Verify the launch

Test both the origin and the public hostname. Replace `your-domain.example` with the configured domain.

```sh
curl -I http://127.0.0.1:3080/
curl -I https://your-domain.example/
curl -I https://your-domain.example/assets/al-zaman-symbol.svg
```

Before the cutoff, all three requests should return **503** with `Cache-Control` including `no-store` and a `Retry-After` header. An ordinary browser visit should show two completed checks and three pending steps. At or after the cutoff, both the homepage and the SVG should return **200**. If the domain uses a CDN, bypass any pre-existing full-page cache for the site during the launch window and purge old cached responses before testing.

After deploying later code updates, run `npm test` and `sudo systemctl restart alzaman-website`. To inspect service logs, use `sudo journalctl -u alzaman-website -n 50 --no-pager`.
