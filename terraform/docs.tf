# Documents in S3: the knowledge base the root-cause agent and the chat bot use (knowledge/) and the
# project notes (context/). The instance syncs knowledge/ from here at boot, so updating a document is an
# upload plus a restart, with no code change. Private, encrypted and versioned.
resource "aws_s3_bucket" "docs" {
  bucket_prefix = "${var.project}-docs-"
  force_destroy = true
}

resource "aws_s3_bucket_public_access_block" "docs" {
  bucket                  = aws_s3_bucket.docs.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_server_side_encryption_configuration" "docs" {
  bucket = aws_s3_bucket.docs.id
  rule {
    apply_server_side_encryption_by_default { sse_algorithm = "AES256" }
  }
}

resource "aws_s3_bucket_versioning" "docs" {
  bucket = aws_s3_bucket.docs.id
  versioning_configuration { status = "Enabled" }
}

locals {
  knowledge_dir = "${path.module}/../knowledge"
  context_dir   = "${path.module}/../context"
}

resource "aws_s3_object" "knowledge" {
  for_each     = fileset(local.knowledge_dir, "*.md")
  bucket       = aws_s3_bucket.docs.id
  key          = "knowledge/${each.value}"
  source       = "${local.knowledge_dir}/${each.value}"
  etag         = filemd5("${local.knowledge_dir}/${each.value}")
  content_type = "text/markdown"
}

resource "aws_s3_object" "context" {
  for_each     = fileset(local.context_dir, "*.md")
  bucket       = aws_s3_bucket.docs.id
  key          = "context/${each.value}"
  source       = "${local.context_dir}/${each.value}"
  etag         = filemd5("${local.context_dir}/${each.value}")
  content_type = "text/markdown"
}
