# Despliegue de la Mesa de Viaje en AWS

Requiere AWS CLI y credenciales vigentes de VocLabs **en variables de entorno
de la sesión** (`AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`,
`AWS_SESSION_TOKEN`). Nunca poner credenciales ni claves en archivos.

## Desplegar

```powershell
.\deploy\launch.ps1
```

El script empaqueta el repo sin secretos, crea un bucket S3 privado, guarda la
clave de Groq en SSM SecureString, crea el security group y lanza una EC2
`t3.small` con Amazon Linux 2023. Imprime la URL pública y deja
`deploy/estado.json` con los IDs (no commitear).

## Verificar

```powershell
aws ssm send-command --instance-ids <id> --document-name AWS-RunShellScript `
  --parameters 'commands=["systemctl is-active ecoturismo nginx","stat -c %a /opt/ecoturismo/.env","curl -fsS http://127.0.0.1:8502/_stcore/health","tail -n 20 /var/log/ecoturismo-bootstrap.log"]'
Invoke-WebRequest http://<ip>/ -UseBasicParsing
```

Después probar en el navegador: Preparar itinerario, Ver fuentes, Reservar,
Consultar clima y chat. El modo determinista y los paneles de evaluación no
aparecen en la build pública.

## Apagar

```powershell
.\deploy\teardown.ps1
```

Borra instancia, SG, bucket y parámetro SSM.

## Límites

La URL es **HTTP**, no HTTPS: no hay dominio y CloudFront/ACM están denegados
en VocLabs. No exponer datos privados; la app es una demo con catálogo
simulado. Si la sesión AWS caduca, hay que pedir credenciales nuevas para
administrar o apagar los recursos.
