$ErrorActionPreference = "Stop"
$region = "us-east-1"
$vpc = "vpc-07ba9bd007f9d8c33"
$ami = "ami-004d1eaf8eaa0107d"
$sufijo = [guid]::NewGuid().ToString("N").Substring(0, 8)
$bucket = "ecoturismo-demo-$sufijo"

# La clave se lee del .env local y nunca se imprime.
$linea = Get-Content .env | Where-Object { $_ -match '^GROQ_API_KEY=(.+)$' }
if (-not $linea) { throw "GROQ_API_KEY no encontrada en .env" }
$clave = $linea -replace '^GROQ_API_KEY=', ''

& .\.venv\Scripts\python.exe deploy\pack.py

aws s3api create-bucket --bucket $bucket --region $region | Out-Null
aws s3api put-bucket-encryption --bucket $bucket --server-side-encryption-configuration '{"Rules":[{"ApplyServerSideEncryptionByDefault":{"SSEAlgorithm":"AES256"}}]}' | Out-Null
aws s3api put-public-access-block --bucket $bucket --public-access-block-configuration BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true | Out-Null
aws s3 cp deploy\app.zip "s3://$bucket/ecoturismo-app.zip" --region $region | Out-Null
aws ssm put-parameter --name /ecoturismo/prod/groq-api-key --value $clave --type SecureString --overwrite --region $region | Out-Null
Remove-Variable clave

$sg = aws ec2 create-security-group --group-name "ecoturismo-$sufijo" --description "Mesa de Viaje demo" --vpc-id $vpc --region $region --query GroupId --output text
aws ec2 authorize-security-group-ingress --group-id $sg --protocol tcp --port 80 --cidr 0.0.0.0/0 --region $region | Out-Null

$bootstrap = Get-Content deploy\bootstrap.sh -Raw
$userData = "#!/bin/bash`nexport ECOTURISMO_BUCKET=$bucket`nexport AWS_REGION=$region`n$bootstrap"
$b64 = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($userData))

$id = aws ec2 run-instances `
    --image-id $ami --instance-type t3.small `
    --security-group-ids $sg `
    --iam-instance-profile Name=LabInstanceProfile `
    --block-device-mappings '[{"DeviceName":"/dev/xvda","Ebs":{"VolumeSize":20,"VolumeType":"gp3","Encrypted":true,"DeleteOnTermination":true}}]' `
    --metadata-options '{"HttpTokens":"required","HttpPutResponseHopLimit":1}' `
    --user-data $b64 `
    --tag-specifications 'ResourceType=instance,Tags=[{Key=Name,Value=ecoturismo-demo}]' `
    --region $region --query 'Instances[0].InstanceId' --output text
aws ec2 wait instance-running --instance-ids $id --region $region
$ip = aws ec2 describe-instances --instance-ids $id --region $region --query 'Reservations[0].Instances[0].PublicIpAddress' --output text

@{ instance_id = $id; sg_id = $sg; bucket = $bucket; public_ip = $ip } | ConvertTo-Json | Set-Content deploy\estado.json
Write-Output "URL: http://$ip"
