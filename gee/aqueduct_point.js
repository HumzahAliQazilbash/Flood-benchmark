// WRI Aqueduct Floods v2: riverine flood depth at each site point (the "Aqueduct" run).
// Paste into the Earth Engine Code Editor and run. Exports aqueduct_point.csv to Google Drive.
//
// Uses the baseline ("historical") riverine maps, 1 km grid. For each site and return period:
//   depth_m          depth at the site point, in metres (0 = dry)
//   depth_max_3x3    deepest of the 3 x 3 cells around it (a sense check only)
// The loss model uses depth_m at 1-in-10, 1-in-100 and 1-in-1000 (inputs/sites.csv, aqueduct_rp* columns).
// Every wet cell counts as water at the site: at 1 km the grid can't tell river from floodplain.

var RPS = [2, 5, 10, 25, 50, 100, 250, 500, 1000];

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

var aq = ee.ImageCollection('WRI/Aqueduct_Flood_Hazard_Maps/V2')
  .filter(ee.Filter.eq('floodtype', 'inunriver'))
  .filter(ee.Filter.eq('climatescenario', 'historical'));

var rows = ee.FeatureCollection(ee.List(RPS).map(function (rp) {
  var img = aq.filter(ee.Filter.eq('returnperiod', rp)).first().select('inundation_depth').unmask(0);
  var stack = img.rename('depth_m')
    .addBands(img.focalMax({radius: 1, kernelType: 'square', units: 'pixels'}).rename('depth_max_3x3'));
  return stack.sampleRegions({collection: sites, properties: ['name'], scale: 1000, geometries: false})
    .map(function (f) { return f.set('returnperiod', rp); });
})).flatten();

print('Aqueduct depth at each site point', rows);
Map.centerObject(sites, 10);
Map.addLayer(aq.filter(ee.Filter.eq('returnperiod', 100)).first().select('inundation_depth').selfMask(),
  {min: 0, max: 2, palette: ['#D8E8EF', '#33718C']}, 'Aqueduct 1-in-100 depth');
Map.addLayer(sites, {color: 'black'}, 'Sites');
Export.table.toDrive({
  collection: rows, description: 'aqueduct_point', fileFormat: 'CSV',
  selectors: ['name', 'returnperiod', 'depth_m', 'depth_max_3x3']
});
