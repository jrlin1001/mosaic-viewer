import nbformat,os,sys
from pathlib import Path
from nbclient import NotebookClient
here = Path(__file__).resolve().parent
os.environ['TEST_TAB']=str(here/'viewer_tab.py')
os.chdir(sys.argv[1])
for mode in [False,True]:
    n=nbformat.read('XT344_Viewer.ipynb',4)
    nbformat.validate(n)
    if mode:
        n.cells.insert(0,nbformat.v4.new_code_cell("""
import webbrowser,subprocess,os,sys,time
from pathlib import Path
class TestTab:
    def open(self,url,new=0,autoraise=True):
        flag=Path('clicked.ready')
        flag.unlink(missing_ok=True)
        self.p=subprocess.Popen([sys.executable,os.environ['TEST_TAB'],url,str(flag.absolute())])
        for i in range(500):
            if flag.is_file(): return True
            time.sleep(.1)
        raise RuntimeError('No browser click')
webbrowser.register('xt-test',None,TestTab(),preferred=True)
"""))
    else:
        for c in n.cells:
            c.source=c.source.replace('LIVE = True','LIVE = False')
    n.cells.append(nbformat.v4.new_code_cell("""
assert len(regions)==2 and len(points)==1
assert reviewed.stat().st_size==story.stat().st_size
if not LIVE: assert points==[[7520.,6240.]]
assert (out/'XT344-points.csv').is_file()
"""))
    NotebookClient(n,timeout=80,kernel_name='python3').execute()
    assert any('image/svg+xml' in o.get('data',{}) for c in n.cells for o in c.get('outputs',[]))
    print('PASS Jupyter, live =',mode,'with SVG, CSV and offline annotations')
