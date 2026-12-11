# Create the CloudWatch log group up front so Lambda only needs log-write permissions for CloudWatch.
resource "aws_cloudwatch_log_group" "report" {
  name              = "/aws/lambda/${var.name}"
  retention_in_days = 30
}

# The trust policy answers who may assume this role and receive temporary credentials.
resource "aws_iam_role" "lambda" {
  name = "${var.name}-lambda"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Action    = "sts:AssumeRole"
      Principal = { Service = "lambda.amazonaws.com" }
    }]
  })
}

# This policy answers what Lambda can do after assuming the role above.
resource "aws_iam_role_policy" "lambda" {
  role = aws_iam_role.lambda.id
  name = "reporting"
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = concat([
      # Permit log writes only in streams belonging to this function's log group.
      {
        Effect   = "Allow"
        Action   = ["logs:CreateLogStream", "logs:PutLogEvents"]
        Resource = "${aws_cloudwatch_log_group.report.arn}:*"
      },
      # The handler retrieves the JWT from this one existing Secrets Manager secret.
      {
        Effect   = "Allow"
        Action   = "secretsmanager:GetSecretValue"
        Resource = var.secret_arn
      },
      # PutObject writes reports under the approved prefix. The role gains no report reader access here.
      {
        Effect   = "Allow"
        Action   = "s3:PutObject"
        Resource = local.report_objects
      },
      # Allow S3 to use the report key for encrypted uploads under that prefix.
      {
        Effect   = "Allow"
        Action   = ["kms:GenerateDataKey", "kms:Decrypt"]
        Resource = aws_kms_key.reports.arn
        # These conditions require calls through regional S3 for report objects.
        Condition = {
          StringEquals = { "kms:ViaService" = "s3.${var.aws_region}.${data.aws_partition.current.dns_suffix}" }
          StringLike   = { "kms:EncryptionContext:aws:s3:arn" = local.report_objects }
        }
      }
      ], var.secret_kms_key_arn == null ? [] : [{
        # When the secret has its own customer key, allow decrypt through Secrets Manager.
        Effect   = "Allow"
        Action   = "kms:Decrypt"
        Resource = var.secret_kms_key_arn
        Condition = {
          StringEquals = {
            "kms:ViaService"                  = "secretsmanager.${var.aws_region}.${data.aws_partition.current.dns_suffix}"
            "kms:EncryptionContext:SecretARN" = var.secret_arn
          }
        }
    }])
  })
}

# AWS runs the shared Python report code using this function's deployment ZIP.
resource "aws_lambda_function" "report" {
  function_name = var.name
  role          = aws_iam_role.lambda.arn
  # Hash the ZIP so Terraform can detect a code update even when the filename stays the same.
  filename         = var.lambda_zip
  source_code_hash = filebase64sha256(var.lambda_zip)
  # The handler string names the Python module first and its function second.
  handler = "aws_handler.lambda_handler"
  # Build for this Python version and Linux CPU architecture, including when building on a Mac.
  runtime       = "python3.12"
  architectures = ["x86_64"]
  memory_size   = 512
  timeout       = 300

  # Pass references and settings to os.environ in aws_handler.py. The JWT stays in Secrets Manager.
  environment {
    variables = {
      PROOFPOINT_SECRET_ID = var.secret_arn
      PROOFPOINT_REGION    = var.proofpoint_region
      REPORT_BUCKET        = aws_s3_bucket.reports.bucket
      REPORT_KMS_KEY_ID    = aws_kms_key.reports.arn
    }
  }

  # Check the ARN prefix before deployment to catch an account or region mismatch.
  lifecycle {
    precondition {
      condition = startswith(
        var.secret_arn,
        "arn:${data.aws_partition.current.partition}:secretsmanager:${var.aws_region}:${data.aws_caller_identity.current.account_id}:secret:"
      )
      error_message = "Use a Secrets Manager ARN from the selected AWS account and region."
    }
  }

  # The function's role reference orders role creation. This also waits for the attached permissions.
  depends_on = [aws_iam_role_policy.lambda]
}
