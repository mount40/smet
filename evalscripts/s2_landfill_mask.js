//VERSION=3
// Landfill candidate mask for Sentinel-2 L2A.
//
// A pixel is a candidate when it is clear (not cloud, shadow, water, snow or
// no-data), sparsely vegetated, bright in the short-wave infrared, and looks
// built-up or bare. Output is one FLOAT32 image with four bands:
//   [0] candidate (0/1)   [1..3] true-colour RGB for context
function setup() {
  return {
    input: [{ bands: ["B02", "B03", "B04", "B08", "B11", "B12", "SCL", "dataMask"] }],
    output: { bands: 4, sampleType: "FLOAT32" }
  };
}

// Scene classification: 0 no data, 1 saturated, 3 cloud shadow, 6 water,
// 7-10 clouds and cirrus, 11 snow.
const UNUSABLE_SCL = [0, 1, 3, 6, 7, 8, 9, 10, 11];

function ndvi(s) { return (s.B08 - s.B04) / (s.B08 + s.B04 + 1e-6); }
function ndbi(s) { return (s.B11 - s.B08) / (s.B11 + s.B08 + 1e-6); }
function bsi(s) {
  const num = (s.B11 + s.B04) - (s.B08 + s.B02);
  const den = (s.B11 + s.B04) + (s.B08 + s.B02) + 1e-6;
  return num / den;
}

function evaluatePixel(s) {
  const r = 2.5 * s.B04, g = 2.5 * s.B03, b = 2.5 * s.B02;
  if (s.dataMask === 0 || UNUSABLE_SCL.indexOf(s.SCL) !== -1) {
    return [0, r, g, b];
  }
  const lowVegetation = ndvi(s) < 0.25;
  const swirBright = Math.max(s.B11, s.B12) > 0.18;
  const builtOrBare = ndbi(s) > 0.05 || bsi(s) > 0.0;
  const candidate = (lowVegetation && swirBright && builtOrBare) ? 1 : 0;
  return [candidate, r, g, b];
}
