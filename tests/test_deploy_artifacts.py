from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
BOOTSTRAP = RAIZ / "deploy" / "bootstrap.sh"
NGINX = RAIZ / "deploy" / "nginx.conf"


def test_bootstrap_no_instala_curl_por_conflicto_con_curl_minimal():
    contenido = BOOTSTRAP.read_text(encoding="utf-8")
    assert "dnf install -y curl" not in contenido


def test_bootstrap_limpia_descarga_previa_de_awscli():
    contenido = BOOTSTRAP.read_text(encoding="utf-8")
    assert "rm -rf /tmp/aws /tmp/awscliv2.zip" in contenido


def test_bootstrap_descomprime_sin_preguntar():
    contenido = BOOTSTRAP.read_text(encoding="utf-8")
    assert "unzip -oq /tmp/ecoturismo-app.zip" in contenido


def test_bootstrap_reemplaza_nginx_conf_default():
    contenido = BOOTSTRAP.read_text(encoding="utf-8")
    assert "cat > /etc/nginx/nginx.conf <<'EOF'" in contenido


def test_nginx_no_limita_assets_estaticos():
    contenido = NGINX.read_text(encoding="utf-8")
    assert "map $uri $ecoturismo_limite" in contenido
    assert '~^/static/ "";' in contenido
    assert "limit_req_zone $ecoturismo_limite" in contenido
