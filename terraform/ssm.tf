# Secrets live in SSM Parameter Store (encrypted). The instance reads them at boot to write backend/.env;
# nothing secret is placed in user data. (They are still in the Terraform state: keep the state private.)
locals {
  ssm_prefix   = "/${var.project}/backend"
  database_url = "postgresql://${aws_db_instance.main.username}:${random_password.db.result}@${aws_db_instance.main.address}:5432/impactmesh"
}

resource "aws_ssm_parameter" "database_url" {
  name  = "${local.ssm_prefix}/database_url"
  type  = "SecureString"
  value = local.database_url
}

resource "aws_ssm_parameter" "db_password" {
  name  = "${local.ssm_prefix}/db_password"
  type  = "SecureString"
  value = random_password.db.result
}

resource "aws_ssm_parameter" "admin_password" {
  name  = "${local.ssm_prefix}/admin_password"
  type  = "SecureString"
  value = var.admin_password
}

resource "aws_ssm_parameter" "openai_api_key" {
  name  = "${local.ssm_prefix}/openai_api_key"
  type  = "SecureString"
  value = var.openai_api_key == "" ? "none" : var.openai_api_key # SSM cannot store an empty value
}
