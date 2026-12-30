// JRC flood depth around each site, using a buffer instead of a single point.
// Paste into the Earth Engine Code Editor and run. Results print in the Console
// and export to Google Drive as jrc_buffer_check.csv.
//
// For each site, buffer radius and JRC return period it reports:
//   max_depth_all      deepest JRC cell in the buffer, river channel included
//   max_depth_land     deepest cell that is NOT permanent water (river channel removed)
//   flooded_share      share of the buffer's non-permanent-water cells that are flooded (depth > 0)
// max_depth_land is the number to compare with the single-point depths in inputs/sites.csv.

var RADII = [100, 200];   // metres; JRC cells are 90 m, so 100 m catches the cells right around the point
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
// CHECK in the dataset's band description what permanent_water_class values mean.
// Here any value above 0 is treated as permanent water (the river itself).
var permanent = jrc.select('permanent_water_class').unmask(0).gt(0);   // cells with no value count as land
var land = permanent.not();

var rows = ee.FeatureCollection(ee.List(RADII).map(function (r) {
  r = ee.Number(r);
  return ee.FeatureCollection(ee.List(RPS).map(function (rp) {
    rp = ee.Number(rp).int();
    var band = ee.String('RP').cat(rp.format()).cat('_depth');
    var depth = jrc.select([band]).unmask(0).rename('d');
    var img = depth.rename('max_depth_all')
      .addBands(depth.updateMask(land).rename('max_depth_land'))
      .addBands(depth.gt(0).updateMask(land).rename('flooded_share'));
    var stats = img.select(['max_depth_all', 'max_depth_land']).reduceRegions({
      collection: sites.map(function (f) { return f.buffer(r); }),
      reducer: ee.Reducer.max(), scale: 90
    });
    var share = img.select('flooded_share').reduceRegions({
      collection: sites.map(function (f) { return f.buffer(r); }),
      reducer: ee.Reducer.mean(), scale: 90
    });
    return stats.map(function (f) {
      var s = share.filter(ee.Filter.eq('name', f.get('name'))).first();
      return ee.Feature(null, {
        name: f.get('name'), radius_m: r, return_period: rp,
        max_depth_all: f.get('max_depth_all'), max_depth_land: f.get('max_depth_land'),
        flooded_share: s.get('mean')
      });
    });
  })).flatten();
})).flatten();

print('JRC buffer check', rows);
Export.table.toDrive({
  collection: rows, description: 'jrc_buffer_check', fileFormat: 'CSV',
  selectors: ['name', 'radius_m', 'return_period', 'max_depth_all', 'max_depth_land', 'flooded_share']
});

// Optional: see the buffers and the JRC 1-in-100 layer
Map.centerObject(sites, 10);
Map.addLayer(jrc.select('RP100_depth').updateMask(jrc.select('RP100_depth').gt(0)),
             {min: 0, max: 5, palette: ['c6dbef', '08306b']}, 'JRC 1-in-100 depth');
Map.addLayer(permanent.selfMask(), {palette: ['ff0000']}, 'Permanent water (removed)');
Map.addLayer(sites.map(function (f) { return f.buffer(200); }), {color: 'orange'}, '200 m buffers');
