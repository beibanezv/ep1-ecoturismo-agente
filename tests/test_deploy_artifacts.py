from pathlib import Path

BOOTSTRAP = Path(__file__).resolve().parents[1] / "deploy" / "bootstrap.sh"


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
