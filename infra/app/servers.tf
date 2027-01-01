# The servers that run the API and the search models, and the load balancer in front of them.

# --- Permissions ---

resource "aws_iam_role" "server" {
  name = "cairin-server"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Action    = "sts:AssumeRole"
      Principal = { Service = "ec2.amazonaws.com" }
    }]
  })
}

resource "aws_iam_role_policy" "server" {
  name = "cairin-server"
  role = aws_iam_role.server.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid      = "SignInToRepository"
        Effect   = "Allow"
        Action   = "ecr:GetAuthorizationToken"
        Resource = "*"
      },
      {
        Sid      = "ReadImage"
        Effect   = "Allow"
        Action   = ["ecr:BatchGetImage", "ecr:GetDownloadUrlForLayer"]
        Resource = "arn:aws:ecr:${local.region}:${local.account_id}:repository/cairin-api"
      },
      {
        Sid      = "ReadIndex"
        Effect   = "Allow"
        Action   = "s3:GetObject"
        Resource = "arn:aws:s3:::${local.index_bucket}/cairin.dump"
      },
      {
        Sid      = "ReadDatabasePassword"
        Effect   = "Allow"
        Action   = "secretsmanager:GetSecretValue"
        Resource = aws_db_instance.main.master_user_secret[0].secret_arn
      },
      {
        Sid      = "WriteLogs"
        Effect   = "Allow"
        Action   = ["logs:CreateLogStream", "logs:PutLogEvents"]
        Resource = "${aws_cloudwatch_log_group.api.arn}:*"
      },
      {
        Sid      = "AskModel"
        Effect   = "Allow"
        Action   = "bedrock-mantle:CreateInference"
        Resource = "arn:aws:bedrock-mantle:${local.region}:${local.account_id}:project/*"
      },
      {
        Sid       = "UseShortTermKeys"
        Effect    = "Allow"
        Action    = "bedrock-mantle:CallWithBearerToken"
        Resource  = "*"
        Condition = { StringEquals = { "bedrock-mantle:bearerTokenType" = "SHORT_TERM" } }
      },
    ]
  })
}

resource "aws_iam_instance_profile" "server" {
  name = "cairin-server"
  role = aws_iam_role.server.name
}

resource "aws_cloudwatch_log_group" "api" {
  name              = "/cairin/api"
  retention_in_days = 7
}

# --- Servers ---

data "aws_ssm_parameter" "ami" {
  name = "/aws/service/ami-amazon-linux-latest/al2023-ami-kernel-default-arm64"
}

resource "aws_launch_template" "server" {
  name                   = "cairin-server"
  image_id               = data.aws_ssm_parameter.ami.insecure_value
  instance_type          = "c8g.xlarge"
  update_default_version = true
  vpc_security_group_ids = [aws_security_group.server.id]

  iam_instance_profile {
    name = aws_iam_instance_profile.server.name
  }

  block_device_mappings {
    device_name = "/dev/xvda"
    ebs {
      volume_type           = "gp3"
      volume_size           = 16
      encrypted             = true
      delete_on_termination = true
    }
  }

  metadata_options {
    http_tokens = "required"
  }

  # Measures every minute instead of every five, so that scaling reacts sooner.
  monitoring {
    enabled = true
  }

  # Default tags do not reach what the launch template creates, and the budget needs them.
  dynamic "tag_specifications" {
    for_each = ["instance", "volume"]
    content {
      resource_type = tag_specifications.value
      tags          = { Name = "cairin-server", project = "cairin" }
    }
  }

  user_data = base64encode(templatefile("${path.module}/start.sh", {
    region       = local.region
    registry     = local.registry
    image        = "${local.registry}/cairin-api@${var.image_digest}"
    index        = "s3://${local.index_bucket}/cairin.dump"
    db_host      = aws_db_instance.main.address
    db_secret    = aws_db_instance.main.master_user_secret[0].secret_arn
    log_group    = aws_cloudwatch_log_group.api.name
    final_top_k  = 12
    bedrock_url  = "https://bedrock-mantle.${local.region}.api.aws/openai/v1"
    answer_model = "google.gemma-4-31b"
  }))
}

resource "aws_autoscaling_group" "servers" {
  name                = "cairin-servers"
  min_size            = 1
  max_size            = 8 # The account allows 32 processors, and each server has 4.
  vpc_zone_identifier = [for subnet in aws_subnet.public : subnet.id]
  target_group_arns   = [aws_lb_target_group.servers.arn]

  # A server that does not answer is replaced. The first one also loads the index into the
  # database, so it gets 20 minutes before its health counts.
  health_check_type         = "ELB"
  health_check_grace_period = 1200
  wait_for_capacity_timeout = "25m"
  min_elb_capacity          = 1

  launch_template {
    id      = aws_launch_template.server.id
    version = aws_launch_template.server.latest_version
  }

  depends_on = [aws_route_table_association.public, aws_iam_role_policy.server, aws_lb_listener.http]
}

# Adds servers when each one receives more than 15 questions a minute, which is about a quarter
# of what it can answer. The processor use is a poor signal: it stays near 70% however long the queue
# is, because a server searches for one question at a time.
resource "aws_autoscaling_policy" "questions" {
  name                      = "cairin-questions"
  autoscaling_group_name    = aws_autoscaling_group.servers.name
  policy_type               = "TargetTrackingScaling"
  estimated_instance_warmup = 180
  target_tracking_configuration {
    target_value = 15
    predefined_metric_specification {
      predefined_metric_type = "ALBRequestCountPerTarget"
      resource_label         = "${aws_lb.main.arn_suffix}/${aws_lb_target_group.servers.arn_suffix}"
    }
  }
  depends_on = [aws_lb_listener.http]
}

# Stops a forgotten application's servers after four hours. The database and the load
# balancer continue to cost money until `terraform destroy`.
resource "aws_autoscaling_schedule" "stop" {
  scheduled_action_name  = "cairin-stop"
  autoscaling_group_name = aws_autoscaling_group.servers.name
  start_time             = timeadd(plantimestamp(), "4h")
  min_size               = 0
  max_size               = 0
  desired_capacity       = 0
  lifecycle {
    ignore_changes = [start_time]
  }
}

# --- Load balancer ---

resource "aws_lb" "main" {
  name               = "cairin"
  internal           = true
  load_balancer_type = "application"
  security_groups    = [aws_security_group.balancer.id]
  subnets            = [for subnet in aws_subnet.private : subnet.id]
}

resource "aws_lb_target_group" "servers" {
  name                 = "cairin-servers"
  port                 = 8000
  protocol             = "HTTP"
  vpc_id               = aws_vpc.main.id
  deregistration_delay = 60

  # Answers take different times, so the next question goes to the least busy server.
  load_balancing_algorithm_type = "least_outstanding_requests"

  health_check {
    path                = "/health"
    interval            = 15
    timeout             = 10
    healthy_threshold   = 2
    unhealthy_threshold = 4
  }
}

resource "aws_lb_listener" "http" {
  load_balancer_arn = aws_lb.main.arn
  port              = 80
  protocol          = "HTTP"
  default_action {
    type             = "forward"
    target_group_arn = aws_lb_target_group.servers.arn
  }
}
