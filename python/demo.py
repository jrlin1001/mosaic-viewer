"""Run python python/demo.py from the checkout, optionally passing a story path."""
from pathlib import Path
import sys
from mosaicviewer import Viewer

if __name__ == '__main__':
    source = Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().parents[1]/'tutorial/XT344.html'
    with Viewer.open(source) as v:
        print(v.metadata())
        v.create_group('API demo', {'CD45':'00ff99', 'SMA':'ff4a60'})
        v.command(group='API demo', channel={'name':'CD45', 'gain':130})
        v.add_waypoint('Review this field', 'Example annotation for interactive review.')
        m = v.metadata()
        x, y = m['width']/2, m['height']/2
        v.add_circle(x,y,60,layer='Review',name='Example only',category='Review',color='#ffaa00')
        v.zoom_to(x,y,2)
        v.show()
        input('Draw another ROI in the browser. Press Enter here to read it back. ')
        for r in v.get_rois(units='source'):
            print(r['type'], r['name'], r['points'][:3])
        output = input('New HTML file path (Enter to discard): ').strip()
        if output:
            print(v.save_as(output))
