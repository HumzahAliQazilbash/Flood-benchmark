// JRC plant depths for the loss model: typical flood depth on land within 200 m of each site.
// Paste into the Earth Engine Code Editor and run. Exports jrc_buffer_median.csv to Google Drive.
//
// For each site and JRC return period it reports:
//   median_depth_land   median depth of the FLOODED land cells within 200 m (river cells removed)
//   flooded_cells       how many flooded land cells that median is based on
// A site with no flooded land cells within 200 m gets 0 (dry).

var RADIUS = 200;   // metres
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
var land = jrc.select('permanent_water_class').unmask(0).gt(0).not();   // remove the river channel
var buffers = sites.map(function (f) { return f.buffer(RADIUS); });

var rows = ee.FeatureCollection(ee.List(RPS).map(function (rp) {
  rp = ee.Number(rp).int();
  var band = ee.String('RP').cat(rp.format()).cat('_depth');
  var depth = jrc.select([band]).unmask(0).rename('d');
  var floodedLand = depth.updateMask(land.and(depth.gt(0)));
  var stats = floodedLand.reduceRegions({
    collection: buffers,
    reducer: ee.Reducer.median().combine({reducer2: ee.Reducer.count(), sharedInputs: true}),
    scale: 90
  });
  return stats.map(function (f) {
    var n = ee.Number(ee.Algorithms.If(f.get('count'), f.get('count'), 0));
    var med = ee.Algorithms.If(n.gt(0), f.get('median'), 0);
    return ee.Feature(null, {name: f.get('name'), return_period: rp,
                             median_depth_land: med, flooded_cells: n});
  });
})).flatten();

print('JRC median flooded-land depth within ' + RADIUS + ' m', rows);
Export.table.toDrive({
  collection: rows, description: 'jrc_buffer_median', fileFormat: 'CSV',
  selectors: ['name', 'return_period', 'median_depth_land', 'flooded_cells']
});
