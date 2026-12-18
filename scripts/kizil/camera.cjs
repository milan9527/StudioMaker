// Stream the same camera samples to the offline renderer for an individual MP4.
const fs = require('node:fs');
const vm = require('node:vm');
const camera = vm.runInNewContext(fs.readFileSync(__dirname + '/../../frontend/kizil-live.js', 'utf8')
  + '\n;({route, guided, tourDuration})');
const [scene, fps] = process.argv.slice(2).map(Number);
const data = require('node:zlib').gunzipSync(fs.readFileSync('mesh/' + scene + '.bin'));
const path = camera.route(new Float32Array(data.buffer, data.byteOffset, 9));
for (let frame = 0; frame < fps * camera.tourDuration; frame++) {
  const time = frame / fps;
  const [x, y, z, yaw, pitch, zoom] = camera.guided(path, time);
  console.log(x, y, z, yaw, pitch, 576 * zoom, time);
}
