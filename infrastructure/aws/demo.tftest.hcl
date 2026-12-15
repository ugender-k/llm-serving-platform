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
