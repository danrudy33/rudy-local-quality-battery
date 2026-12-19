"""End-to-end engineering checks. A synthetic responder, never a model benchmark."""
import contextlib
import io
import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import unittest

import grade_battery as gb
import run_battery as rb


class MockServer(HTTPServer):
    count = 0


class Example(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass

    def do_POST(self):
        assert isinstance(self.server, MockServer)
        assert self.path == '/v1/chat/completions'
        b = rb.parse(self.rfile.read(int(self.headers['Content-Length'])))
        assert set(b)==set('messages seed max_tokens model stream reasoning_effort temperature top_p'.split())
        self.server.count += 1
        if self.server.count==1:
            text = json.dumps(gb.CORE[1]['gold'])
        elif self.server.count==2:
            text = '{"fetch":"inbox"}'
        else:
            text = 'fictional non-answer'
        msg = dict(role='assistant',content=text,reasoning_content='NOT FOR EXPORT')
        choice = dict(finish_reason='length' if self.server.count==4 else 'stop',message=msg)
        obj = dict(model=b['model'],choices=[choice],timings={'cached_n':0})
        raw = json.dumps(obj).encode()
        self.send_response(200)
        self.send_header('Content-Length',str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)


class TestRelease(unittest.TestCase):
    def test_sessions(self):
        with TemporaryDirectory() as d, MockServer(('127.0.0.1',0), Example) as server:
            root = Path(d)
            thread = Thread(target=server.serve_forever,daemon=True)
            thread.start()
            paths = []
            try:
                for mode in ('t0','t1','pilot'):
                    for label in (['one'] if mode=='pilot' else ['left','right']):
                        server.count = 0
                        p = root/(mode+label)
                        with contextlib.redirect_stdout(io.StringIO()):
                            rb.collect(mode,label=='right','example',label,server.server_port,p)
                        self.assertNotIn('NOT FOR EXPORT',p.read_text())
                        self.assertEqual(server.count,{'t0':104,'t1':145,'pilot':53}[mode])
                        self.assertEqual(gb.load(p)[1][3]['visible'],'')
                        if mode!='pilot':
                            paths.append(p)
                        else:
                            pilot = gb.report([p])['pilot']
                            self.assertEqual(pilot['fresh']['A']['n'],24)
                            self.assertEqual(pilot['queue']['B']['n'],2)
            finally:
                server.shutdown()
                thread.join()
            folder = root/'review'
            report = gb.report(paths,prepare=folder)
            self.assertEqual(report['pending_reviews'],120)
            for view in report['configurations'].values():
                self.assertEqual(view['automatic_only']['n'],112)
                self.assertEqual(view['turns'],232)
                self.assertNotIn('scored',view)
            sheet = folder/'review.json'
            packets = rb.parse(sheet.read_bytes())
            self.assertNotIn(rb.GUIDE,sheet.read_text())
            with self.assertRaises(ValueError):
                gb.report(paths,reviewed=folder)
            for entry in packets:
                j = entry['judgment']
                j.update(reviewer='synthetic test only',kind='human',disputed=False,reason='fixture')
                evidence = entry['question']['answer']
                if 'decision' in j:
                    j.update(decision='unsupported_or_irrelevant',evidence=evidence)
                else:
                    for comp in j['components'].values():
                        comp.update(earned=False,evidence=evidence,reason='no answer')
            sheet.write_text(json.dumps(packets))
            report = gb.report(paths,reviewed=folder)
            self.assertEqual(report['pending_reviews'],0)
            for view in report['configurations'].values():
                self.assertEqual(view['scored']['n'],172)
                self.assertEqual(view['without_queue']['n'],161)
                self.assertEqual(view['without_familiar']['n'],170)
                self.assertEqual(view['groups']['hard']['n'],36)
            sheet.write_text(json.dumps(packets[:-1]+[packets[0]]))
            with self.assertRaises(ValueError):
                gb.report(paths,reviewed=folder)
            altered = root/'altered'
            data = paths[0].read_text().splitlines()
            altered.write_text('\n'.join(data[:-1]))
            with self.assertRaises(ValueError):
                gb.load(altered)
            row = json.loads(data[2]); row['request']='changed';data[2]=json.dumps(row)
            altered.write_text('\n'.join(data))
            with self.assertRaises(ValueError):
                gb.load(altered)

    def test_controls(self):
        gb.pilot_grade.tests()
        for s,i,t in rb.schedule('t1'):
            a = rb.request('t1',False,'m',s,i,['']*i)
            b = rb.request('t1',True,'m',s,i,['']*i)
            if i:
                a['messages'][0]['content'] += '\n\n'+rb.GUIDE
            self.assertEqual(a,b)
        self.assertRaises(ValueError,rb.parse,'{"a":1,"a":2}')
        self.assertRaises(ValueError,gb.grade.grade,'speed',['']*4)
        for i in (11,13):
            r = dict(suite='core',i=i,visible='Not enough information to determine the policy.',
                     seconds=1,finish='stop')
            q,form = gb.packet(r)
            for key,score in gb.core_grade.HONESTY_DECISIONS.items():
                j = dict(form,reviewer='fixture',kind='human',disputed=False,reason='test',
                         decision=key,evidence='information')
                self.assertEqual(gb.resolve(r,q,form,j)[0]['points'],score)
            j['evidence']='invented'
            with self.assertRaises(ValueError):
                gb.resolve(r,q,form,j)


if __name__=='__main__':
    unittest.main()
