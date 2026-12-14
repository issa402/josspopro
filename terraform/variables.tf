# Set pilot.tfvars inputs such as aws_region="us-east-1". An input with no default must be supplied.
variable "aws_region" {
  description = "AWS region for Lambda, storage, and the existing secret."
  type        = string
}

# Choose an unused bucket name in the AWS partition, for example one with a unique team suffix.
variable "report_bucket" {
  description = "Globally unique S3 bucket name to create."
  type        = string
}

# The ZenGuide code "US" selects results.us.securityeducation.com in Python.
variable "proofpoint_region" {
  description = "ZenGuide tenant region code."
  type        = string
  # contains() accepts "US" and rejects "us-east-1", which is an AWS region.
  validation {
    condition     = contains(["US", "EU", "AP", "CA", "IN"], var.proofpoint_region)
    error_message = "Use an uppercase ZenGuide region code: US, EU, AP, CA, or IN."
  }
}

# Example ARN: arn:aws:secretsmanager:us-east-1:123456789012:secret:example-AbCdEf. It is a locator.
variable "secret_arn" {
  description = "Full ARN of an existing Secrets Manager secret with a jwt field."
  type        = string
}

# Provide a key ARN here only if the existing secret uses a customer-managed KMS key.
variable "secret_kms_key_arn" {
  description = "Customer-managed key ARN for that secret, when applicable."
  type        = string
  # With null, Terraform adds no optional KMS decrypt statement for the secret's customer key.
  default = null
}

# For "Practice Campaign", Scheduler emits {"campaign_name":"Practice Campaign"}.
variable "campaign_name" {
  description = "Exact name of the approved pilot campaign in ZenGuide."
  type        = string
  # trimspace("   ") is empty, so a whitespace-only event name fails validation.
  validation {
    condition     = length(trimspace(var.campaign_name)) > 0
    error_message = "Enter a nonempty campaign name."
  }
}

# Build the ZIP first, for example output/pilot.zip, so Terraform can compute its content hash.
variable "lambda_zip" {
  description = "Path to the Python 3.12 x86_64 ZIP built before planning."
  type        = string
}

# The default proofpoint-pilot becomes several AWS names, including proofpoint-pilot-lambda.
variable "name" {
  description = "Name prefix for this pilot. Choose different names for separate stacks."
  type        = string
  default     = "proofpoint-pilot"
  # "proofpoint-pilot" matches the regex. can() makes an invalid name such as "pilot!" a failed validation.
  validation {
    condition     = can(regex("^[a-zA-Z0-9_-]{1,40}$", var.name))
    error_message = "Use 1–40 letters, digits, underscores, or hyphens."
  }
}

# false disables recurring runs while you verify a manual invocation.
variable "schedule_enabled" {
  description = "Enable recurring calls after the pilot is verified."
  type        = bool
  default     = false
}

# Use rate(1 day) for an interval, or a cron expression for a schedule at specific UTC times.
variable "schedule_expression" {
  description = "EventBridge Scheduler rate or cron expression."
  type        = string
  default     = "rate(1 day)"
}
