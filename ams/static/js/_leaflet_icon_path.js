// Added to the end of the Leaflet bundle by gulpfile.mjs.
// Leaflet finds its marker images by looking for "marker-icon.png" in its CSS, which fails in
// production as static file names there include a hash. Set the folder relative to the bundle instead.
L.Icon.Default.imagePath = new URL(
  '../css/images/',
  document.currentScript.src
).href;
