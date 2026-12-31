% Start from the repository root with addpath('matlab'); demoViewer
% Keep v in the workspace while using the browser. Close it with v.close().
root = fileparts(fileparts(mfilename('fullpath')));
v = mosaicViewer.open(fullfile(root,'tutorial','XT344.html'));
m = v.metadata();
v.createGroup('API demo',{'CD45','SMA'},{'#00ff99','#ff4a60'});
v.setGroup('API demo');
v.setBrightness('CD45',1.3);
v.addWaypoint('Review this field','Example annotation for interactive review.');
v.addCircle(m.width/2,m.height/2,60,'layer','Review','name','Example only');
v.zoomTo(m.width/2,m.height/2,2);
v.show();
disp('Draw a region in the browser, then run regions = v.getROIs(''units'',''source'')')
% v.saveAs('my-review.html')
% v.close()
