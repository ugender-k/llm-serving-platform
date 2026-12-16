import unittest
from scripts.adopt import validate_instance, verify_state


class Adoption(unittest.TestCase):
    manifest = dict(instance="i-test", key="demo", name="demo", ami="ami-test",
                    vpc="vpc-test", subnet="subnet-test", group="sg-test")
    bindings = {"aws_key_pair.lab": "demo", "aws_instance.demo": "i-test",
                "aws_security_group.lab": "sg-test"}

    def test_resume_only_matching_state(self):
        partial = {"aws_key_pair.lab": "demo"}
        verify_state(self.manifest, partial)
        verify_state(self.manifest, self.bindings, complete=True)
        with self.assertRaises(ValueError):
            verify_state(self.manifest, partial, complete=True)
        for wrong in ({"aws_key_pair.lab": "unexpected"}, {"aws_instance.other": "i-test"}):
            with self.assertRaises(ValueError):
                verify_state(self.manifest, wrong)

    def test_reject_unexpected_security_group(self):
        live = dict(InstanceId="i-test", KeyName="demo", ImageId="ami-test",
                    VpcId="vpc-test", SubnetId="subnet-test",
                    SecurityGroups=[dict(GroupId="sg-test")])
        validate_instance(self.manifest, live)
        live["SecurityGroups"].append(dict(GroupId="sg-other"))
        with self.assertRaises(ValueError):
            validate_instance(self.manifest, live)
