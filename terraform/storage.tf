# KMS protects reports at rest, for example proofpoint-reports/run-42.xlsx.
resource "aws_kms_key" "reports" {
  description = "Encrypts aggregate Proofpoint reports"
  # If supported and enabled, rotation refreshes key material and old encrypted reports remain decryptable.
  enable_key_rotation     = true
  deletion_window_in_days = 30

  # prevent_destroy makes a plan that destroys this report key fail while this rule is present.
  lifecycle {
    prevent_destroy = true
  }
}

# Terraform creates a bucket, then Lambda writes workbooks such as proofpoint-reports/run-42.xlsx into it.
resource "aws_s3_bucket" "reports" {
  bucket = var.report_bucket
  # With force_destroy=false, a bucket with even one report is not automatically emptied on deletion.
  force_destroy = false

  # A plan to destroy this bucket requires deliberately removing this safeguard first.
  lifecycle {
    prevent_destroy = true
  }
}

# Block public access at the bucket level, including legacy access-control-list (ACL) grants.
resource "aws_s3_bucket_public_access_block" "reports" {
  bucket = aws_s3_bucket.reports.id
  # Reject new public ACLs, and ignore_public_acls disregards existing public grants such as AllUsers read.
  block_public_acls = true
  # For example, a new bucket policy granting public s3:GetObject is blocked.
  block_public_policy = true
  ignore_public_acls  = true
  # If a public policy already exists, this setting restricts the bucket's access.
  restrict_public_buckets = true
}

# BucketOwnerEnforced disables ACLs and gives the bucket owner ownership of uploaded workbooks.
resource "aws_s3_bucket_ownership_controls" "reports" {
  bucket = aws_s3_bucket.reports.id
  rule {
    object_ownership = "BucketOwnerEnforced"
  }
}

# The bucket defaults to this encryption key, and the Lambda upload explicitly requests SSE-KMS too.
resource "aws_s3_bucket_server_side_encryption_configuration" "reports" {
  bucket = aws_s3_bucket.reports.id
  rule {
    # Include the object ARN in the KMS context, for example an ARN ending in proofpoint-reports/run-42.xlsx.
    bucket_key_enabled = false
    # In SSE-KMS, KMS protects the data key that S3 uses to encrypt the uploaded workbook.
    apply_server_side_encryption_by_default {
      sse_algorithm     = "aws:kms"
      kms_master_key_id = aws_kms_key.reports.arn
    }
  }
}

# Use an HTTPS S3 endpoint. The bucket policy denies requests lacking TLS.
resource "aws_s3_bucket_policy" "tls" {
  bucket = aws_s3_bucket.reports.id
  # jsonencode() serializes HCL values into JSON, such as an AWS policy statement with "Effect":"Deny".
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Deny"
      Principal = "*"
      Action    = "s3:*"
      # Include both bucket and object ARNs so actions such as ListBucket and GetObject are covered.
      Resource = [aws_s3_bucket.reports.arn, "${aws_s3_bucket.reports.arn}/*"]
      # For example, an HTTP request sets aws:SecureTransport to false and triggers the deny.
      Condition = { Bool = { "aws:SecureTransport" = "false" } }
    }]
  })
}
