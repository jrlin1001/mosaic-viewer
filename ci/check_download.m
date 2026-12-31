function check_download
repo=pwd;
pyenv('Version',getenv('PYTHON_BIN'),'ExecutionMode','OutOfProcess');
setenv('XT_TAB',fullfile(repo,'ci','viewer_tab.py'));
addpath(fullfile(repo,'ci','xt_browser'),'-begin');
cd(fullfile(repo,'Mosaic-XT344-API'));
run('XT344_Viewer.mlx')
assert(height(points)==1 && numel(regions)==2 && liveMode)
assert(isfile(fullfile(outDir,'XT344-points.csv')))
disp('PASS downloaded MATLAB Live Script with browser, CSV and offline annotations')
end
