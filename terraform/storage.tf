# KMS manages the key S3 uses to encrypt the reports at rest.
resource "aws_kms_key" "reports" {
  description = "Encrypts aggregate Proofpoint reports"
  # Rotation refreshes key material while keeping existing reports decryptable.
  enable_key_rotation     = true
  deletion_window_in_days = 30

  # Block Terraform operations that would destroy or replace this key while this rule is present.
  lifecycle {
    prevent_destroy = true
  }
}

# Terraform creates the bucket. Lambda later writes workbooks into it.
resource "aws_s3_bucket" "reports" {
  bucket = var.report_bucket
  # Never empty a nonempty bucket automatically as part of Terraform deletion.
  force_destroy = false

  # Require deliberate removal of this safeguard before Terraform can plan bucket destruction.
  lifecycle {
    prevent_destroy = true
  }
}

# Block public access at the bucket level. An ACL is a legacy access control list.
resource "aws_s3_bucket_public_access_block" "reports" {
  bucket = aws_s3_bucket.reports.id
  # Reject new public ACLs, while ignore_public_acls disregards any existing public grants.
  block_public_acls = true
  # Reject new public bucket policies.
  block_public_policy = true
  ignore_public_acls  = true
  # Restrict access if the bucket already has a public policy.
  restrict_public_buckets = true
}

# BucketOwnerEnforced disables ACLs and gives the bucket owner ownership of uploaded objects.
resource "aws_s3_bucket_ownership_controls" "reports" {
  bucket = aws_s3_bucket.reports.id
  rule {
    object_ownership = "BucketOwnerEnforced"
  }
}

# Set default encryption for uploads. The Lambda writer also requests this key explicitly.
resource "aws_s3_bucket_server_side_encryption_configuration" "reports" {
  bucket = aws_s3_bucket.reports.id
  rule {
    # Keep object ARNs in the KMS context so permissions can match the reports prefix.
    bucket_key_enabled = false
    # SSE-KMS means S3 uses KMS to protect the keys that encrypt stored objects.
    apply_server_side_encryption_by_default {
      sse_algorithm     = "aws:kms"
      kms_master_key_id = aws_kms_key.reports.arn
    }
  }
}

# This bucket policy requires encrypted connections to S3.
resource "aws_s3_bucket_policy" "tls" {
  bucket = aws_s3_bucket.reports.id
  # jsonencode() turns the Terraform object into the JSON policy AWS expects.
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Deny"
      Principal = "*"
      Action    = "s3:*"
      # Include the bucket itself and all object keys, because S3 actions can target either.
      Resource = [aws_s3_bucket.reports.arn, "${aws_s3_bucket.reports.arn}/*"]
      # Apply the explicit deny only when the connection lacks TLS.
      Condition = { Bool = { "aws:SecureTransport" = "false" } }
    }]
  })
}
