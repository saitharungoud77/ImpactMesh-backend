# The impactmesh database: platform tables (app.*), the demo data (crm, staging) and, optionally, carsales.
resource "random_password" "db" {
  length           = 32
  special          = true
  override_special = "-_" # stays valid inside a postgresql:// URL
}

resource "aws_db_subnet_group" "main" {
  name       = "${var.project}-db"
  subnet_ids = data.aws_subnets.default.ids
}

resource "aws_db_instance" "main" {
  identifier                 = "${var.project}-db"
  engine                     = "postgres"
  engine_version             = var.db_engine_version
  instance_class             = var.db_instance_class
  allocated_storage          = var.db_storage_gb
  storage_type               = var.db_storage_type
  storage_encrypted          = true
  db_name                    = "impactmesh"
  username                   = "impactmesh"
  password                   = random_password.db.result
  db_subnet_group_name       = aws_db_subnet_group.main.name
  vpc_security_group_ids     = [aws_security_group.db.id]
  publicly_accessible        = false
  backup_retention_period    = var.db_backup_retention_days
  auto_minor_version_upgrade = true
  deletion_protection        = var.db_deletion_protection
  skip_final_snapshot        = var.db_skip_final_snapshot
  final_snapshot_identifier  = var.db_skip_final_snapshot ? null : "${var.project}-db-final"
  apply_immediately          = true
}
