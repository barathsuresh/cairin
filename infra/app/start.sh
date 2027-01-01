#!/bin/bash
# Runs once when a server is created: loads the index if the database is empty, and starts the API.
# Terraform fills in the lower-case names in braces. Do not add `set -x`: it would log the password.
set -euo pipefail

dnf install -y docker
systemctl enable --now docker

# The container reads the password from this file, which only root can open.
umask 077
password=$(aws secretsmanager get-secret-value --region ${region} --secret-id '${db_secret}' \
  --query SecretString --output text | python3 -c 'import json, sys; print(json.load(sys.stdin)["password"])')
cat > /etc/cairin.env <<SETTINGS
PGPASSWORD=$password
CAIRIN_DATABASE_URL=postgresql://cairin@${db_host}/cairin?sslmode=require
AWS_REGION=${region}
OMP_NUM_THREADS=4
CAIRIN_FINAL_TOP_K=${final_top_k}
CAIRIN_LLM_BASE_URL=${bedrock_url}
CAIRIN_LLM_MODEL=${answer_model}
CAIRIN_LLM_REASONING_EFFORT=none
CAIRIN_LLM_RETRY_AFTER=15
SETTINGS

postgres() {
  # Runs a PostgreSQL client program against the database.
  docker run --rm -i --env-file /etc/cairin.env -e PGHOST=${db_host} -e PGUSER=cairin \
    -e PGDATABASE=cairin -e PGSSLMODE=require -e PGOPTIONS='-c maintenance_work_mem=512MB' \
    public.ecr.aws/docker/library/postgres:17 "$@"
}

# One transaction: after an interruption, the database is still empty and the next server repeats it.
if [ "$(postgres psql -Atc "SELECT to_regclass('index_info') IS NULL")" = t ]; then
  aws s3 cp --no-progress '${index}' - \
    | postgres pg_restore --no-owner --no-acl --single-transaction --dbname cairin
  postgres psql -c 'ANALYZE'
fi

aws ecr get-login-password --region ${region} \
  | docker login --username AWS --password-stdin ${registry}
docker run -d --name cairin-api --restart always --network host --env-file /etc/cairin.env \
  --log-driver awslogs --log-opt awslogs-region=${region} --log-opt awslogs-group=${log_group} \
  ${image} python -m cairin.aws
