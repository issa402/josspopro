# Create the log group first, for example /aws/lambda/proofpoint-pilot, so Lambda only needs log-write access.
resource "aws_cloudwatch_log_group" "report" {
  name              = "/aws/lambda/${var.name}"
  retention_in_days = 30
}

# The trust policy names who can assume the role, here lambda.amazonaws.com.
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

# The permission policy names what that role can do, for example s3:PutObject on the report prefix.
resource "aws_iam_role_policy" "lambda" {
  role = aws_iam_role.lambda.id
  name = "reporting"
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = concat([
      # Log permission stays under this function's group, such as /aws/lambda/proofpoint-pilot.
      {
        Effect   = "Allow"
        Action   = ["logs:CreateLogStream", "logs:PutLogEvents"]
        Resource = "${aws_cloudwatch_log_group.report.arn}:*"
      },
      # GetSecretValue targets one secret ARN. Its stored JSON is shaped like {"jwt":"<raw-jwt>"}.
      {
        Effect   = "Allow"
        Action   = "secretsmanager:GetSecretValue"
        Resource = var.secret_arn
      },
      # PutObject can write proofpoint-reports/run-42.xlsx. It does not grant s3:GetObject.
      {
        Effect   = "Allow"
        Action   = "s3:PutObject"
        Resource = local.report_objects
      },
      # S3 can use the report KMS key to encrypt proofpoint-reports/run-42.xlsx.
      {
        Effect   = "Allow"
        Action   = ["kms:GenerateDataKey", "kms:Decrypt"]
        Resource = aws_kms_key.reports.arn
        # Match the regional S3 service, for example s3.us-east-1.amazonaws.com, and the report object's ARN.
        Condition = {
          StringEquals = { "kms:ViaService" = "s3.${var.aws_region}.${data.aws_partition.current.dns_suffix}" }
          StringLike   = { "kms:EncryptionContext:aws:s3:arn" = local.report_objects }
        }
      }
      ], var.secret_kms_key_arn == null ? [] : [{
        # If the secret uses a customer key, this grant lets Secrets Manager decrypt that secret's value.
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

# The deployment ZIP contains the application, for example aws_handler.py and proofpoint_client.py.
resource "aws_lambda_function" "report" {
  function_name = var.name
  role          = aws_iam_role.lambda.arn
  # Replacing pilot.zip with different bytes changes its SHA-256 hash and triggers a code update.
  filename         = var.lambda_zip
  source_code_hash = filebase64sha256(var.lambda_zip)
  # aws_handler.lambda_handler means open aws_handler.py and call its lambda_handler function.
  handler = "aws_handler.lambda_handler"
  # Even on Mac, build for the declared AWS target, here Python 3.12 on Linux x86_64.
  runtime       = "python3.12"
  architectures = ["x86_64"]
  memory_size   = 512
  timeout       = 300

  # Example environment value: PROOFPOINT_SECRET_ID=<secret ARN>. The raw JWT lives in the secret.
  environment {
    variables = {
      PROOFPOINT_SECRET_ID = var.secret_arn
      PROOFPOINT_REGION    = var.proofpoint_region
      REPORT_BUCKET        = aws_s3_bucket.reports.bucket
      REPORT_KMS_KEY_ID    = aws_kms_key.reports.arn
    }
  }

  # For example, a us-west-2 secret ARN fails this check if the AWS deployment is set to us-east-1.
  lifecycle {
    precondition {
      condition = startswith(
        var.secret_arn,
        "arn:${data.aws_partition.current.partition}:secretsmanager:${var.aws_region}:${data.aws_caller_identity.current.account_id}:secret:"
      )
      error_message = "Use a Secrets Manager ARN from the selected AWS account and region."
    }
  }

  # The role reference orders role creation, and this dependency waits for its reporting policy too.
  depends_on = [aws_iam_role_policy.lambda]
}
