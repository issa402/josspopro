# Use this name to find the function or invoke it manually for a smoke test.
output "function_name" {
  value = aws_lambda_function.report.function_name
}

# All workbooks are written beneath this S3 prefix. Each run supplies its own object key.
output "report_location" {
  value = "s3://${aws_s3_bucket.reports.bucket}/proofpoint-reports/"
}

# Use this name to find execution logs in CloudWatch.
output "log_group_name" {
  value = aws_cloudwatch_log_group.report.name
}
