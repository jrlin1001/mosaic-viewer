function build_xt344
repo=pwd;
src=fullfile(repo,'examples','matlab','XT344_Viewer.m');
dest=fullfile(repo,'demo','XT344_Viewer.mlx');
matlab.internal.liveeditor.openAndSave(src,dest);
assert(isfile(dest))
disp('PASS converted Live Script')
pyenv('Version',getenv('PYTHON_BIN'),'ExecutionMode','OutOfProcess');
setenv('XT_TAB',fullfile(repo,'ci','viewer_tab.py'));
addpath(fullfile(repo,'ci','xt_browser'),'-begin');
cd(fullfile(repo,'demo'));
run('XT344_Viewer.mlx')
assert(height(points)==1 && numel(regions)==2 && liveMode)
disp('PASS MATLAB MLX live + offline')
src2 = fullfile(pwd,'practice.m');
f=fopen(src2,'w');
fprintf(f,'%s',strrep(fileread(src),'liveMode = true;', 'liveMode = false;'));
fclose(f);
matlab.internal.liveeditor.openAndSave(src2,fullfile(pwd,'practiceTest.mlx'));
run('practiceTest.mlx')
assert(~liveMode && max(abs(xy-[7520 6240]))<1e-6)
disp('PASS MATLAB practice')
end
