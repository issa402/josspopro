# Use the output name, for example proofpoint-pilot, to locate the Lambda function for a smoke test.
output "function_name" {
  value = aws_lambda_function.report.function_name
}

# For example, s3://example-reports/proofpoint-reports/ is the shared prefix before each run's filename.
output "report_location" {
  value = "s3://${aws_s3_bucket.reports.bucket}/proofpoint-reports/"
}

# Look for a CloudWatch group such as /aws/lambda/proofpoint-pilot.
output "log_group_name" {
  value = aws_cloudwatch_log_group.report.name
}
