# The shared search index. It holds only a copy, so there are no backups.

resource "aws_db_subnet_group" "main" {
  name       = "cairin"
  subnet_ids = [for subnet in aws_subnet.private : subnet.id]
}

resource "aws_db_instance" "main" {
  identifier             = "cairin"
  engine                 = "postgres"
  engine_version         = "17"
  instance_class         = "db.t4g.medium"
  allocated_storage      = 20
  storage_type           = "gp3"
  storage_encrypted      = true
  db_name                = "cairin"
  username               = "cairin"
  db_subnet_group_name   = aws_db_subnet_group.main.name
  vpc_security_group_ids = [aws_security_group.database.id]
  publicly_accessible    = false

  # AWS creates the password and keeps it in Secrets Manager. Terraform never sees it.
  manage_master_user_password = true

  backup_retention_period = 0
  skip_final_snapshot     = true
  apply_immediately       = true
}
