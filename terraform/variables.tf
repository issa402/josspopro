variable "aws_region" {
  description = "AWS region for Lambda, storage, and the existing secret."
  type        = string
}

variable "report_bucket" {
  description = "Globally unique S3 bucket name to create."
  type        = string
}

variable "proofpoint_region" {
  description = "ZenGuide tenant region code."
  type        = string
  validation {
    condition     = contains(["US", "EU", "AP", "CA", "IN"], var.proofpoint_region)
    error_message = "Use an uppercase ZenGuide region code: US, EU, AP, CA, or IN."
  }
}

variable "secret_arn" {
  description = "Full ARN of an existing Secrets Manager secret with a jwt field."
  type        = string
}

variable "secret_kms_key_arn" {
  description = "Customer-managed key ARN for that secret, when applicable."
  type        = string
  default     = null
}

variable "campaign_name" {
  description = "Exact name of the approved pilot campaign in ZenGuide."
  type        = string
  validation {
    condition     = length(trimspace(var.campaign_name)) > 0
    error_message = "Enter a nonempty campaign name."
  }
}

variable "lambda_zip" {
  description = "Path to the Python 3.12 x86_64 ZIP built before planning."
  type        = string
}

variable "name" {
  description = "Name prefix for this pilot. Choose different names for separate stacks."
  type        = string
  default     = "proofpoint-pilot"
  validation {
    condition     = can(regex("^[a-zA-Z0-9_-]{1,40}$", var.name))
    error_message = "Use 1–40 letters, digits, underscores, or hyphens."
  }
}

variable "schedule_enabled" {
  description = "Enable recurring calls after the pilot is verified."
  type        = bool
  default     = false
}

variable "schedule_expression" {
  description = "EventBridge Scheduler rate or cron expression."
  type        = string
  default     = "rate(1 day)"
}
