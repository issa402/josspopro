# The operator sets these inputs in pilot.tfvars. Values without defaults are required.
variable "aws_region" {
  description = "AWS region for Lambda, storage, and the existing secret."
  type        = string
}

# S3 bucket names must be globally unique within the AWS partition.
variable "report_bucket" {
  description = "Globally unique S3 bucket name to create."
  type        = string
}

# Python uses this code to choose the regional ZenGuide API host.
variable "proofpoint_region" {
  description = "ZenGuide tenant region code."
  type        = string
  # contains() checks whether the input matches one of the accepted codes.
  validation {
    condition     = contains(["US", "EU", "AP", "CA", "IN"], var.proofpoint_region)
    error_message = "Use an uppercase ZenGuide region code: US, EU, AP, CA, or IN."
  }
}

# Use the existing secret's ARN, which is its AWS resource identifier. The JWT stays in the secret.
variable "secret_arn" {
  description = "Full ARN of an existing Secrets Manager secret with a jwt field."
  type        = string
}

# Supply this only when the existing secret uses a customer-managed key.
variable "secret_kms_key_arn" {
  description = "Customer-managed key ARN for that secret, when applicable."
  type        = string
  # null omits the optional KMS decrypt permission from the Lambda role.
  default = null
}

# The scheduled event passes this name to Python as campaign_name.
variable "campaign_name" {
  description = "Exact name of the approved pilot campaign in ZenGuide."
  type        = string
  # trimspace() removes whitespace before checking that at least one character remains.
  validation {
    condition     = length(trimspace(var.campaign_name)) > 0
    error_message = "Enter a nonempty campaign name."
  }
}

# Build the ZIP before Terraform plans so it can read and hash the file.
variable "lambda_zip" {
  description = "Path to the Python 3.12 x86_64 ZIP built before planning."
  type        = string
}

# Several AWS resource names derive from this common prefix.
variable "name" {
  description = "Name prefix for this pilot. Choose different names for separate stacks."
  type        = string
  default     = "proofpoint-pilot"
  # The regular expression checks the whole string. can() turns a mismatch into false.
  validation {
    condition     = can(regex("^[a-zA-Z0-9_-]{1,40}$", var.name))
    error_message = "Use 1–40 letters, digits, underscores, or hyphens."
  }
}

# Keep the first deployment manual until an approved test run succeeds.
variable "schedule_enabled" {
  description = "Enable recurring calls after the pilot is verified."
  type        = bool
  default     = false
}

# A rate sets the interval between scheduled invocations. A cron expression sets specific times.
variable "schedule_expression" {
  description = "EventBridge Scheduler rate or cron expression."
  type        = string
  default     = "rate(1 day)"
}
