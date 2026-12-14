#!/bin/bash
# Runs ON the backend instance. Serves the built frontend with nginx and forwards /api to the backend on
# 127.0.0.1:8000, so the app is one address. Given a domain, it also gets a free Let's Encrypt certificate:
# the app on HTTPS 443, while HTTP 80 only answers certificate checks and redirects. Renewal runs twice a day.
# Usage: web.sh <docs-bucket> <region> [domain]   (the build is uploaded first to s3://<docs-bucket>/site/dist/)
set -euo pipefail
BUCKET="$1"
REGION="$2"
DOMAIN="${3:-}"
SITE=/usr/share/nginx/impactmesh
ACME=/var/www/acme
CERTBOT=/opt/certbot/bin/certbot
LIVE="/etc/letsencrypt/live/$DOMAIN"

dnf install -y nginx
mkdir -p "$SITE" "$ACME"
aws s3 sync "s3://$BUCKET/site/dist/" "$SITE/" --region "$REGION" --delete

# The app itself, included by the server blocks below.
cat > /etc/nginx/impactmesh-app.conf <<'CONF'
root /usr/share/nginx/impactmesh;
index index.html;
client_max_body_size 25m;
location /api/ {
  proxy_pass http://127.0.0.1:8000;
  proxy_http_version 1.1;
  proxy_set_header Host $host;
  proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
  proxy_set_header X-Forwarded-Proto $scheme;
  proxy_buffering off;
  proxy_read_timeout 300s;
}
location /assets/ { expires 30d; add_header Cache-Control "public, immutable"; }
location / { try_files $uri /index.html; add_header Cache-Control "no-cache"; }
CONF

write_nginx() {   # http: the app on port 80 | https: the app on 443, port 80 redirects
  {
    cat <<'CONF'
user nginx;
worker_processes auto;
error_log /var/log/nginx/error.log;
pid /run/nginx.pid;
events { worker_connections 1024; }
http {
  include /etc/nginx/mime.types;
  default_type application/octet-stream;
  sendfile on;
  server_tokens off;
  gzip on;
  gzip_types text/css application/javascript application/json image/svg+xml;
CONF
    if [ "$1" = https ]; then
      cat <<CONF
  server {
    listen 80 default_server;
    location /.well-known/acme-challenge/ { root $ACME; }
    location / { return 301 https://$DOMAIN\$request_uri; }
  }
  server {
    listen 443 ssl default_server;
    http2 on;
    server_name $DOMAIN;
    ssl_certificate $LIVE/fullchain.pem;
    ssl_certificate_key $LIVE/privkey.pem;
    ssl_protocols TLSv1.2 TLSv1.3;
    include /etc/nginx/impactmesh-app.conf;
  }
}
CONF
    else
      cat <<CONF
  server {
    listen 80 default_server;
    location /.well-known/acme-challenge/ { root $ACME; }
    include /etc/nginx/impactmesh-app.conf;
  }
}
CONF
    fi
  } > /etc/nginx/nginx.conf
  nginx -t
}

systemctl enable nginx
if [ -n "$DOMAIN" ]; then
  if [ ! -f "$LIVE/fullchain.pem" ]; then
    write_nginx http
    systemctl restart nginx
    [ -x "$CERTBOT" ] || { python3.12 -m venv /opt/certbot && /opt/certbot/bin/pip install --quiet --upgrade pip certbot; }
    "$CERTBOT" certonly --webroot -w "$ACME" -d "$DOMAIN" --non-interactive --agree-tos \
      --register-unsafely-without-email
  fi
  write_nginx https
  cat > /etc/systemd/system/certbot-renew.service <<UNIT
[Unit]
Description=Renew the Let's Encrypt certificate when it is due
[Service]
Type=oneshot
ExecStart=$CERTBOT renew --quiet --deploy-hook "systemctl reload nginx"
UNIT
  cat > /etc/systemd/system/certbot-renew.timer <<'UNIT'
[Unit]
Description=Check the Let's Encrypt certificate twice a day
[Timer]
OnCalendar=*-*-* 03,15:00:00
RandomizedDelaySec=1h
Persistent=true
[Install]
WantedBy=timers.target
UNIT
  systemctl daemon-reload
  systemctl enable --now certbot-renew.timer
else
  write_nginx http
fi
systemctl restart nginx

if [ -n "$DOMAIN" ]; then
  curl -fsS --resolve "$DOMAIN:443:127.0.0.1" "https://$DOMAIN/api/health" && echo " website ready: https://$DOMAIN"
else
  curl -fsS http://127.0.0.1/api/health && echo " website ready on port 80"
fi
