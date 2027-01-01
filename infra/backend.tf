# The backend: a container on AWS Lambda that copies the search index from S3 when it
# starts, and writes answers with Amazon Bedrock. Nothing runs while nobody asks.

variable "image_digest" {
  description = "Digest (sha256:...) of the backend image in the ECR repository."
  type        = string
}

data "aws_caller_identity" "current" {}
data "aws_region" "current" {}

locals {
  account_id = data.aws_caller_identity.current.account_id
  region     = data.aws_region.current.region
  index_dir  = "${path.module}/../data/indexes"
}

# --- Search index ---

resource "aws_s3_bucket" "index" {
  bucket = "cairin-index-${local.account_id}"
}

resource "aws_s3_bucket_public_access_block" "index" {
  bucket                  = aws_s3_bucket.index.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

# Uploads the local index. Stop all local Cairin programs first, so that no file changes
# during the upload. A file is uploaded again only if its content has changed.
resource "aws_s3_object" "index" {
  for_each    = setunion(fileset(local.index_dir, "lexical.db"), fileset(local.index_dir, "chroma/**"))
  bucket      = aws_s3_bucket.index.id
  key         = each.value
  source      = "${local.index_dir}/${each.value}"
  source_hash = filemd5("${local.index_dir}/${each.value}")
}

# --- Container image ---

resource "aws_ecr_repository" "api" {
  name                 = "cairin-api"
  image_tag_mutability = "MUTABLE"
}

# Stored images cost money, so only the two newest are kept.
resource "aws_ecr_lifecycle_policy" "api" {
  repository = aws_ecr_repository.api.name
  policy = jsonencode({
    rules = [{
      rulePriority = 1
      selection    = { tagStatus = "any", countType = "imageCountMoreThan", countNumber = 2 }
      action       = { type = "expire" }
    }]
  })
}

# --- Permissions of the function ---

resource "aws_iam_role" "api" {
  name = "cairin-api"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Action    = "sts:AssumeRole"
      Principal = { Service = "lambda.amazonaws.com" }
    }]
  })
}

resource "aws_iam_role_policy" "api" {
  name = "cairin-api"
  role = aws_iam_role.api.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid      = "ReadIndex"
        Effect   = "Allow"
        Action   = ["s3:GetObject", "s3:ListBucket"]
        Resource = [aws_s3_bucket.index.arn, "${aws_s3_bucket.index.arn}/*"]
      },
      {
        Sid      = "WriteLogs"
        Effect   = "Allow"
        Action   = ["logs:CreateLogStream", "logs:PutLogEvents"]
        Resource = "${aws_cloudwatch_log_group.api.arn}:*"
      },
      {
        Sid      = "AskModel"
        Effect   = "Allow"
        Action   = "bedrock-mantle:CreateInference"
        Resource = "arn:aws:bedrock-mantle:${local.region}:${local.account_id}:project/*"
      },
      {
        Sid       = "UseShortTermKeys"
        Effect    = "Allow"
        Action    = "bedrock-mantle:CallWithBearerToken"
        Resource  = "*"
        Condition = { StringEquals = { "bedrock-mantle:bearerTokenType" = "SHORT_TERM" } }
      },
    ]
  })
}

# --- Function ---

resource "aws_cloudwatch_log_group" "api" {
  name              = "/aws/lambda/cairin-api"
  retention_in_days = 14
}

resource "aws_lambda_function" "api" {
  function_name = "cairin-api"
  role          = aws_iam_role.api.arn
  package_type  = "Image"
  image_uri     = "${aws_ecr_repository.api.repository_url}@${var.image_digest}"
  architectures = ["arm64"]
  timeout       = 120

  # The memory also decides the number of processors. Change OMP_NUM_THREADS with it.
  memory_size = 4096
  ephemeral_storage {
    size = 3072
  }

  image_config {
    command = ["python", "-m", "cairin.aws"]
  }

  environment {
    variables = {
      # Settings of the web adapter. The start takes longer than the 10 seconds that
      # Lambda allows for it, so the first request waits for the rest of it.
      AWS_LWA_PORT                 = "8000"
      AWS_LWA_READINESS_CHECK_PATH = "/health"
      AWS_LWA_ASYNC_INIT           = "true"

      OMP_NUM_THREADS             = "3"
      CAIRIN_INDEX_BUCKET         = aws_s3_bucket.index.id
      CAIRIN_FINAL_TOP_K          = "12"
      CAIRIN_LLM_BASE_URL         = "https://bedrock-mantle.${local.region}.api.aws/openai/v1"
      CAIRIN_LLM_MODEL            = "google.gemma-4-31b"
      CAIRIN_LLM_REASONING_EFFORT = "none"
    }
  }

  # The function needs its permissions and the complete index when it starts.
  depends_on = [aws_iam_role_policy.api, aws_s3_object.index]
}

# Only identities of this AWS account can call the address, until the login exists.
resource "aws_lambda_function_url" "api" {
  function_name      = aws_lambda_function.api.function_name
  authorization_type = "AWS_IAM"
}

output "api_url" {
  description = "Address of the backend."
  value       = aws_lambda_function_url.api.function_url
}

output "image_repository" {
  description = "Repository that receives the backend image."
  value       = aws_ecr_repository.api.repository_url
}
