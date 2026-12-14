# A group such as proofpoint-pilot gives the Scheduler trust policy a specific source ARN to check.
resource "aws_scheduler_schedule_group" "report" {
  name = var.name
}

# Scheduler's role calls Lambda. Lambda's separate role can read the approved secret.
resource "aws_iam_role" "scheduler" {
  name = "${var.name}-scheduler"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Action    = "sts:AssumeRole"
      Principal = { Service = "scheduler.amazonaws.com" }
      # For example, trust only account 123456789012 and the schedule group ARN from that account.
      Condition = {
        StringEquals = { "aws:SourceAccount" = data.aws_caller_identity.current.account_id }
        ArnEquals    = { "aws:SourceArn" = aws_scheduler_schedule_group.report.arn }
      }
    }]
  })
}

# lambda:InvokeFunction is scoped to the one report Lambda ARN, for example the pilot function.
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

# schedule_enabled=false keeps the deployed schedule cold while you run a manual test.
resource "aws_scheduler_schedule" "report" {
  name       = var.name
  group_name = aws_scheduler_schedule_group.report.name
  # The Boolean false becomes AWS's "DISABLED" string. Cron expressions here are evaluated in UTC.
  state                        = var.schedule_enabled ? "ENABLED" : "DISABLED"
  schedule_expression          = var.schedule_expression
  schedule_expression_timezone = "UTC"

  # OFF means the schedule has no optional flexible window, such as a 15-minute delay range.
  flexible_time_window {
    mode = "OFF"
  }

  # At tick time, Scheduler assumes role_arn and uses it to invoke the Lambda ARN.
  target {
    arn      = aws_lambda_function.report.arn
    role_arn = aws_iam_role.scheduler.arn
    # Example Lambda event: {"campaign_name":"Practice Campaign"}. jsonencode() produces its JSON text.
    input = jsonencode({ campaign_name = var.campaign_name })
    # Scheduler can retry a delivery twice for up to 900 seconds. Lambda execution has separate retry behavior.
    retry_policy {
      maximum_event_age_in_seconds = 900
      maximum_retry_attempts       = 2
    }
  }

  # Wait for dependencies such as private S3 access and the Scheduler invoke policy before scheduling runs.
  depends_on = [
    aws_iam_role_policy.scheduler,
    aws_s3_bucket_public_access_block.reports,
    aws_s3_bucket_ownership_controls.reports,
    aws_s3_bucket_server_side_encryption_configuration.reports,
    aws_s3_bucket_policy.tls
  ]
}
