# Al Zaman International Trading

Nginx serves the HTML, CSS, fonts, and images directly on Ubuntu. The VPS needs Nginx and a synchronized system clock. There is no production build, Node process, or timed deployment job.

The **one-time launch** is **1 December 2026 at 10:22 PM Dubai time (18:22 UTC)**. Until that instant, Nginx returns the five-step holding page with HTTP 503 for the homepage and website files, including direct asset requests. It sends `Cache-Control: no-store` and a `Retry-After` header with the launch date. Open tabs recheck every five seconds. At the cutoff, new requests immediately receive the normal website, including its animated logo opening.

## Set up the Ubuntu VPS

1. Put the repository at `/var/www/alzaman-website`. The Nginx worker (normally `www-data`) needs read access to `dist/` and `holding.html`. Run the following in the project root.

   ```sh
   cd /var/www/alzaman-website
   timedatectl status
   sudo install -m 0644 deploy/nginx-launch-map.conf /etc/nginx/conf.d/alzaman-launch-map.conf
   sudo install -m 0644 deploy/nginx-location.conf /etc/nginx/snippets/alzaman-website-location.conf
   ```

2. In the site's existing domain or HTTPS `server { ... }` block, replace the previous website `location /` or Node proxy with the include below. Website routes, including `/index.html` and `/assets/`, must go through this location. Remove any competing website-file locations that would take precedence. Preserve your domain, TLS, and certificate-renewal settings.

   ```nginx
   include /etc/nginx/snippets/alzaman-website-location.conf;
   ```

   Ubuntu's standard Nginx configuration loads `/etc/nginx/conf.d/*.conf` and `/etc/nginx/mime.types` in the `http` block. With a custom configuration, include the launch map and MIME table there once. Set the site's document root to `dist/` if you also declare a root elsewhere. Keep the repository root outside the public document tree.

3. Validate the configuration before reloading the running server.

   ```sh
   sudo nginx -t && sudo systemctl reload nginx
   ```

4. Check both the homepage and a real asset. Substitute your actual domain.

   ```sh
   curl -I https://your-domain.example/
   curl -I https://your-domain.example/assets/al-zaman-symbol.svg
   ```

   Both should return **503** before launch and **200** afterward. The SVG should then have content type `image/svg+xml`. If you previously installed the separate Node service, you can stop it after verifying Nginx serves the site directly. If your domain already has a CDN caching the site, clear previously cached pages and assets and have the CDN respect the origin cache headers during launch.

## Optional development checks

The Nginx integration test starts a temporary local server and simulates times on both sides of the cutoff. Run it on Ubuntu with Python 3 and Nginx installed.

```sh
python3 test/nginx_launch.py
```

For an optional local Node preview, `npm test` and `npm start` use Node.js 18+ and the standard library. The preview listens at `http://127.0.0.1:3080/`. Opening `dist/index.html` by itself previews the finished design without the HTTP launch check.
