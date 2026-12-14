# Terraform loads versions.tf, variables.tf, and the other .tf files together as one module.
terraform {
  # Terraform 1.7 introduced mock providers, which this module's plan tests use.
  required_version = ">= 1.7, < 2.0"
  # The provider declaration tells Terraform to download hashicorp/aws to manage AWS resources.
  required_providers {
    aws = {
      source = "hashicorp/aws"
      # The version range accepts 6.x updates. The lockfile records the exact release selected.
      version = "~> 6.0"
    }
  }
}

# For example, aws_region="us-east-1" is separate from proofpoint_region="EU".
provider "aws" {
  region = var.aws_region
}

# The AWS commercial partition supplies aws for ARNs and amazonaws.com for service endpoints.
data "aws_partition" "current" {}
# The caller identity identifies the logged-in account, such as the fake test account 123456789012.
data "aws_caller_identity" "current" {}

# Share the object ARN pattern, for example arn:aws:s3:::example-reports/proofpoint-reports/*.
locals {
  report_objects = "${aws_s3_bucket.reports.arn}/proofpoint-reports/*"
}
