# 克孜尔石窟第一人称漫游

从 StudioMaker 入口或 `/kizil.html?cave=38` 打开。默认使用 WebGL 2 逐窟漫游，每窟 84 秒。镜头依次进入主室、靠近正面、观察左壁、仰视窟顶、查看右壁、回望入口并俯视地面。拖动可暂停转向，滚轮或双指缩放，点击视角按钮可跳到指定位置，点击继续可跟随镜头。配乐由 `score.py` 合成，三分钟循环，可单独关闭。资料和来源放在「目录」中。

「快速版」按编号逐窟切镜，每段 6 秒，共 34 分 48 秒。点击「环顾」会暂停影片并切换到该窟固定位置的全景。设备无法载入三维场景时自动切换到快速版。

## 资料与推想

- `sources.json` 中的 348 条记录来自 [Kucha Information System](https://kucha.saw-leipzig.de/)，含分窟、附号和增编。可用 `https://kucha.saw-leipzig.de/cave/{id}` 核对档案。记录数与独立洞窟数有别，顺序也不代表实地路线。
- `measure` 按宽、深、高排列，单位为米，0 代表缺失。154 条具备这三个数值，其中 135 条同时有顶式记录。每条记录都生成一个场景，以主室为主，未逐一测绘全部甬道及附室。
- `materials.py` 生成的 `tour.json` 保留原记录与建模值。缺失尺寸按同类洞窟选取参照，考虑已有尺寸、编号和顶式，再用固定种子的随机数调整比例。`donor` 指向参照窟，`dims` 是模型尺寸。窟型失载时采用推想，造像、光照、室内陈设及色彩为艺术设计。
- 使用 48 张 [Wikimedia Commons](https://commons.wikimedia.org/) 图像。文件名、署名与许可见 `files`，各窟引用见 `art`。206 个场景使用了壁画，其中 55 个有同号或同组的图像参考（`same`）。`walls` 依次记录左壁、右壁、窟顶、饰带和正壁的图像编号。壁画用裁剪、调色和重复排列补足，存在跨窟借用，保留部分原图残损。窟内位置与完整图案未经考古确认。
- `sculpture.py` 使用克利夫兰艺术博物馆的五张 CC0 照片，以 IS-Net 分割轮廓，以 Depth Anything V2 Small 估算相对深度，再生成 193 × 273 顶点的浮雕网格。168 个场景借用了造像，`figure` 对应 [博物馆馆藏号](https://www.clevelandart.org/art/1967.39)，完整列表见 `figures.py`。照片来自不同年代和地区，造像分配为艺术选择，背面及侧面形制缺少依据。
- 表面材质取自 [Poly Haven](https://polyhaven.com/textures) 的 CC0 纹理 `clay_plaster`、`rough_plaster_broken`、`sandstone_cracks`、`old_sandstone_02` 和 `wood_table_worn`，按场景重新调色。
- `walk.cpp` 按窟型生成几何模型，导出三维场景并渲染影片和全景。`frontend/kizil-live.js` 根据各窟尺寸与造像位置计算镜头，`camera.cjs` 将相同的轨迹传给离线渲染程序。快速版全景采用立方体贴图。六个方向按前、右、后、左、上、下排成两行三列，单面 1024 像素见方。前端按当前视角从图集采样。`ambience.py` 合成风声、脚步和混响。

## 生成媒体

使用 Linux、Bash、支持 C++17 的 g++、Python 3.12、Node.js 18 或以上版本和支持 libx264 与 AAC 的 FFmpeg。首次运行需联网下载图像素材和两个 ONNX 模型，模型校验值见 `sculpture.py`。请在仓库根目录执行以下命令，在独立目录生成媒体。

```bash
python -m pip install numpy pillow scipy onnxruntime
src="$PWD/scripts/kizil"
work="$(mktemp -d)"
cd "$work"
ln -s "$(command -v ffmpeg)" ffmpeg
bash "$src/build.sh" --live
```

快速版请在另一个空目录中链接 FFmpeg，并运行 `bash "$src/build.sh"`。下载缓存位于 `art/`。影片分批编码，重跑时复用 `clips/` 内的片段。修改建模、素材或镜头后请在新工作目录生成。仅需重新封装可执行 `bash "$src/build.sh" --mux`。

## 发布和验证

将 `tour.json`、`music.m4a`、`cave38.mp4`、`poster.jpg`、`surfaces/` 和 `mesh/` 发布到同源的 `/media/jobs/kizil-reborn-v3/`。模型文件已经由 `live.py` 压缩，上传 `mesh/*.bin` 时必须设置 `Content-Encoding: gzip` 和 `Content-Type: application/octet-stream`。确认 CDN 保留这些响应头，浏览器会自动解压。

快速版将 `film.mp4`、`tour.json`、`poster.jpg`、`sheet.jpg` 和整个 `panorama/` 发布至同源的 `/media/jobs/kizil-reborn-v2/`，保留目录结构。影片需支持 HTTP Range。前端静态文件位于 `frontend/`，由项目的 AWS 部署脚本上传。旧图录入口保留在目录的来源说明中。

在仓库根目录通过 Playwright 验证已部署的站点。

```bash
python -m pip install playwright
python -m playwright install chromium
python scripts/kizil/check.py https://dnvyi4r9f9tpe.cloudfront.net
```
