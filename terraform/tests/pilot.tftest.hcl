# Return fake AWS data, such as partition "aws", so the plan tests do not contact a real account.
mock_provider "aws" {
  mock_data "aws_partition" {
    defaults = { partition = "aws", dns_suffix = "amazonaws.com" }
  }
  # 123456789012 matches the account section in the synthetic Secrets Manager ARN below.
  mock_data "aws_caller_identity" {
    defaults = { account_id = "123456789012" }
  }
}

# Both runs default to campaign_name="Practice Campaign". A run may override its own inputs.
variables {
  aws_region        = "us-east-1"
  report_bucket     = "example-proofpoint-pilot-reports"
  proofpoint_region = "US"
  secret_arn        = "arn:aws:secretsmanager:us-east-1:123456789012:secret:example-AbCdEf"
  campaign_name     = "Practice Campaign"
  lambda_zip        = "../requirements.txt" # Mock plan only needs a file it can hash.
}

# Plan defaults, then check properties such as schedule state and S3 public-access guards.
run "pilot_is_private_and_schedule_is_disabled" {
  command = plan

  assert {
    condition     = aws_scheduler_schedule.report.state == "DISABLED"
    error_message = "Scheduling must be opt-in."
  }

  # && requires every check to pass, so one disabled public-access guard fails the assertion.
  assert {
    condition     = aws_s3_bucket_public_access_block.reports.block_public_policy && aws_s3_bucket_public_access_block.reports.restrict_public_buckets && aws_s3_bucket_public_access_block.reports.ignore_public_acls && aws_s3_bucket_public_access_block.reports.block_public_acls
    error_message = "All four S3 Block Public Access controls must be set."
  }

  # Verify aws_handler.lambda_handler and pass the exact secret ARN as PROOFPOINT_SECRET_ID.
  assert {
    condition     = aws_lambda_function.report.handler == "aws_handler.lambda_handler" && aws_lambda_function.report.environment[0].variables["PROOFPOINT_SECRET_ID"] == var.secret_arn
    error_message = "Lambda must run the repository handler and receive the secret reference."
  }

  # jsondecode() reads event JSON back into an object so campaign_name can be checked.
  assert {
    condition     = jsondecode(aws_scheduler_schedule.report.target[0].input).campaign_name == var.campaign_name
    error_message = "Scheduler must use the handler's campaign_name input."
  }

  # For the test bucket, require sse_algorithm="aws:kms" and bucket_key_enabled=false.
  assert {
    condition = alltrue([
      for rule in aws_s3_bucket_server_side_encryption_configuration.reports.rule :
      alltrue([for settings in rule.apply_server_side_encryption_by_default : settings.sse_algorithm == "aws:kms"]) && !rule.bucket_key_enabled
    ])
    error_message = "S3 must default to SSE-KMS with object-level encryption context."
  }
}

# A second plan sets schedule_enabled=true and must produce state="ENABLED".
run "operator_can_enable_schedule" {
  command = plan

  variables {
    schedule_enabled = true
  }

  assert {
    condition     = aws_scheduler_schedule.report.state == "ENABLED"
    error_message = "An explicit opt-in should enable the schedule."
  }
}
