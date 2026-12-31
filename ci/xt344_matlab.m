function xt344_matlab
pyenv('Version',getenv('PYTHON_BIN'),'ExecutionMode','OutOfProcess');
eval(fileread('mat-file.m'));
eval(strrep(fileread('mat-show.m'),'v.show()','v.show(false)'));
script = fullfile(pwd,'ci','xt344_frames.py');
proc = py.subprocess.Popen(py.list({getenv('PYTHON_BIN'),script,url}));
stop = onCleanup(@()proc.terminate());
for count=1:600
    if isfile('done.ready'), break; end
    pause(0.1);
end
assert(isfile('done.ready'));
eval(fileread('mat-read.m'));
assert(numel(regions)==2 && strcmp(regions(2).type,'point'));
fid = fopen('frames/matlab-out.json','w');
fprintf(fid,'%s',jsonencode(regions));
fclose(fid);
status = py.subprocess.call(py.list({getenv('PYTHON_BIN'),script,'offline'}));
assert(double(status)==0);
disp('PASS native MATLAB readback and offline review')
end
