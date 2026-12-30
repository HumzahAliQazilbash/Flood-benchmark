// Sentinel-1 radar: how much of a 250 m circle around each site changed after the 26 August 2026 flood.
// Paste into the Earth Engine Code Editor and run. Shows before / after / change layers on the map and
// exports sentinel1_change.csv to Google Drive.
//
// Method (as used in the deck and report):
//   - VV backscatter, IW mode, one orbit direction so before and after look the same way
//   - median of the weeks before the flood vs median of the weeks after
//   - a pixel counts as changed if it brightened or darkened by more than 3 dB
//   - slopes over 20 degrees are masked out (radar shadow and layover)
//   - score: Y if 20% or more of the circle changed, N if under 5% with enough valid pixels, else unclear
// Output per site: big_change_share (0-1), new_water_share (0-1), valid_pixels.

var RADIUS = 250;                      // metres
var BEFORE = ['2026-07-15', '2026-08-25'];
var AFTER  = ['2026-08-27', '2026-09-30'];
var CHANGE_DB = 3, WATER_DB = -18, MAX_SLOPE = 20, MIN_PIXELS = 100;

var sites = ee.FeatureCollection([
  ee.Feature(ee.Geometry.Point([85.3575, 28.2392]), {name: 'Rasuwagadhi'}),
  ee.Feature(ee.Geometry.Point([85.34075, 28.16603]), {name: 'Chilime'}),
  ee.Feature(ee.Geometry.Point([85.34132, 28.16389]), {name: 'Langtang Khola'}),
  ee.Feature(ee.Geometry.Point([85.2073, 28.0705]), {name: 'Mailung Khola'}),
  ee.Feature(ee.Geometry.Point([85.1833, 28.0989]), {name: 'Upper Mailung'}),
  ee.Feature(ee.Geometry.Point([85.1872, 28.0258]), {name: 'Upper Trishuli-3A'}),
  ee.Feature(ee.Geometry.Point([85.1661, 27.9464]), {name: 'Trishuli'}),
  ee.Feature(ee.Geometry.Point([85.1345, 27.8884]), {name: 'Devighat'}),
  ee.Feature(ee.Geometry.Point([85.12425, 27.88076]), {name: 'Nuwakot solar parcel A'}),
  ee.Feature(ee.Geometry.Point([85.13322, 27.88859]), {name: 'Nuwakot solar parcel B'}),
  ee.Feature(ee.Geometry.Point([85.208, 28.0737]), {name: 'Upper Trishuli-1'}),
  ee.Feature(ee.Geometry.Point([85.1836, 27.996]), {name: 'Upper Trishuli-3B'}),
  ee.Feature(ee.Geometry.Point([85.2861, 28.2442]), {name: 'Sanjen Khola'}),
  ee.Feature(ee.Geometry.Point([85.175, 27.963333]), {name: 'Middle Trishuli Ganga'}),
  ee.Feature(ee.Geometry.Point([84.6424, 27.8683]), {name: 'Super Trishuli (control)'})
]);
var circles = sites.map(function (f) { return f.buffer(RADIUS); });
var aoi = circles.geometry().bounds().buffer(2000);

var s1 = ee.ImageCollection('COPERNICUS/S1_GRD')
  .filterBounds(aoi)
  .filter(ee.Filter.eq('instrumentMode', 'IW'))
  .filter(ee.Filter.listContains('transmitterReceiverPolarisation', 'VV'))
  .filter(ee.Filter.eq('orbitProperties_pass', 'DESCENDING'))
  .select('VV');

var before = s1.filterDate(BEFORE[0], BEFORE[1]).median().focalMedian(30, 'circle', 'meters');
var after  = s1.filterDate(AFTER[0], AFTER[1]).median().focalMedian(30, 'circle', 'meters');
var diff = after.subtract(before).rename('diff');

var dem = ee.ImageCollection('COPERNICUS/DEM/GLO30').select('DEM');
var slope = ee.Terrain.slope(dem.mosaic().setDefaultProjection(dem.first().projection()));
var ok = slope.lte(MAX_SLOPE);

var bigChange = diff.abs().gt(CHANGE_DB).rename('big_change_share').updateMask(ok);
var newWater = after.lt(WATER_DB).and(before.gte(WATER_DB)).rename('new_water_share').updateMask(ok);
var valid = ok.selfMask().rename('valid_pixels');

var rows = bigChange.addBands(newWater).reduceRegions({
  collection: circles, reducer: ee.Reducer.mean(), scale: 10
});
rows = valid.reduceRegions({collection: rows, reducer: ee.Reducer.count().setOutputs(['valid_pixels']), scale: 10})
  .map(function (f) {
    var share = ee.Number(f.get('big_change_share'));
    var n = ee.Number(f.get('valid_pixels'));
    var score = ee.Algorithms.If(share.gte(0.20), 'Y',
                ee.Algorithms.If(share.lt(0.05).and(n.gte(MIN_PIXELS)), 'N', 'Unclear'));
    return f.set('radar_score', score);
  });

print('Sentinel-1 change within ' + RADIUS + ' m', rows);
Map.centerObject(sites, 11);
Map.addLayer(before.clip(aoi), {min: -25, max: 0}, 'S1 VV before', false);
Map.addLayer(after.clip(aoi),  {min: -25, max: 0}, 'S1 VV after', false);
Map.addLayer(diff.clip(aoi).updateMask(ok), {min: -6, max: 6, palette: ['#D7301F', '#FFFFFF', '#2EC4E6']},
  'Change (red darker = water or wet sediment, cyan brighter = debris)');
Map.addLayer(circles.style({color: 'B5521F', fillColor: '00000000', width: 2}), {}, '250 m circles');
Export.table.toDrive({
  collection: rows, description: 'sentinel1_change', fileFormat: 'CSV',
  selectors: ['name', 'big_change_share', 'new_water_share', 'valid_pixels', 'radar_score']
});
