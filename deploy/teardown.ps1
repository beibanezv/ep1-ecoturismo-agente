$ErrorActionPreference = "Stop"
$region = "us-east-1"
$estado = Get-Content deploy\estado.json -Raw | ConvertFrom-Json

$confirm = Read-Host "Terminar instancia $($estado.instance_id) y borrar SG, bucket y parametro SSM? (s/n)"
if ($confirm -ne "s") { Write-Output "Cancelado"; exit 1 }

aws ec2 terminate-instances --instance-ids $estado.instance_id --region $region | Out-Null
aws ec2 wait instance-terminated --instance-ids $estado.instance_id --region $region
aws ec2 delete-security-group --group-id $estado.sg_id --region $region
aws s3 rm "s3://$($estado.bucket)" --recursive --region $region | Out-Null
aws s3api delete-bucket --bucket $estado.bucket --region $region
aws ssm delete-parameter --name /ecoturismo/prod/groq-api-key --region $region
Remove-Item deploy\estado.json
Write-Output "Recursos eliminados"
