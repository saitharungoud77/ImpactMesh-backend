# Uses the account's default VPC to keep the demo simple. For production, put RDS in private subnets of a
# dedicated VPC and the instance behind a load balancer.
data "aws_vpc" "default" {
  default = true
}

data "aws_subnets" "default" {
  filter {
    name   = "vpc-id"
    values = [data.aws_vpc.default.id]
  }
}

# CloudFront's origin-facing addresses: only CloudFront may call the backend on port 8000.
data "aws_ec2_managed_prefix_list" "cloudfront" {
  name = "com.amazonaws.global.cloudfront.origin-facing"
}

resource "aws_security_group" "backend" {
  name        = "${var.project}-backend"
  description = "ImpactMesh backend: port 8000 from CloudFront only"
  vpc_id      = data.aws_vpc.default.id

  ingress {
    description     = "API from CloudFront"
    from_port       = 8000
    to_port         = 8000
    protocol        = "tcp"
    prefix_list_ids = [data.aws_ec2_managed_prefix_list.cloudfront.id]
  }

  # Website served by nginx on this instance (web.sh): HTTPS on 443; port 80 only redirects and answers
  # Let's Encrypt's certificate checks.
  dynamic "ingress" {
    for_each = var.web_cidr == null ? [] : [80, 443]
    content {
      description = "Website (nginx) port ${ingress.value} from the allowed range"
      from_port   = ingress.value
      to_port     = ingress.value
      protocol    = "tcp"
      cidr_blocks = [var.web_cidr]
    }
  }

  dynamic "ingress" {
    for_each = var.ssh_cidr == null ? [] : [var.ssh_cidr]
    content {
      description = "SSH from the admin's IP"
      from_port   = 22
      to_port     = 22
      protocol    = "tcp"
      cidr_blocks = [ingress.value]
    }
  }

  egress {
    description = "Package installs, git, AWS APIs, OpenAI"
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }
}

resource "aws_security_group" "db" {
  name        = "${var.project}-db"
  description = "ImpactMesh RDS: PostgreSQL from the backend only"
  vpc_id      = data.aws_vpc.default.id

  ingress {
    description     = "PostgreSQL from the backend instance"
    from_port       = 5432
    to_port         = 5432
    protocol        = "tcp"
    security_groups = [aws_security_group.backend.id]
  }
}
