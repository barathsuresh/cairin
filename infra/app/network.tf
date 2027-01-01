# A network of its own, separate from the other project in this account.

resource "aws_vpc" "main" {
  cidr_block           = "10.20.0.0/16"
  enable_dns_hostnames = true
  tags                 = { Name = "cairin" }
}

resource "aws_internet_gateway" "main" {
  vpc_id = aws_vpc.main.id
}

# The servers reach Amazon Bedrock directly. A NAT gateway would hide their addresses, but
# costs more than 30 US dollars a month. Their security group blocks connections from outside.
resource "aws_subnet" "public" {
  for_each                = { a = 1, b = 2 }
  vpc_id                  = aws_vpc.main.id
  availability_zone       = "${local.region}${each.key}"
  cidr_block              = "10.20.${each.value}.0/24"
  map_public_ip_on_launch = true
  tags                    = { Name = "cairin-public-${each.key}" }
}

# The load balancer and the database have no connection to the internet.
resource "aws_subnet" "private" {
  for_each          = { a = 11, b = 12 }
  vpc_id            = aws_vpc.main.id
  availability_zone = "${local.region}${each.key}"
  cidr_block        = "10.20.${each.value}.0/24"
  tags              = { Name = "cairin-private-${each.key}" }
}

resource "aws_route_table" "public" {
  vpc_id = aws_vpc.main.id
  route {
    cidr_block = "0.0.0.0/0"
    gateway_id = aws_internet_gateway.main.id
  }
}

resource "aws_route_table_association" "public" {
  for_each       = aws_subnet.public
  subnet_id      = each.value.id
  route_table_id = aws_route_table.public.id
}

# --- Who may connect to whom: CloudFront -> load balancer -> servers -> database ---

data "aws_ec2_managed_prefix_list" "cloudfront" {
  name = "com.amazonaws.global.cloudfront.origin-facing"
}

resource "aws_security_group" "balancer" {
  name        = "cairin-balancer"
  description = "Connections from CloudFront"
  vpc_id      = aws_vpc.main.id
}

resource "aws_security_group" "server" {
  name        = "cairin-server"
  description = "Connections from the load balancer"
  vpc_id      = aws_vpc.main.id
}

resource "aws_security_group" "database" {
  name        = "cairin-database"
  description = "Connections from the servers"
  vpc_id      = aws_vpc.main.id
}

resource "aws_vpc_security_group_ingress_rule" "balancer" {
  security_group_id = aws_security_group.balancer.id
  prefix_list_id    = data.aws_ec2_managed_prefix_list.cloudfront.id
  ip_protocol       = "tcp"
  from_port         = 80
  to_port           = 80
}

resource "aws_vpc_security_group_egress_rule" "balancer" {
  security_group_id            = aws_security_group.balancer.id
  referenced_security_group_id = aws_security_group.server.id
  ip_protocol                  = "tcp"
  from_port                    = 8000
  to_port                      = 8000
}

resource "aws_vpc_security_group_ingress_rule" "server" {
  security_group_id            = aws_security_group.server.id
  referenced_security_group_id = aws_security_group.balancer.id
  ip_protocol                  = "tcp"
  from_port                    = 8000
  to_port                      = 8000
}

resource "aws_vpc_security_group_egress_rule" "server" {
  security_group_id = aws_security_group.server.id
  cidr_ipv4         = "0.0.0.0/0"
  ip_protocol       = "-1"
}

resource "aws_vpc_security_group_ingress_rule" "database" {
  security_group_id            = aws_security_group.database.id
  referenced_security_group_id = aws_security_group.server.id
  ip_protocol                  = "tcp"
  from_port                    = 5432
  to_port                      = 5432
}
