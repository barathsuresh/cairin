# AWS resources of Cairin. The account is shared with another project, so every
# resource has a name that starts with "cairin" and the tag project=cairin.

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

variable "alert_email" {
  description = "Address that receives the cost alerts. Set it in terraform.tfvars, which is not in git."
  type        = string
}

variable "monthly_limit_usd" {
  description = "Monthly cost of Cairin, in US dollars, that the alerts refer to."
  type        = number
  default     = 5
}

# Lets AWS separate costs by the project tag. This is one setting for the whole account.
resource "aws_ce_cost_allocation_tag" "project" {
  tag_key = "project"
  status  = "Active"
}

# Sends an email, but does not stop anything. It counts only resources with the project tag.
resource "aws_budgets_budget" "monthly" {
  name         = "cairin-monthly"
  budget_type  = "COST"
  time_unit    = "MONTHLY"
  limit_amount = var.monthly_limit_usd
  limit_unit   = "USD"

  cost_filter {
    name   = "TagKeyValue"
    values = ["user:project$cairin"]
  }

  # Free credits would otherwise hide the cost until they are used up.
  cost_types {
    include_credit = false
    include_refund = false
  }

  notification {
    notification_type          = "ACTUAL"
    comparison_operator        = "GREATER_THAN"
    threshold                  = 80
    threshold_type             = "PERCENTAGE"
    subscriber_email_addresses = [var.alert_email]
  }

  notification {
    notification_type          = "FORECASTED"
    comparison_operator        = "GREATER_THAN"
    threshold                  = 100
    threshold_type             = "PERCENTAGE"
    subscriber_email_addresses = [var.alert_email]
  }
}
