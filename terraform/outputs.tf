output "function_name" {
  value = aws_lambda_function.report.function_name
}

output "report_location" {
  value = "s3://${aws_s3_bucket.reports.bucket}/proofpoint-reports/"
}

output "log_group_name" {
  value = aws_cloudwatch_log_group.report.name
}
