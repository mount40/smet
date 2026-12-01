//VERSION=3
// Sentinel-5P L2 methane.
//
// CH4 is the column-averaged dry-air mixing ratio in ppb (typically
// 1600-2000). Pixel quality is not a band: it is filtered server-side with the
// `minQa` processing parameter set on the request. `dataMask` tells real values
// apart from no-data. Output is one FLOAT32 image with two bands:
//   [0] CH4 (ppb)   [1] dataMask (0/1)
function setup() {
  return {
    input: [{ bands: ["CH4", "dataMask"] }],
    output: { bands: 2, sampleType: "FLOAT32" }
  };
}

function evaluatePixel(s) {
  return [s.CH4, s.dataMask];
}
