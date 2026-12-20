import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from scripts import capture_routes as capture


class RouteCapture(unittest.TestCase):
    def test_failure_keeps_previous_file_and_stops(self):
        with tempfile.TemporaryDirectory() as d:
            target = Path(d) / 'fixture.json'
            target.write_text('previous')
            with patch.object(capture, 'capture', side_effect=TimeoutError) as request:
                with self.assertRaises(TimeoutError):
                    capture.refresh('https://routing.example', 5, target)
                self.assertEqual(request.call_count, 1)
            self.assertEqual(target.read_text(), 'previous')

    def test_auth_and_timeout_stay_out_of_fixture(self):
        sample = {'code': 'Ok', 'routes': [{'distance': 1, 'duration': 2,
                  'geometry': {'coordinates': [[80,12],[80,13]]}}],
                  'waypoints': [{'name':'','location':[80,12],'distance':0}]*2}
        with tempfile.TemporaryDirectory() as d, patch.dict(capture.os.environ, TRAUMALINK_OSRM_TOKEN='example-token'), patch.object(capture.urllib.request, 'build_opener') as build:
            request = build.return_value.open
            request.side_effect = lambda *a, **kw: io.StringIO(json.dumps(sample))
            target = Path(d) / 'fixture.json'
            with redirect_stdout(io.StringIO()):
                capture.refresh('https://routing.example', 4, target)
            self.assertEqual(request.call_count, 10)
            self.assertEqual(len(json.loads(target.read_text())['routes']), 10)
            self.assertNotIn('example-token', target.read_text())
            for call in request.call_args_list:
                self.assertEqual(call.kwargs['timeout'], 4)
                self.assertEqual(call.args[0].get_header('Authorization'), 'Bearer example-token')
                self.assertTrue(call.args[0].full_url.endswith('?overview=full&geometries=geojson&steps=false&radiuses=6;6'))
