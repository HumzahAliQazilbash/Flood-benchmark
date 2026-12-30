// Sentinel-2 optical: cloud-free before and after images of every site, for checking by eye.
// Paste into the Earth Engine Code Editor and run.
//   - Map: before and after true-colour layers, plus the 250 m circles. Toggle them to compare.
//   - Console: before (left) and after (right) thumbnails for every site, 1.2 km across.
//   - Optional: set EXPORT = true to save every site's before and after image to Google Drive as GeoTIFFs.
// Scoring (done by eye, as in the deck): Y = new sediment or lost structures inside the circle,
// N = no visible change, Unclear = cloud, shadow or the point not on the plant.

var RADIUS = 250;                                   // metres, same circle as the radar check
var BEFORE = ['2025-10-01', '2026-01-31'];          // dry season before the flood
var AFTER  = ['2026-09-01', '2026-12-31'];          // after the flood, once monsoon cloud clears
var MAX_CLOUD = 20;                                 // % cloud per scene
var EXPORT = false;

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

function maskClouds(img) {
  var scl = img.select('SCL');
  var clear = scl.neq(3).and(scl.neq(8)).and(scl.neq(9)).and(scl.neq(10));   // shadow, cloud, cirrus
  return img.updateMask(clear).divide(10000);
}
function composite(range) {
  return ee.ImageCollection('COPERNICUS/S2_SR_HARMONIZED')
    .filterBounds(aoi).filterDate(range[0], range[1])
    .filter(ee.Filter.lt('CLOUDY_PIXEL_PERCENTAGE', MAX_CLOUD))
    .map(maskClouds).median().select(['B4', 'B3', 'B2']);
}
var before = composite(BEFORE), after = composite(AFTER);
var vis = {min: 0.02, max: 0.30, gamma: 1.1};

Map.centerObject(sites, 11);
Map.addLayer(before.clip(aoi), vis, 'S2 before (' + BEFORE.join(' to ') + ')', false);
Map.addLayer(after.clip(aoi), vis, 'S2 after (' + AFTER.join(' to ') + ')');
Map.addLayer(circles.style({color: 'B5521F', fillColor: '00000000', width: 2}), {}, '250 m circles');

// One before/after pair per site in the Console.
sites.evaluate(function (fc) {
  fc.features.forEach(function (f) {
    var name = f.properties.name;
    var box = ee.Geometry.Point(f.geometry.coordinates).buffer(600).bounds();
    var ring = ee.Image().paint(ee.Geometry.Point(f.geometry.coordinates).buffer(RADIUS), 1, 2)
      .visualize({palette: ['B5521F']});
    print(ui.Label(name, {fontWeight: 'bold'}));
    print(ui.Panel([
      ui.Thumbnail({image: before.visualize(vis).blend(ring), params: {region: box, dimensions: 300}}),
      ui.Thumbnail({image: after.visualize(vis).blend(ring), params: {region: box, dimensions: 300}})
    ], ui.Panel.Layout.flow('horizontal')));
    if (EXPORT) {
      var safe = name.replace(/[^A-Za-z0-9]/g, '_');
      Export.image.toDrive({image: before, description: 'S2_before_' + safe, region: box, scale: 10});
      Export.image.toDrive({image: after, description: 'S2_after_' + safe, region: box, scale: 10});
    }
  });
});
