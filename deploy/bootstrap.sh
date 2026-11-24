#!/bin/bash
# Bootstrap de la instancia EC2 (user-data). No usar set -x: la clave no debe imprimirse.
set -euo pipefail
exec > >(tee -a /var/log/ecoturismo-bootstrap.log) 2>&1

APP_DIR=/opt/ecoturismo
REGION=${AWS_REGION:-us-east-1}

# curl-minimal ya viene en AL2023; instalar curl genera conflicto de paquetes.
dnf install -y unzip nginx tar gzip
rm -rf /tmp/aws /tmp/awscliv2.zip
curl -sS https://awscli.amazonaws.com/awscli-exe-linux-x86_64.zip -o /tmp/awscliv2.zip
unzip -q /tmp/awscliv2.zip -d /tmp
/tmp/aws/install --update

curl -LsSf https://astral.sh/uv/install.sh | sh
export PATH="/root/.local/bin:$PATH"
uv python install 3.13

mkdir -p "$APP_DIR"
aws s3 cp "s3://${ECOTURISMO_BUCKET}/ecoturismo-app.zip" /tmp/ecoturismo-app.zip --region "$REGION"
unzip -oq /tmp/ecoturismo-app.zip -d "$APP_DIR"
rm -f /tmp/ecoturismo-app.zip /tmp/awscliv2.zip

# La clave sale de SSM directamente a .env; nunca se imprime.
KEY=$(aws ssm get-parameter --name /ecoturismo/prod/groq-api-key --with-decryption --query Parameter.Value --output text --region "$REGION")
printf 'GROQ_API_KEY=%s\nECOTURISMO_PUBLICO=true\nEMBEDDING_MODEL=sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2\n' "$KEY" > "$APP_DIR/.env"
unset KEY
chmod 600 "$APP_DIR/.env"

cd "$APP_DIR"
uv sync
uv run python -m ingestion.ingest

install -m 644 "$APP_DIR/deploy/ecoturismo.service" /etc/systemd/system/ecoturismo.service
install -m 644 "$APP_DIR/deploy/nginx.conf" /etc/nginx/conf.d/ecoturismo.conf
rm -f /etc/nginx/conf.d/default.conf

# AL2023 trae un server default en nginx.conf que gana a conf.d; se reemplaza.
cat > /etc/nginx/nginx.conf <<'EOF'
user nginx;
worker_processes auto;
error_log /var/log/nginx/error.log warn;
pid /run/nginx.pid;
events { worker_connections 1024; }
http {
    include /etc/nginx/mime.types;
    default_type application/octet-stream;
    sendfile on;
    keepalive_timeout 65;
    include /etc/nginx/conf.d/*.conf;
}
EOF
nginx -t
systemctl daemon-reload
systemctl enable --now ecoturismo
systemctl enable --now nginx
echo "bootstrap OK"
