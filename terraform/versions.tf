# Terraform treats every .tf file here as part of the same module.
terraform {
  # The minimum CLI version supports the mock provider used in tests.
  required_version = ">= 1.7, < 2.0"
  # This declares which plugin Terraform should download to talk to AWS.
  required_providers {
    aws = {
      source = "hashicorp/aws"
      # Accept version 6 updates. The lockfile records the exact selected release.
      version = "~> 6.0"
    }
  }
}

# The AWS deployment region can differ from the ZenGuide tenant region.
provider "aws" {
  region = var.aws_region
}

# Data blocks read facts. The partition supplies the ARN prefix and DNS suffix.
data "aws_partition" "current" {}
# This lookup identifies the account behind the current AWS credentials.
data "aws_caller_identity" "current" {}

# An object ARN identifies a file in a bucket. Two Lambda policy statements share this pattern.
locals {
  report_objects = "${aws_s3_bucket.reports.arn}/proofpoint-reports/*"
}
