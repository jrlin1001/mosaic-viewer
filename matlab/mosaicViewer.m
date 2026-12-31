classdef mosaicViewer < handle
    %MOSAICVIEWER Read or edit an offline story and optionally drive a browser.
    % v = mosaicViewer.open('slide.html'); v.show(); v.setGroup('Immune');
    % Use pyenv to select a supported Python 3.10+ before opening a session.
    properties (SetAccess=private)
        URL = ''
    end
    properties (Access=private)
        Client
    end
    methods (Static)
        function obj = open(filename)
            obj = mosaicViewer();
            api = mosaicViewer.module();
            obj.Client = api.Viewer.open(char(filename));
        end
        function obj = attach(url)
            obj = mosaicViewer();
            api = mosaicViewer.module();
            obj.URL = char(url);
            obj.Client = api.Viewer.attach(obj.URL);
        end
    end
    methods (Static, Access=private)
        function api = module()
            folder = fullfile(fileparts(fileparts(mfilename('fullpath'))), 'python');
            if int64(py.sys.path.count(folder)) == 0
                py.sys.path.insert(int32(0), folder);
            end
            api = py.importlib.import_module('mosaicviewer');
        end
    end
    methods (Access=private)
        function out = call(obj, op, args)
            if nargin < 3
                args = struct();
            end
            out = jsondecode(char(obj.Client.json_call(op, jsonencode(args))));
        end
    end
    methods
        function url = show(obj, openBrowser)
            if nargin < 2, openBrowser = true; end
            obj.URL = char(obj.Client.show(false));
            url = obj.URL;
            if openBrowser, web(url,'-browser'); end
        end
        function s = state(obj), s = obj.call('state'); end
        function s = metadata(obj), s = obj.call('metadata'); end
        function s = channels(obj), s = obj.call('channels'); end
        function s = groups(obj), s = obj.call('groups'); end
        function s = waypoints(obj), s = obj.call('waypoints'); end
        function s = command(obj,varargin)
            s = obj.call('command',struct(varargin{:}));
        end
        function s = setGroup(obj,label)
            s = obj.command('group',label);
        end
        function s = setChannel(obj,label,varargin)
            s = obj.command('channel',struct('name',label,varargin{:}));
        end
        function s = setBrightness(obj,label,factor)
            s = obj.setChannel(label,'gain',factor*100);
        end
        function s = createGroup(obj,label,markers,colors)
            % Cell/string arrays allow spaces and hyphens in marker names.
            markers = cellstr(string(markers));
            colors = cellstr(string(colors));
            assert(~isempty(markers) && numel(markers)==numel(colors) ...
                && numel(unique(markers))==numel(markers),'Check marker and color lists.');
            pairs = py.dict();
            for k = 1:numel(markers)
                pairs{markers{k}} = colors{k};
            end
            obj.Client.create_group(char(label), pairs);
            s = obj.state();
        end
        function s = zoomTo(obj,x,y,zoom,units)
            if nargin < 5, units = 'px'; end
            s = obj.command('center',[x y],'zoom',zoom,'units',units);
        end
        function s = getROIs(obj,varargin)
            s = obj.call('rois',struct(varargin{:}));
        end
        function s = addROI(obj,kind,points,varargin)
            validateattributes(points,{'numeric'},{'finite','real','2d','ncols',2});
            data = struct('kind',kind,varargin{:});
            if size(points,1)==1
                data.points = {points};
            else
                data.points = points;
            end
            s = obj.command('roi',data);
        end
        function s = addCircle(obj,x,y,r,varargin)
            validateattributes(r,{'numeric'},{'finite','real','scalar','positive'});
            s = obj.addROI('ellipse',[x-r y-r; x+r y+r],varargin{:});
        end
        function s = addWaypoint(obj,label,description)
            if nargin < 3, description = ''; end
            s = obj.command('add_waypoint',struct('name',label,'description',description));
        end
        function s = saveAs(obj,filename)
            result = obj.Client.save_as(char(filename));
            s = jsondecode(char(py.json.dumps(result)));
        end
        function s = updateMaster(obj)
            result = obj.Client.update_master();
            s = jsondecode(char(py.json.dumps(result)));
        end
        function close(obj)
            if ~isempty(obj.Client)
                obj.Client.close();
                obj.Client = [];
                obj.URL = '';
            end
        end
        function delete(obj), obj.close(); end
    end
end
