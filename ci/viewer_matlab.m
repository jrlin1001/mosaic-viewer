function viewer_matlab
% Exercise the actual MATLAB class and a second client with a real browser.
root = fileparts(fileparts(mfilename('fullpath')));
addpath(fullfile(root,'matlab'));
pyenv('Version',getenv('PYTHON_BIN'),'ExecutionMode','OutOfProcess');
tmp = tempname;
mkdir(tmp);
cleanup = onCleanup(@()rmdir(tmp,'s'));
paths = {fullfile(root,'tutorial','XT344.html'),getenv('EXEMPLAR')};
for i=1:2
    src = paths{i};
    dest = fullfile(tmp,sprintf('slide%d.html',i));
    v = mosaicViewer.open(src);
    sourceInfo = dir(src);
    m = v.metadata();
    disp(m.title)
    v.createGroup('MATLAB',{'CD45','SMA'},{'#22AAFF','#FF0000'});
    v.setGroup('MATLAB');
    v.setBrightness('CD45',1.25);
    v.addROI('point',[120 240],'layer','Test','name','P1');
    r = v.getROIs('layer','Test');
    assert(strcmp(r.name,'P1') && all(abs(r.points(:)-[120;240])<1e-6));
    v.saveAs(dest);
    v.close();
    v = mosaicViewer.open(dest);
    s = v.state();
    assert(strcmp(s.group,'MATLAB'));
    v.addCircle(260,300,20,'layer','Circles');
    saved = v.updateMaster();
    assert(saved.size == sourceInfo.bytes && saved.bytes_written < 1048576);
    url = v.show(false);
    proc = py.subprocess.Popen(py.list({getenv('PYTHON_BIN'),fullfile(root,'ci','viewer_tab.py'),url}));
    stop = onCleanup(@()proc.terminate());
    a = mosaicViewer.attach(url);
    s = a.command('rotation',45,'flip_h',true,'group','Lymphocytes');
    assert(s.flip_h && s.rotation==45 && strcmp(s.group,'Lymphocytes'));
    a.zoomTo(m.width/2,m.height/2,3);
    a.addROI('line',[150 250;200 275],'layer','Live');
    r = v.getROIs('layer','Live');
    assert(strcmp(r.type,'line'));
    a.close();
    v.updateMaster();
    v.close();
    clear stop
    v = mosaicViewer.open(dest);
    r = v.getROIs('layer','Live');
    assert(strcmp(r.type,'line'));
    v.close();
    result = dir(dest);
    assert(result.bytes == sourceInfo.bytes);
    fprintf('PASS MATLAB file and live, %d bytes unchanged\n',result.bytes);
end
if ~isempty(getenv('LESSON_FOLDER')), lesson(root); end
end

function lesson(root)
% Evaluate the tutorial in the extracted release package.
here = pwd;
back = onCleanup(@()cd(here));
cd(getenv('LESSON_FOLDER'));
eval(fileread('mat-file.m'));
eval(strrep(fileread('mat-show.m'),'v.show()','v.show(false)'));
proc = py.subprocess.Popen(py.list({getenv('PYTHON_BIN'),fullfile(root,'ci','viewer_tab.py'),url,fullfile(pwd,'point.ready')}));
stop = onCleanup(@()proc.terminate());
for count=1:300
    if isfile('point.ready'), break; end
    pause(0.1);
end
assert(isfile('point.ready'),'Did not receive the canvas point');
eval(fileread('mat-read.m'));
assert(numel(regions)==2 && strcmp(regions(1).type,'ellipse') && strcmp(regions(2).type,'point'));
assert(max(abs(regions(1).points(:)-[6680;8040;5400;6760])) < 1e-5);
source = dir('tutorial/XT344.html');
review = dir('XT344-matlab-reviewed.html');
assert(source.bytes==review.bytes);
disp('PASS MATLAB tutorial, live point and source coordinates');
end
