function web(url,mode)
assert(strcmp(mode,'-browser') && startsWith(url,'http://127.0.0.1:'));
flag = tempname;
proc = py.subprocess.Popen(py.list({getenv('PYTHON_BIN'),getenv('XT_TAB'),url,flag}));
for retry = 1:600
    if isfile(flag), break; end
    pause(.1);
end
assert(isfile(flag),'No point from Chromium.');
disp('PASS browser click on live tissue')
end
