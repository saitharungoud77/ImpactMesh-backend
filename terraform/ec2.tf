# One Amazon Linux 2023 instance runs the FastAPI backend (port 8000, reached only through CloudFront) and the
# three mock APIs (8101-8103, local only). Managed with SSM Session Manager; SSH only if ssh_cidr is set.
data "aws_ssm_parameter" "al2023" {
  name = "/aws/service/ami-amazon-linux-latest/al2023-ami-kernel-default-x86_64"
}

data "aws_iam_policy_document" "assume_ec2" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["ec2.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "backend" {
  name               = "${var.project}-backend"
  assume_role_policy = data.aws_iam_policy_document.assume_ec2.json
}

resource "aws_iam_role_policy_attachment" "ssm_core" {
  role       = aws_iam_role.backend.name
  policy_arn = "arn:aws:iam::aws:policy/AmazonSSMManagedInstanceCore"
}

data "aws_iam_policy_document" "backend" {
  statement {
    sid       = "ReadOwnSettings"
    actions   = ["ssm:GetParameter", "ssm:GetParameters"]
    resources = ["arn:aws:ssm:${var.region}:*:parameter${local.ssm_prefix}/*"]
  }
  statement {
    sid       = "DecryptSettings"
    actions   = ["kms:Decrypt"]
    resources = ["*"]
    condition {
      test     = "StringEquals"
      variable = "kms:ViaService"
      values   = ["ssm.${var.region}.amazonaws.com"]
    }
  }
  statement {
    sid       = "ReadDocs"
    actions   = ["s3:GetObject", "s3:ListBucket"]
    resources = [aws_s3_bucket.docs.arn, "${aws_s3_bucket.docs.arn}/*"]
  }
}

resource "aws_iam_role_policy" "backend" {
  name   = "${var.project}-backend"
  role   = aws_iam_role.backend.id
  policy = data.aws_iam_policy_document.backend.json
}

resource "aws_iam_instance_profile" "backend" {
  name = "${var.project}-backend"
  role = aws_iam_role.backend.name
}

resource "aws_instance" "backend" {
  ami                    = data.aws_ssm_parameter.al2023.value
  instance_type          = var.instance_type
  subnet_id              = data.aws_subnets.default.ids[0]
  vpc_security_group_ids = [aws_security_group.backend.id]
  iam_instance_profile   = aws_iam_instance_profile.backend.name
  key_name               = var.ssh_cidr == null ? null : var.key_name

  metadata_options {
    http_tokens = "required" # IMDSv2 only
  }

  root_block_device {
    volume_size = var.root_volume_gb
    volume_type = "gp3"
    encrypted   = true
  }

  user_data = templatefile("${path.module}/user_data.sh.tftpl", {
    region         = var.region
    repo_url       = var.repo_url
    repo_branch    = var.repo_branch
    ssm_prefix     = local.ssm_prefix
    docs_bucket    = aws_s3_bucket.docs.id
    db_host        = aws_db_instance.main.address
    admin_username = var.admin_username
    openai_model   = var.openai_model
    cors_origins   = var.cors_origins
    load_carsales  = var.load_carsales
  })
  user_data_replace_on_change = true

  depends_on = [aws_db_instance.main, aws_s3_object.knowledge, aws_ssm_parameter.database_url]
  tags       = { Name = "${var.project}-backend" }
}

# A fixed address, so the CloudFront origin (its public DNS name) survives stop/start.
resource "aws_eip" "backend" {
  instance = aws_instance.backend.id
  domain   = "vpc"
}
