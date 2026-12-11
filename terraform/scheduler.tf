# Use a dedicated group so role trust can identify this pilot's Scheduler source.
resource "aws_scheduler_schedule_group" "report" {
  name = var.name
}

# Scheduler uses its own IAM role to invoke Lambda. Lambda uses a separate role to run Python.
resource "aws_iam_role" "scheduler" {
  name = "${var.name}-scheduler"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Action    = "sts:AssumeRole"
      Principal = { Service = "scheduler.amazonaws.com" }
      # Require both our account and our schedule group when Scheduler assumes this role.
      Condition = {
        StringEquals = { "aws:SourceAccount" = data.aws_caller_identity.current.account_id }
        ArnEquals    = { "aws:SourceArn" = aws_scheduler_schedule_group.report.arn }
      }
    }]
  })
}

# The Scheduler role needs one action on one Lambda function.
resource "aws_iam_role_policy" "scheduler" {
  role = aws_iam_role.scheduler.id
  name = "invoke-report"
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect   = "Allow"
      Action   = "lambda:InvokeFunction"
      Resource = aws_lambda_function.report.arn
    }]
  })
}

# Terraform creates the schedule in a disabled state unless the operator opts in.
resource "aws_scheduler_schedule" "report" {
  name       = var.name
  group_name = aws_scheduler_schedule_group.report.name
  # Convert the Boolean setting to the state string AWS expects. Cron expressions use UTC below.
  state                        = var.schedule_enabled ? "ENABLED" : "DISABLED"
  schedule_expression          = var.schedule_expression
  schedule_expression_timezone = "UTC"

  # Turn off the optional delay window so Scheduler uses the configured cadence.
  flexible_time_window {
    mode = "OFF"
  }

  # This is the function to invoke and the role that authorizes the invocation.
  target {
    arn      = aws_lambda_function.report.arn
    role_arn = aws_iam_role.scheduler.arn
    # The handler reads campaign_name from the event. jsonencode() builds that JSON payload.
    input = jsonencode({ campaign_name = var.campaign_name })
    # Set the retry budget for Scheduler delivery. Lambda execution retries are handled separately.
    retry_policy {
      maximum_event_age_in_seconds = 900
      maximum_retry_attempts       = 2
    }
  }

  # Wait for the invoke policy and storage protections before creating or updating the schedule.
  depends_on = [
    aws_iam_role_policy.scheduler,
    aws_s3_bucket_public_access_block.reports,
    aws_s3_bucket_ownership_controls.reports,
    aws_s3_bucket_server_side_encryption_configuration.reports,
    aws_s3_bucket_policy.tls
  ]
}
