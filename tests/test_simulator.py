import json
import tempfile
import unittest
from pathlib import Path

from sentinel_twin import DigitalTwin, Node


class DigitalTwinTests(unittest.TestCase):
    def make_twin(self):
        topology = {
            "roots": ["edge"],
            "nodes": [
                {"id": "edge", "criticality": 10},
                {"id": "core", "criticality": 8},
                {"id": "client", "criticality": 2},
            ],
            "links": [
                {"from": "edge", "to": "core", "bidirectional": True},
                {"from": "core", "to": "client", "bidirectional": True},
            ],
        }
        tmp = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False)
        json.dump(topology, tmp)
        tmp.close()
        self.addCleanup(lambda: Path(tmp.name).unlink(missing_ok=True))
        return DigitalTwin.from_file(tmp.name)

    def test_no_failure_reaches_everything(self):
        twin = self.make_twin()
        result = twin.simulate()
        self.assertEqual(result["unreachable_devices"], [])
        self.assertEqual(result["blast_radius_score"], 0)

    def test_core_failure_isolates_client(self):
        twin = self.make_twin()
        result = twin.simulate({"core"})
        self.assertEqual(result["unreachable_devices"], ["client"])
        self.assertEqual(result["blast_radius_score"], 10)

    def test_link_failure_is_the_same_in_either_direction(self):
        twin = self.make_twin()
        for link in (("core", "client"), ("client", "core")):
            with self.subTest(link=link):
                result = twin.simulate(failed_links={link})
                self.assertEqual(result["unreachable_devices"], ["client"])

    def test_one_way_links_fail_independently(self):
        nodes = {name: Node(name, "router") for name in ("a", "b")}
        links = [
            {"from": "a", "to": "b", "bidirectional": False},
            {"from": "b", "to": "a", "bidirectional": False},
        ]
        twin = DigitalTwin(nodes, links, ["a"])
        self.assertEqual(twin.simulate(failed_links={("b", "a")})["unreachable_devices"], [])
        self.assertEqual(twin.simulate(failed_links={("a", "b")})["unreachable_devices"], ["b"])

    def test_unknown_links_are_reported(self):
        twin = self.make_twin()
        requested = {("client", "core"), ("core", "typo"), ("edge", "client")}
        self.assertEqual(twin.unknown_links(requested), {("core", "typo"), ("edge", "client")})


if __name__ == "__main__":
    unittest.main()
