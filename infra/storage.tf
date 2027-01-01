# Files that stay between two uses of Cairin: the container image and a copy of the index.
# They cost a few cents a month. Everything that is billed by the hour is in infra/app.

data "aws_caller_identity" "current" {}

resource "aws_ecr_repository" "api" {
  name         = "cairin-api"
  force_delete = true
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

resource "aws_s3_bucket" "index" {
  bucket = "cairin-index-${data.aws_caller_identity.current.account_id}"
}

resource "aws_s3_bucket_public_access_block" "index" {
  bucket                  = aws_s3_bucket.index.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

# The README explains how to create this file from the local database.
resource "aws_s3_object" "index" {
  bucket      = aws_s3_bucket.index.id
  key         = "cairin.dump"
  source      = "${path.module}/../data/cairin.dump"
  source_hash = filemd5("${path.module}/../data/cairin.dump")
}

output "image_repository" {
  description = "Repository that receives the backend image."
  value       = aws_ecr_repository.api.repository_url
}
