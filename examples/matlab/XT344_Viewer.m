%% XT344 | From tissue to source coordinates
% Mosaic Viewer 2.7.0 | MATLAB Live Editor
%
% Follow the <https://jrlin1001.github.io/mosaic-viewer/api/#matlab MATLAB video>
% on the HTG-D kidney xenograft. Create a view, mark one point on the
% tissue and find its position in the original image. The marks are for practice.
%
% Extract the demo first. Make the folder containing index.html your
% Current Folder. Check pyenv for a compatible Python 3.10 or newer.
% Run one section at a time. For an unattended run set liveMode to false.
% To stop early after opening the browser, run xtViewer.close().

%% 1. Open the XT344 preview
% For live mode use MATLAB and the browser on the same computer.
liveMode = true;
if exist('xtViewer','var') && isa(xtViewer,'mosaicViewer') && isvalid(xtViewer)
    xtViewer.close();
end
root = pwd;
while ~isfile(fullfile(root,'tutorial','XT344.html')) || ...
        ~isfile(fullfile(root,'matlab','mosaicViewer.m'))
    parent = fileparts(root);
    assert(~strcmp(parent,root),'Set Current Folder to the extracted Viewer folder.');
    root = parent;
end
addpath(fullfile(root,'matlab'))
story = fullfile(root,'tutorial','XT344.html');
xtViewer = mosaicViewer.open(story);
info = xtViewer.metadata();
fprintf('%s\n%d x %d preview pixels, %d channels, %d waypoints\n', ...
    info.title,info.width,info.height,numel(xtViewer.channels()),numel(xtViewer.waypoints()))
assert(info.downsample == 8,'Use the XT344 preview bundled with Viewer 2.7.0.');

%% 2. Combine three markers
% At 0:05 in the video, look for green CD45, magenta SMA and cyan CD31.
% The marker names must match the stored channel labels.
xtViewer.createGroup('Vessel review',{'CD45','SMA','CD31'}, ...
    {'#97ec43','#ed60ff','#49c8ff'});
xtViewer.setGroup('Vessel review');
state = xtViewer.state();
disp(state.group)

%% 3. Draw a circle and save a working copy
% At 0:22, add waypoint nine. The center (920, 760) and radius 85 use
% preview pixels. Save each run in its own folder to keep earlier work.
xtViewer.addWaypoint('Vessel review', ...
    'CD45 in green, SMA in magenta and CD31 in cyan. The circle is a practice region.');
xtViewer.addCircle(920,760,85,'layer','Review','name','Example', ...
    'category','Review','color','#ffcc44');
xtViewer.zoomTo(920,760,3);
[~,runID] = fileparts(tempname);
outDir = fullfile(root,'XT344-results',['matlab-' runID]);
mkdir(outDir)
working = fullfile(outDir,'XT344-matlab.html');
xtViewer.saveAs(working);
disp(working)

%% 4. Place a point in the browser
% At 0:39, wait for *API connected*. Press *D*, click once inside the
% circle and press *Esc*. Stay on Vessel review. Keep this tab open
% through the save. The session address is private.
%
% Practice mode places a fixed point instead. Both modes use the same
% code below to read coordinates and verify the reviewed copy.
if liveMode
    xtViewer.show();
    disp('In the connected tab press D, click the tissue, then press Esc.')
else
    xtViewer.addROI('point',[940 780],'name','Practice point');
end

%% 5. Read coordinates in the original image
% At 0:55, inspect the annotations. The preview is reduced eightfold.
% Mosaic stores the circle as an ellipse with two bounding corners.
% If the point is missing, add it in the connected tab and rerun this section.
regions = xtViewer.getROIs('units','source');
circleIdx = find(strcmp({regions.type},'ellipse'),1);
pointIdx = find(strcmp({regions.type},'point'));
assert(~isempty(circleIdx) && ~isempty(pointIdx), ...
    'Add a point on Vessel review, then rerun section 5.');
bounds = regions(circleIdx).points;
expected = [6680 5400; 8040 6760];
assert(max(abs(bounds(:)-expected(:))) < 1e-5,'Check the circle and waypoint.');
xy = zeros(numel(pointIdx),2);
for k = 1:numel(pointIdx)
    xy(k,:) = reshape(regions(pointIdx(k)).points,1,2);
end
disp('Circle corners in source pixels')
disp(round(bounds,2))
points = array2table(xy,'VariableNames',{'X_source_px','Y_source_px'});
disp(points)

%% 6. Check the geometry
% Image Y increases down the page. The chart uses the original image
% axes even if the browser view is rotated. The practice point is (7520, 6240).
center = mean(bounds,1);
radius = (bounds(2,1)-bounds(1,1))/2;
theta = linspace(0,2*pi,181);
figure('Color','w','Name','XT344 | Source coordinates');
plot(center(1)+radius*cos(theta),center(2)+radius*sin(theta), ...
    'Color',[0.75 0.44 0.03],'LineWidth',2)
hold on
scatter(xy(:,1),xy(:,2),70,[0.31 0.19 0.70],'filled')
hold off
axis equal
axis ij
grid on
xlabel('Source X (pixels)')
ylabel('Source Y (pixels)')
title('XT344 | Vessel review')
legend('Review circle','Point','Location','bestoutside')

%% 7. Save and reopen offline
% Save the coordinates as a CSV and confirm that reopening the reviewed
% HTML restores the annotations. Open it in any desktop browser to share
% the view without MATLAB. Keep private session addresses out of shared files.
reviewed = fullfile(outDir,'XT344-matlab-reviewed.html');
xtViewer.saveAs(reviewed);
xtViewer.close();
writetable(points,fullfile(outDir,'XT344-points.csv'))
checkViewer = mosaicViewer.open(reviewed);
saved = checkViewer.getROIs('units','source');
checkViewer.close();
assert(isequaln(saved,regions),'The saved annotations differ from the live view.');
disp('Verified offline. Open this file in a browser')
disp(reviewed)
