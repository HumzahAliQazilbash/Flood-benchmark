// JRC River Flood Hazard v2.1: flood depth at each site point (the "JRC point" run).
// Paste into the Earth Engine Code Editor and run. Exports jrc_point.csv to Google Drive.
//
// For each site it reports, for every JRC return period (1-in-10 to 1-in-500):
//   RP<N>_depth          depth at the site point, in metres (0 = dry)
//   RP<N>_max500m        deepest cell within 500 m (a sense check only: mostly measures distance to the river)
//   permanent_water_class  non-zero means the point sits in the mapped river channel
// The loss model uses RP<N>_depth (inputs/sites.csv, jrc_rp* columns).

var RPS = [10, 20, 50, 75, 100, 200, 500];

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

var jrc = ee.ImageCollection('JRC/CEMS_GLOFAS/FloodHazard/v2_1').mosaic();
var depthBands = RPS.map(function (rp) { return 'RP' + rp + '_depth'; });
var depth = jrc.select(depthBands).unmask(0);
var max500 = depth.focalMax({radius: 500, units: 'meters'})
  .rename(RPS.map(function (rp) { return 'RP' + rp + '_max500m'; }));
var water = jrc.select('permanent_water_class').unmask(0);

var rows = depth.addBands(max500).addBands(water).sampleRegions({
  collection: sites, properties: ['name'], scale: 90, geometries: false
});

print('JRC depth at each site point', rows);
Map.centerObject(sites, 10);
Map.addLayer(depth.select('RP100_depth').selfMask(), {min: 0, max: 5, palette: ['#E9E1F3', '#6E4C9E']}, 'JRC 1-in-100 depth');
Map.addLayer(sites, {color: 'black'}, 'Sites');
Export.table.toDrive({
  collection: rows, description: 'jrc_point', fileFormat: 'CSV',
  selectors: ['name'].concat(depthBands, RPS.map(function (rp) { return 'RP' + rp + '_max500m'; }), ['permanent_water_class'])
});
