terraform {
  required_version = ">= 1.7"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 6.0"
    }
  }
}
provider "aws" {
  region = "ap-south-1"
  default_tags {
    tags = { Project = "qwen-on-demand" }
  }
}

variable "existing" {
  description = "Original SDK launch settings, supplied only when adopting the existing lab."
  type = object({
    name   = string
    ami    = string
    subnet = string
    vpc    = string
  })
  default = null
}

variable "client_cidr" {
  type = string
  validation {
    condition     = can(cidrnetmask(var.client_cidr)) && endswith(var.client_cidr, "/32")
    error_message = "Use one trusted IPv4 address ending in /32."
  }
}
variable "public_key_path" {
  type    = string
  default = "~/.ssh/qwen-demo.pub"
}
data "aws_vpc" "default" {
  count   = var.existing == null ? 1 : 0
  default = true
}
data "aws_subnets" "public" {
  count = var.existing == null ? 1 : 0
  filter {
    name   = "vpc-id"
    values = [data.aws_vpc.default[0].id]
  }
  filter {
    name   = "default-for-az"
    values = ["true"]
  }
}
data "aws_ami" "linux" {
  count       = var.existing == null ? 1 : 0
  most_recent = true
  owners      = ["amazon"]
  filter {
    name   = "name"
    values = ["al2023-ami-2023.*-kernel-6.1-x86_64"]
  }
  filter {
    name   = "free-tier-eligible"
    values = ["true"]
  }
}
resource "aws_key_pair" "lab" {
  key_name        = try(var.existing.name, null)
  key_name_prefix = var.existing == null ? "qwen-demo-" : null
  tags            = { Name = "qwen-demo" }
  # EC2 imports may omit public key material. The wrapper checks it before import.
  lifecycle {
    ignore_changes = [public_key]
  }
  public_key = file(pathexpand(var.public_key_path))
}
resource "aws_security_group" "lab" {
  name        = try(var.existing.name, null)
  name_prefix = var.existing == null ? "qwen-demo-" : null
  tags        = { Name = "qwen-demo" }
  vpc_id      = var.existing == null ? data.aws_vpc.default[0].id : var.existing.vpc
  ingress {
    from_port   = 22
    to_port     = 22
    protocol    = "tcp"
    cidr_blocks = [var.client_cidr]
  }
  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }
}
resource "aws_instance" "demo" {
  ami           = var.existing == null ? data.aws_ami.linux[0].id : var.existing.ami
  instance_type = "m7i-flex.large"
  subnet_id     = var.existing == null ? sort(data.aws_subnets.public[0].ids)[0] : var.existing.subnet
  # A stopped imported instance has no current public address. Keep its launch setting.
  associate_public_ip_address          = var.existing == null ? true : null
  key_name                             = aws_key_pair.lab.key_name
  vpc_security_group_ids               = [aws_security_group.lab.id]
  instance_initiated_shutdown_behavior = "stop"
  user_data                            = file("${path.module}/bootstrap.sh")
  user_data_replace_on_change          = true
  # EC2 cannot return this Terraform-only preference on import.
  # Keep comparing the actual bootstrap content.
  lifecycle {
    ignore_changes = [user_data_replace_on_change]
  }
  metadata_options {
    http_tokens                 = "required"
    http_put_response_hop_limit = 1
  }
  root_block_device {
    tags                  = { Name = "qwen-demo", Project = "qwen-on-demand" }
    volume_type           = "gp3"
    volume_size           = 40
    encrypted             = true
    delete_on_termination = true
  }
  tags = { Name = "qwen-demo" }
}
output "public_ip" {
  value = aws_instance.demo.public_ip
}
output "instance_id" {
  value = aws_instance.demo.id
}
