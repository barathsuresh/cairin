# The running application. Create it to use Cairin, and destroy it afterwards, because most
# of it is billed for every hour that it exists.
#
#   Browser -> CloudFront -> S3 (chat page)
#                         -> load balancer -> 1 to 3 servers -> PostgreSQL, Amazon Bedrock

terraform {
  required_version = ">= 1.10"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 6.0"
    }
  }
}

provider "aws" {
  region = "us-east-1"
  default_tags {
    tags = { project = "cairin" }
  }
}

variable "image_digest" {
  description = "Digest (sha256:...) of the backend image in the ECR repository."
  type        = string
}

data "aws_caller_identity" "current" {}
data "aws_region" "current" {}

locals {
  account_id   = data.aws_caller_identity.current.account_id
  region       = data.aws_region.current.region
  registry     = "${local.account_id}.dkr.ecr.${local.region}.amazonaws.com"
  index_bucket = "cairin-index-${local.account_id}"
}
