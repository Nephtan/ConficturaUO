"""No server. Exercise the exact disposable clock with synthetic edges and an immutable trace."""
from copy import deepcopy
import gzip
from hashlib import sha256
import json
from pathlib import Path
import struct
import subprocess
from tempfile import TemporaryDirectory

from timer_delay import RECORD, decode
from work_boundary import verify

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CSC = Path(r'C:\Windows\Microsoft.NET\Framework\v4.0.30319\csc.exe')
FRAMEWORK = Path(r'C:\Program Files (x86)\Reference Assemblies\Microsoft\Framework\.NETFramework\v4.8')
CONTROL = r'''
internal static class Proof
{
    private static int faults;

    private static void Refuse(Action a)
    {
        try { a(); }
        catch (InvalidOperationException) { ++faults; return; }
        throw new Exception("Accepted invalid observation");
    }

    private static WorkBoundary Valid()
    {
        WorkBoundary b = new WorkBoundary(1000);
        if (!b.Observe(479998, false) || !b.Observe(479999, true) || b.Observe(480000, false))
            throw new Exception("Deadline");
        return b;
    }

    public static void Main()
    {
        WorkBoundary b = Valid();
        Console.WriteLine(b.Record(1, 2, 3));
        if (!b.Closed) throw new Exception("No terminal observation");
        Refuse(delegate { b.Record(1, 2, 3); });
        Refuse(delegate { b.Observe(480001, false); });
        Refuse(delegate { Valid().Record(1, 0, 1); });
        Refuse(delegate { Valid().Record(1, 1, 3); });
        Refuse(delegate { Valid().Record(2, 1, 3); });
        Refuse(delegate { new WorkBoundary(1000).Observe(480000, false); });
        Refuse(delegate { new WorkBoundary(1000).Observe(4, true); });
        Refuse(delegate { new WorkBoundary(1000).Record(0, 1, 1); });
        b = new WorkBoundary(1000);
        b.Observe(479999, false);
        Refuse(delegate { b.Observe(480000, true); });
        Refuse(delegate { b.Record(1, 1, 2); });
        b = new WorkBoundary(1000);
        b.Observe(1, false);
        Refuse(delegate { b.Observe(2, false); });
        Refuse(delegate { b.Observe(3, true); });
        b = new WorkBoundary(1000);
        b.Observe(5, false);
        Refuse(delegate { b.Observe(4, true); });
        Console.WriteLine(faults);
        using (BinaryReader reader = new BinaryReader(File.OpenRead("edges")))
        {
            while (reader.BaseStream.Position != reader.BaseStream.Length)
            {
                b = new WorkBoundary(reader.ReadInt64());
                while (true)
                {
                    long entered = reader.ReadInt64(), returned = reader.ReadInt64();
                    int total = reader.ReadInt32(), consumed = reader.ReadInt32();
                    if (!b.Observe(entered, false))
                    {
                        Console.WriteLine(b.Record(consumed, total-consumed, total));
                        break;
                    }
                    b.Observe(returned, true);
                }
            }
        }
    }
}'''


def assembly():
    import lab
    import umbra
    import work_boundary as gate
    import shutil
    # Check exact staged bytes without preparing a saved game or a runnable shard.
    before = getattr(lab,'stage',None)
    with TemporaryDirectory(dir=lab.scratch, prefix='clock-') as folder:
        lab.stage = Path(folder)
        try:
            path = lab.stage / 'Data/System/Source/Timer.cs'
            path.parent.mkdir(parents=True)
            shutil.copyfile(lab.root / path.relative_to(lab.stage),path)
            session = lab.stage / lab.SCRIPT / 'LWSession.cs'
            session.parent.mkdir(parents=True)
            meta = dict(probes={},workBoundary={},args={'queue_audit':False})
            lab.install(meta, 'Session')
            lab.install(meta, 'UmbraGuard')
            lab.atomic(session,umbra.session(session.read_text('utf-8-sig')).encode())
            meta['probes']['Session'] = lab.sha(session)
            gate.core(lab,meta)
            meta['coreInputs'] = {'Timer.cs': lab.sha(path)}
            gate.install(lab,meta)
            assert gate.BASE == umbra.reference()['coreInputs']['Timer.cs']
            assert gate.PINS == {'Timer':lab.sha(path),'Session':lab.sha(session)}
            assert gate.PINS == meta['workBoundary']['pins']
            print('Disposable inputs',gate.PINS)
        finally:
            if before is None:
                del lab.stage
            else:
                lab.stage = before


