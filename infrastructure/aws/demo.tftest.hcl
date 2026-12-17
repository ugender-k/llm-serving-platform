mock_provider "aws" {
  mock_data "aws_subnets" {
    defaults = { ids = ["subnet-12345678"] }
  }
  mock_data "aws_ami" {
    defaults = { id = "ami-12345678" }
  }
}
variables {
  client_cidr     = "192.0.2.1/32"
  public_key_path = "bootstrap.sh"
}
run "private_demo" {
  command = plan
  assert {
    condition     = length(aws_security_group.lab.ingress) == 1 && one(aws_security_group.lab.ingress).from_port == 22 && one(aws_security_group.lab.ingress).to_port == 22
    error_message = "Only SSH should be exposed."
  }
  assert {
    condition     = aws_instance.demo.instance_type == "m7i-flex.large" && aws_instance.demo.instance_initiated_shutdown_behavior == "stop"
    error_message = "Unexpected demo instance or shutdown behavior."
  }
}
run "reject_open_ssh" {
  command = plan
  variables {
    client_cidr = "0.0.0.0/0"
  }
  expect_failures = [var.client_cidr]
}
run "adopt_sdk_launch" {
  command = plan
  variables {
    existing = {
      name   = "qwen-demo-adopted"
      ami    = "ami-00000000000000001"
      subnet = "subnet-00000000000000002"
      vpc    = "vpc-00000000000000003"
    }
  }
  assert {
    condition = (
      aws_instance.demo.ami == var.existing.ami &&
      aws_instance.demo.subnet_id == var.existing.subnet &&
      aws_key_pair.lab.key_name == var.existing.name &&
      aws_security_group.lab.name == var.existing.name &&
      aws_security_group.lab.vpc_id == var.existing.vpc &&
      length(data.aws_ami.linux) == 0 &&
      length(data.aws_subnets.public) == 0 &&
      length(data.aws_vpc.default) == 0
    )
    error_message = "Adoption must preserve original resource identities."
  }
}
