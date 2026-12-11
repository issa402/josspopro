resource "aws_cloudwatch_log_group" "report" {
  name              = "/aws/lambda/${var.name}"
  retention_in_days = 30
}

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

resource "aws_iam_role_policy" "lambda" {
  role = aws_iam_role.lambda.id
  name = "reporting"
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = concat([
      {
        Effect   = "Allow"
        Action   = ["logs:CreateLogStream", "logs:PutLogEvents"]
        Resource = "${aws_cloudwatch_log_group.report.arn}:*"
      },
      {
        Effect   = "Allow"
        Action   = "secretsmanager:GetSecretValue"
        Resource = var.secret_arn
      },
      {
        Effect   = "Allow"
        Action   = "s3:PutObject"
        Resource = local.report_objects
      },
      {
        Effect   = "Allow"
        Action   = ["kms:GenerateDataKey", "kms:Decrypt"]
        Resource = aws_kms_key.reports.arn
        Condition = {
          StringEquals = { "kms:ViaService" = "s3.${var.aws_region}.${data.aws_partition.current.dns_suffix}" }
          StringLike   = { "kms:EncryptionContext:aws:s3:arn" = local.report_objects }
        }
      }
      ], var.secret_kms_key_arn == null ? [] : [{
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

resource "aws_lambda_function" "report" {
  function_name    = var.name
  role             = aws_iam_role.lambda.arn
  filename         = var.lambda_zip
  source_code_hash = filebase64sha256(var.lambda_zip)
  handler          = "aws_handler.lambda_handler"
  runtime          = "python3.12"
  architectures    = ["x86_64"]
  memory_size      = 512
  timeout          = 300

  environment {
    variables = {
      PROOFPOINT_SECRET_ID = var.secret_arn
      PROOFPOINT_REGION    = var.proofpoint_region
      REPORT_BUCKET        = aws_s3_bucket.reports.bucket
      REPORT_KMS_KEY_ID    = aws_kms_key.reports.arn
    }
  }

  lifecycle {
    precondition {
      condition = startswith(
        var.secret_arn,
        "arn:${data.aws_partition.current.partition}:secretsmanager:${var.aws_region}:${data.aws_caller_identity.current.account_id}:secret:"
      )
      error_message = "Use a Secrets Manager ARN from the selected AWS account and region."
    }
  }

  depends_on = [aws_iam_role_policy.lambda]
}