def challenge():
    a = dict(workSeconds=480, save=True, town=['479999\tflush\t0\t1000\t3\tFalse'],
             rows=[dict(incoming=5), dict(kind='end',ms=480004,incoming=3,queue=7,breakCount=20000),
                   dict(kind='saved',ms=481006,incoming=0,queue=7)],
             boundary=[480000,10,10,479990,479999,480003,2,5,7])
    assert verify(a)['unstarted']==5
    faults = 0
    for i,value in enumerate((479999,11,9,480001,480000,479999,3,4,8,None)):
        altered = deepcopy(a)
        if value is None:
            del altered['boundary']
        else:
            altered['boundary'][i]=value
        try:
            verify(altered)
        except RuntimeError:
            faults += 1
            continue
        raise AssertionError(i)
    return faults


def edges(b):
    headers, data = decode(b)
    hz = b['timerHz']
    # Clock.ElapsedMilliseconds is sampled between header fields 7 and 8.
    # Both bounds include truncation. The clock started before the first header.
    assert hz%1000==0 and len(headers)==len(b['rows'])
    low = max(h[7]-(v['ms']+1)*(hz//1000)+1 for h,v in zip(headers,b['rows']))
    high = min(headers[0][6], min(h[8]-v['ms']*(hz//1000) for h,v in zip(headers,b['rows'])))
    assert 0 < low <= high
    out = bytearray()
    for origin in (low,high):
        out.extend(struct.pack('<q',hz))
        for r in RECORD.iter_unpack(data):
            # Bracket recorded execution with dispatch observation and return write.
            start, end = r[14]-origin, r[17]-origin
            out.extend(struct.pack('<qqii', start,end,r[4],r[4]-r[5]-1))
            if start >= 480*hz:
                assert r[13]==174294 and r[4]==r[5]+1==2
                break
            assert 0 <= start <= end < 480*hz
    return out


if __name__ == '__main__':
    assert __debug__
    assembly()
    raw = gzip.decompress((ROOT/'docs/living-world/evidence/lw306.json.gz').read_bytes())
    assert sha256(raw).hexdigest()=='0e8ac2dec8fe4bd8ef64d4ca346030464eed8ff04b0ed9d534b69eb00c801546'
    data = json.loads(raw)
    work = data['boots'][1]
    with TemporaryDirectory(dir=ROOT/'output/lw',prefix='boundary-') as folder:
        p = Path(folder)
        (p/'edges').write_bytes(edges(work))
        source = (HERE/'WorkBoundary.cs.txt').read_text('utf-8-sig')
        (p/'Proof.cs').write_text('using System;\nusing System.IO;\n'+source+'\n'+CONTROL, encoding='utf8')
        subprocess.run([str(CSC),'/nologo','/noconfig','/nostdlib+','/checked+','/platform:x86',
                        '/r:'+str(FRAMEWORK/'mscorlib.dll'),'/r:'+str(FRAMEWORK/'System.dll'),
                        '/out:Proof.exe','Proof.cs'], cwd=p,check=True,timeout=25)
        result = subprocess.check_output([str(p/'Proof.exe')],cwd=p,text=True,timeout=15).splitlines()
        assert len(result)==4 and result[0]=='480000\t1\t1\t479998\t479999\t480000\t1\t2\t3' and result[1]=='13'
        for record in result[2:]:
            r = list(map(int,record.split()))
            assert r[1:3]==[174293,174293] and r[6:]==[0,2,2] and r[3]<=r[4]<r[0]<=r[5]
        print('Boundary',result[0],'rejections',result[1],challenge())
        print('Clock endpoints',result[2:])
